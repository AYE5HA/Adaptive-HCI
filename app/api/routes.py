"""Routes for task analysis, clarification, execution, revision, and local research data."""

import asyncio
import json
import csv
from io import StringIO
import re
from time import perf_counter
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.config import ROOT, get_settings
from app.core.policy import ClarificationCondition, InterfaceCondition
from app.core.revision import apply_revision
from app.core.workflow import apply_clarification, create_session, make_plan
from app.models.domain import RevisionRequest, StepStatus, TaskPlan
from app.persistence.store import Store
from app.services.llm.factory import get_provider
from app.services.llm.gemini import ProviderError

router = APIRouter(prefix="/api")
_sessions: dict[str, dict] = {}
_store: Store | None = None
_execution_tasks: dict[str, asyncio.Task] = {}


def store() -> Store:
    global _store
    if _store is None:
        _store = Store(get_settings().database_path)
    return _store


def find_session(session_id: str) -> dict:
    session = _sessions.get(session_id) or store().get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    _sessions[session_id] = session
    return session


def persist(session: dict, event: str, details: dict) -> None:
    _sessions[session["id"]] = session
    store().save_session(session["id"], session)
    for record in session.get("model_usage", []):
        if record.get("call_id"):
            store().save_provider_call(record)
    store().add_event(session["id"], event, details)


def _usage_records(usage) -> list[dict]:
    if usage.call_records:
        return usage.call_records
    return [{"provider": usage.provider, "model": usage.model, "input_tokens": usage.input_tokens,
             "output_tokens": usage.output_tokens, "total_tokens": usage.total_tokens,
             "simulated": usage.simulated}]


async def _auto_execute(session_id: str) -> None:
    """Execute ordinary assistant steps in order and persist each safe boundary."""
    try:
        while True:
            session = find_session(session_id)
            if session.get("status") != "running":
                return
            if session.get("pause_requested"):
                session["status"] = "paused_at_boundary"
                session["paused_at"] = datetime.now(timezone.utc).isoformat()
                session["current_step_id"] = None
                persist(session, "task_paused", {"boundary": "before_next_step"})
                return
            plan = TaskPlan.model_validate(session["plan"])
            completed = {step.id for step in plan.steps if step.status == StepStatus.COMPLETED}
            pending = next((step for step in plan.steps if step.status == StepStatus.PENDING
                            and set(step.depends_on) <= completed), None)
            if pending is None:
                if all(step.status == StepStatus.COMPLETED for step in plan.steps):
                    session["status"] = "completed"
                    session["completed_at"] = datetime.now(timezone.utc).isoformat()
                    session["current_step_id"] = None
                    persist(session, "task_completed", {"completion_source": "automatic_execution"})
                    return
                raise ValueError("No executable step is available; the plan dependencies are inconsistent.")

            session["current_step_id"] = pending.id
            persist(session, "step_started", {"step_id": pending.id})
            provider = get_provider(get_settings())
            set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]),
                                     "task_step_execution", session.get("scenario_id"), "execute_step")
            output, usage = await asyncio.to_thread(provider.generate, "execute_step", {
                "description": pending.description,
                "task_prompt": session["prompt"],
                "assumptions": session.get("assumptions", []),
                "upstream_outputs": {step.id: step.output_summary for step in plan.steps
                                     if step.id in pending.depends_on},
            })
            # Reload the shared mutable session after yielding to the provider call,
            # then commit exactly the completed step and its provider provenance.
            session = find_session(session_id)
            plan = TaskPlan.model_validate(session["plan"])
            current = next(step for step in plan.steps if step.id == pending.id)
            current.status = StepStatus.COMPLETED
            current.output_summary = output["summary"]
            session["plan"] = plan.model_dump(mode="json")
            session.setdefault("results", []).append({"step_id": current.id, **output})
            session["current_step_id"] = None
            session.setdefault("model_usage", []).extend(_usage_records(usage))
            persist(session, "step_completed", {"step_id": current.id, "summary": output["summary"],
                                                 "usage_is_simulated": usage.simulated})
            if session.get("pause_requested"):
                session["status"] = "paused_at_boundary"
                session["paused_at"] = datetime.now(timezone.utc).isoformat()
                persist(session, "task_paused", {"boundary": "after_step", "step_id": current.id})
                return
            if all(step.status == StepStatus.COMPLETED for step in plan.steps):
                session["status"] = "completed"
                session["completed_at"] = datetime.now(timezone.utc).isoformat()
                persist(session, "task_completed", {"completion_source": "automatic_execution"})
                return
            await asyncio.sleep(0)
    except ProviderError as exc:
        session = find_session(session_id)
        session["status"] = "failed"
        session["error"] = {"message": exc.public_message, "diagnostics": exc.diagnostics}
        if exc.usage_record:
            session.setdefault("model_usage", []).append(exc.usage_record)
        persist(session, "task_failed", session["error"])
    except Exception as exc:
        session = find_session(session_id)
        session["status"] = "failed"
        session["error"] = {"message": str(exc)}
        persist(session, "task_failed", session["error"])


def _schedule_auto_execution(session: dict) -> None:
    if session.get("entrypoint") != "assistant" or session.get("status") == "awaiting_clarification":
        return
    running = _execution_tasks.get(session["id"])
    if running is not None and not running.done():
        return
    session["pause_requested"] = False
    session["status"] = "running"
    session["current_step_id"] = None
    persist(session, "execution_started", {"mode": "automatic"})
    _execution_tasks[session["id"]] = asyncio.create_task(_auto_execute(session["id"]))


def provider_http_error(exc: ProviderError) -> HTTPException:
    return HTTPException(502, detail={"message": exc.public_message, "diagnostics": exc.diagnostics})


def set_session_call_context(provider, session_id: str, condition: InterfaceCondition, operation_type: str, scenario_id: str | None = None, parent_operation: str | None = None) -> None:
    setter = getattr(provider, "set_call_context", None)
    if setter:
        setter(run_id=f"session:{session_id}", trial_id=session_id, session_id=session_id, scenario_id=scenario_id, condition=condition.value, operation_type=operation_type, parent_operation=parent_operation)


def scenario_by_id(scenario_id: str | None) -> dict | None:
    if scenario_id is None:
        return None
    path = ROOT / "data" / "task_suite.json"
    suite = json.loads(path.read_text(encoding="utf-8"))
    found = next((item for item in suite["scenarios"] if item["id"] == scenario_id), None)
    if not found:
        raise HTTPException(404, "Scenario not found")
    return found


class CreateSessionRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)


class ResearchSessionRequest(CreateSessionRequest):
    interface_condition: InterfaceCondition = InterfaceCondition.ADAPTIVE
    clarification_condition: ClarificationCondition = ClarificationCondition.WITH_CLARIFICATION
    scenario_id: str | None = None


class EvaluationRequest(BaseModel):
    hypothesis: Literal["ALL", "H1", "H2", "H3"] = "ALL"


class AnswerRequest(BaseModel):
    answers: dict[str, str] = {}
    skipped: bool = False


class ViewRequest(BaseModel):
    view: str


class StepRequest(BaseModel):
    step_id: str | None = None


class InteractionEventRequest(BaseModel):
    kind: Literal["pause_requested", "detail_expanded", "detail_collapsed", "steering_action"]


@router.get("/scenarios")
@router.get("/research/scenarios")
async def scenarios() -> dict:
    path = ROOT / "data" / "task_suite.json"
    suite = json.loads(path.read_text(encoding="utf-8"))
    return {"suite_version": suite["suite_version"], "scenarios": [{"id": s["id"], "title": s["title"], "cell": s["cell"], "initial_prompt": s["initial_prompt"], "gold": s["gold"], "cell_rationale": s["cell_rationale"]} for s in suite["scenarios"]]}


@router.get("/evaluation/runs")
async def evaluation_runs() -> dict:
    rows = store().recent_evaluations(200)
    runs: dict[str, dict] = {}
    for row in rows:
        run = runs.setdefault(row["run_id"], {"run_id": row["run_id"], "provider": row["provider"], "record_count": 0})
        run["record_count"] += 1
    return {"runs": list(runs.values())[:20]}


@router.get("/evaluation/runs/{run_id}/export")
async def export_evaluation(run_id: str, format: str = "jsonl"):
    suffixes = {"jsonl":".jsonl", "summary":".md", "review":"_review_outputs.csv", "key":"_condition_key.csv",
                "calls":"_calls.jsonl", "manifest":"_manifest.json", "allocation":"_allocation.csv",
                "comparisons":"_comparisons.csv", "results":"_results.md", "chart":"_comparisons.svg"}
    if not re.fullmatch(r"(?:mock|gemini)-\d{8}T\d{6}Z-[a-f0-9]{8}", run_id) or format not in suffixes:
        raise HTTPException(422, "Invalid evaluation export request")
    base = ROOT / "evaluation" / "outputs"
    path = (base / f"{run_id}{suffixes[format]}").resolve()
    if path.parent != base.resolve() or not path.is_file():
        raise HTTPException(404, "Evaluation export not found")
    return FileResponse(path, filename=path.name)


async def create_and_store_session(prompt: str, condition: InterfaceCondition, clarification: ClarificationCondition, selected: dict | None, entrypoint: str) -> dict:
    session_id = str(uuid4())
    try:
        provider = get_provider(get_settings())
        set_session_call_context(provider, session_id, condition, "initial_analysis", selected.get("id") if selected else None, "analyze")
        session = await asyncio.to_thread(create_session, prompt, condition, clarification, selected, provider, session_id)
    except ProviderError as exc:
        raise provider_http_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from exc
    if selected:
        session["research_gold"] = selected["gold"]
        session["research_cell_rationale"] = selected["cell_rationale"]
    session["entrypoint"] = entrypoint
    persist(session, "task_started", {"entrypoint": entrypoint, "scenario_id": session["scenario_id"], "interface_condition": session["interface_condition"], "clarification_condition": session["clarification_condition"]})
    persist(session, "session_started", {"provider": session["provider"], "model": session["model"]})
    persist(session, "initial_task_submitted", {"prompt": prompt})
    persist(session, "presentation_selected", {"presentation": session["view"], "selection_source": "runtime_policy" if condition == InterfaceCondition.ADAPTIVE else "controlled_condition"})
    if session.get("clarification_card"):
        persist(session, "clarification_displayed", {"question": session["clarification_card"].get("question"), "field_count": len(session["clarification_card"].get("fields", []))})
    else:
        _schedule_auto_execution(session)
    return session


@router.post("/sessions")
async def start_session(request: CreateSessionRequest) -> dict:
    """Participant-facing task entry with automatic adaptive/clarification defaults."""
    return await create_and_store_session(request.prompt, InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, None, "assistant")


@router.post("/research/sessions")
async def start_research_session(request: ResearchSessionRequest) -> dict:
    """Controlled scenario entry; experimental conditions live under /research."""
    selected = scenario_by_id(request.scenario_id)
    return await create_and_store_session(request.prompt, request.interface_condition, request.clarification_condition, selected, "research_console")


@router.post("/research/evaluations")
async def run_research_evaluation(request: EvaluationRequest) -> dict:
    """Run deterministic fixture comparisons only; never initialize the configured live provider."""
    from evaluation.run_evaluation import _run_mock_persisted, load_suite, write_outputs

    suite = load_suite()
    run_id = f"mock-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:8]}"
    hypotheses = None if request.hypothesis == "ALL" else {request.hypothesis}
    records = _run_mock_persisted(suite, run_id, hypotheses or {"H1","H2","H3"}, None, store(), resume=False, retry_failed=False)
    jsonl, summary, review, key = write_outputs(suite, records, run_id, "mock", store=store())
    conditions = sorted({row["condition"] for row in records})
    return {"run_id": run_id, "provider": "mock", "hypothesis": request.hypothesis, "record_count": len(records), "conditions": conditions, "exports": {"jsonl": str(jsonl.relative_to(ROOT)), "summary": str(summary.relative_to(ROOT)), "review": str(review.relative_to(ROOT)), "condition_key": str(key.relative_to(ROOT))}}


@router.get("/sessions/{session_id}")
async def get_session(session_id: str) -> dict:
    session = find_session(session_id)
    return {**session, "events": store().list_events(session_id)}


@router.post("/sessions/{session_id}/events")
async def log_interaction_event(session_id: str, request: InteractionEventRequest) -> dict:
    session = find_session(session_id)
    # Browser telemetry accepts event kinds only; arbitrary client payloads are
    # discarded so secrets or task text cannot be smuggled into the event log.
    persist(session, request.kind, {})
    return {"recorded": True, "session_id": session_id, "kind": request.kind}


@router.get("/research/sessions/export")
async def export_sessions():
    """Export stored interactive sessions and timestamped events for later participant analysis."""
    output = StringIO()
    fields = ["session_id", "event_timestamp", "event_kind", "provider", "model", "interface_condition", "clarification_condition", "scenario_id", "details"]
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for session in store().list_sessions():
        for event in store().list_events(session["id"]):
            writer.writerow({"session_id":session["id"], "event_timestamp":event.get("created_at"), "event_kind":event.get("kind"), "provider":session.get("provider"), "model":session.get("model"), "interface_condition":session.get("interface_condition"), "clarification_condition":session.get("clarification_condition"), "scenario_id":session.get("scenario_id"), "details":json.dumps({key:value for key,value in event.items() if key not in {"created_at","kind"}},ensure_ascii=False)})
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition":"attachment; filename=interactive_sessions.csv"})


@router.post("/sessions/{session_id}/clarify")
async def answer_clarification(session_id: str, request: AnswerRequest) -> dict:
    session = find_session(session_id)
    if session["status"] != "awaiting_clarification":
        raise HTTPException(409, "This session has no pending clarification card")
    try:
        provider = get_provider(get_settings())
        set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]), "initial_planning", session.get("scenario_id"), "plan")
        await asyncio.to_thread(apply_clarification, session, request.answers, request.skipped, provider)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ProviderError as exc:
        raise provider_http_error(exc) from exc
    persist(session, "clarification_skipped" if request.skipped else "clarification_answered", session["clarification"])
    _schedule_auto_execution(session)
    return session


@router.post("/sessions/{session_id}/pause")
async def pause_session(session_id: str) -> dict:
    session = find_session(session_id)
    if session.get("entrypoint") != "assistant" or session.get("status") not in {"running", "ready"}:
        raise HTTPException(409, "This task cannot be paused in its current state")
    session["pause_requested"] = True
    persist(session, "pause_requested", {"boundary": "next_safe_step_boundary", "current_step_id": session.get("current_step_id")})
    return session


@router.post("/sessions/{session_id}/resume")
async def resume_session(session_id: str) -> dict:
    session = find_session(session_id)
    if session.get("entrypoint") != "assistant" or session.get("status") != "paused_at_boundary":
        raise HTTPException(409, "This task is not paused at a step boundary")
    _schedule_auto_execution(session)
    persist(session, "session_resumed", {"after_action": "user_continue"})
    return session


def ensure_plan(session: dict) -> TaskPlan:
    if session["status"] == "awaiting_clarification":
        raise HTTPException(409, "Answer or skip the clarification card before execution")
    if session["plan"] is None:
        spec = session["analysis"]
        try:
            provider = get_provider(get_settings())
            set_session_call_context(provider, session["id"], InterfaceCondition(session["interface_condition"]), "initial_planning", session.get("scenario_id"), "plan")
            plan = make_plan(session["prompt"], spec["complexity"]["label"] == "complex", provider=provider, revision_tags=session.get("revision_tags"))
        except ProviderError as exc:
            raise provider_http_error(exc) from exc
        session["plan"] = plan.model_dump(mode="json")
        session["status"] = "ready"
    return TaskPlan.model_validate(session["plan"])


@router.post("/sessions/{session_id}/view")
async def change_view(session_id: str, request: ViewRequest) -> dict:
    if request.view not in {"compact", "structured"}:
        raise HTTPException(422, "View must be compact or structured")
    session = find_session(session_id)
    previous = session["view"]
    session["view"] = request.view
    persist(session, "interface_override", {"from": previous, "to": request.view})
    persist(session, "presentation_selected", {"presentation": request.view, "selection_source": "user_override"})
    return session


@router.post("/sessions/{session_id}/steps/next")
async def execute_next(session_id: str, request: StepRequest) -> dict:
    session = find_session(session_id)
    plan = ensure_plan(session)
    pending = next((step for step in plan.steps if step.status == "pending"), None)
    if pending is None:
        session["status"] = "completed"
        return session
    if request.step_id and request.step_id != pending.id:
        raise HTTPException(409, "Steps must execute in dependency order")
    if any(dep not in {s.id for s in plan.steps if s.status == "completed"} for dep in pending.depends_on):
        raise HTTPException(409, "Step dependencies are not complete")
    try:
        provider = get_provider(get_settings())
        set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]), "task_step_execution", session.get("scenario_id"), "execute_step")
        output, usage = provider.generate("execute_step", {"description": pending.description, "task_prompt": session["prompt"], "assumptions": session["assumptions"]})
    except ProviderError as exc:
        raise provider_http_error(exc) from exc
    pending.status = StepStatus.COMPLETED
    pending.output_summary = output["summary"]
    session["plan"] = plan.model_dump(mode="json")
    session["results"].append({"step_id": pending.id, **output})
    session["status"] = "completed" if all(s.status == "completed" for s in plan.steps) else "paused_at_boundary"
    if session["status"] == "completed":
        from datetime import datetime, timezone
        session["completed_at"] = datetime.now(timezone.utc).isoformat()
    session.setdefault("model_usage", []).extend(usage.call_records or [{"provider": usage.provider, "model": usage.model, "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens, "total_tokens": usage.total_tokens, "simulated": usage.simulated}])
    persist(session, "step_completed", {"step_id": pending.id, "summary": output["summary"], "usage_is_simulated": usage.simulated})
    persist(session, "steering_action", {"action": "continue_step", "step_id": pending.id})
    if session["status"] == "completed":
        persist(session, "task_completed", {"completion_source": "all_steps_completed"})
    return session


@router.post("/sessions/{session_id}/revise")
async def revise(session_id: str, request: RevisionRequest) -> dict:
    session = find_session(session_id)
    revision_start = perf_counter()
    if session["status"] == "awaiting_clarification":
        raise HTTPException(409, "Resolve the initial clarification before revising")
    if session.get("entrypoint") == "assistant" and session["status"] not in {"paused_at_boundary", "completed"}:
        raise HTTPException(409, "Pause at a step boundary before revising this task")
    plan = ensure_plan(session)
    # Every endpoint returns control at a discrete boundary; no generation runs in the background.
    try:
        provider = get_provider(get_settings())
        operation_type = "full_regeneration" if request.strategy == "FULL_REGENERATION" else "revision_interpretation"
        set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]), operation_type, session.get("scenario_id"), "revise")
        if provider.name == "gemini":
            interpretation, usage = provider.generate("revise", {"change_request": request.change_request, "known_constraint_tags": sorted({tag for step in plan.steps for tag in step.constraint_tags}), "known_steps": [{"step_id": step.id, "description": step.description, "constraint_tags": step.constraint_tags, "depends_on": step.depends_on} for step in plan.steps]})
            request = RevisionRequest(change_request=request.change_request, changed_constraint_tags=interpretation["changed_constraint_tags"], directly_affected_step_ids=interpretation.get("directly_affected_step_ids", []), updated_constraints=interpretation["updated_constraints"], mapping_confident=interpretation["mapping_confident"], strategy=request.strategy)
            session.setdefault("model_usage", []).extend(usage.call_records)
        directly = ({step.id for step in plan.steps if set(step.constraint_tags) & set(request.changed_constraint_tags)} | (set(request.directly_affected_step_ids) & {step.id for step in plan.steps}))
        from app.core.revision import downstream_closure
        affected = set(step.id for step in plan.steps) if not request.mapping_confident or not directly or set(request.changed_constraint_tags) - {tag for step in plan.steps for tag in step.constraint_tags} or set(request.directly_affected_step_ids) - {step.id for step in plan.steps} else downstream_closure(plan, directly)
        if request.strategy.value == "FULL_REGENERATION":
            revised_prompt = f"{session['prompt']}\n\nRequested revision: {request.change_request}"
            plan_payload = {"user_prompt": revised_prompt, "clarification_answers": request.updated_constraints,
                            "complexity": session["analysis"]["complexity"]["label"],
                            "revision_request": request.change_request,
                            "initial_plan_snapshot": plan.model_dump(mode="json"),
                            "instruction": "Regenerate the full plan from the original task and apply the requested changes. Do not preserve prior step outputs."}
            if provider.name == "gemini":
                set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]), "full_regeneration", session.get("scenario_id"), "plan")
                regenerated_plan, usage = provider.generate("plan", plan_payload)
                session.setdefault("model_usage", []).extend(_usage_records(usage))
                revised_plan = TaskPlan.model_validate(regenerated_plan)
            else:
                from app.core.workflow import make_plan as deterministic_plan
                fallback_plan = deterministic_plan(session["prompt"], True, revision_tags=request.changed_constraint_tags)
                regenerated_plan, usage = provider.generate("plan", {**plan_payload, "plan":fallback_plan.model_dump(mode="json")})
                session.setdefault("model_usage", []).extend(_usage_records(usage))
                revised_plan = TaskPlan.model_validate(regenerated_plan)
            for step in revised_plan.steps:
                set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]), "full_regeneration", session.get("scenario_id"), "execute_step")
                output, usage = provider.generate("execute_step", {"description":step.description, "task_prompt":revised_prompt,
                    "change_request":request.change_request, "updated_constraints":request.updated_constraints,
                    "upstream_outputs":{s.id:s.output_summary for s in revised_plan.steps if s.id in step.depends_on}})
                step.status = StepStatus.COMPLETED
                step.output_summary = output["summary"]
                session.setdefault("model_usage", []).extend(_usage_records(usage))
            summary = {"plan":revised_plan, "directly_affected":sorted(directly),
                       "affected":sorted({step.id for step in plan.steps}), "preserved":[],
                       "regenerated":[step.id for step in revised_plan.steps], "fallback":False,
                       "preservation_ratio":0.0}
        else:
            outputs = {}
            for step in plan.steps:
                if step.id in affected:
                    set_session_call_context(provider, session_id, InterfaceCondition(session["interface_condition"]), "selective_regeneration", session.get("scenario_id"), "execute_step")
                    output, usage = provider.generate("execute_step", {"description": step.description, "task_prompt": session["prompt"], "change_request": request.change_request, "updated_constraints": request.updated_constraints, "upstream_outputs": {s.id: s.output_summary for s in plan.steps if s.id in step.depends_on}})
                    outputs[step.id] = output["summary"]
                    session.setdefault("model_usage", []).extend(_usage_records(usage))
            summary = apply_revision(plan, request, regenerated_outputs=outputs)
    except ProviderError as exc:
        raise provider_http_error(exc) from exc
    session["plan"] = summary["plan"].model_dump(mode="json")
    session["status"] = "completed"
    session["corrective_turns"] += 1
    session["revision"] = {key: value for key, value in summary.items() if key != "plan"}
    session["revision"]["change_request"] = request.change_request
    session["revision"]["updated_constraints"] = request.updated_constraints
    session["revision"]["strategy"] = request.strategy.value
    session["revision"]["elapsed_seconds"] = perf_counter() - revision_start
    from datetime import datetime, timezone
    session["completed_at"] = datetime.now(timezone.utc).isoformat()
    persist(session, "revision_applied", session["revision"])
    persist(session, "user_revision_requested", {"change_request": request.change_request, "corrective_turn": session["corrective_turns"]})
    persist(session, "session_resumed", {"after_action": "revision_applied"})
    persist(session, "task_completed", {"completion_source": "revision_applied"})
    return session