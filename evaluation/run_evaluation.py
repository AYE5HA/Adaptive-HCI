"""Scenario runner and export helpers for Adaptive-HCI.

The public research package supports deterministic mock runs by default. Live
provider calls are opt-in and use the same configured provider interface as the
application; no automatic fallback from Gemini to mock is permitted.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from app.config import get_settings
from app.core.revision import apply_revision, plan_revision
from app.models.domain import RevisionRequest, StepStatus, TaskPlan, TaskStep
from app.persistence.store import Store
from app.services.llm.factory import get_provider
from app.services.llm.gemini import ProviderError
from evaluation.metrics import constraint_satisfaction, information_quantity, preservation_ratio, provider_usage

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "evaluation" / "outputs"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_suite() -> dict:
    return json.loads((ROOT / "data" / "task_suite.json").read_text(encoding="utf-8"))


def _selected_scenarios(suite: dict, scenario_ids: set[str] | None) -> list[dict]:
    scenarios = suite["scenarios"]
    if scenario_ids is not None:
        scenarios = [s for s in scenarios if s["id"] in scenario_ids]
    return scenarios


def trial_plan(suite: dict, hypotheses: set[str] | None = None,
               scenario_ids: set[str] | None = None) -> list[dict]:
    selected = hypotheses or {"H1", "H2", "H3"}
    scenarios = _selected_scenarios(suite, scenario_ids)
    plans: list[dict] = []
    for scenario in scenarios:
        cell = scenario["cell"]
        sid = scenario["id"]
        if "H1" in selected and cell in {"simple_ambiguous", "complex_ambiguous"}:
            for condition in ["WITHOUT_CLARIFICATION", "WITH_CLARIFICATION"]:
                plans.append({"trial_id": f"H1:{sid}:{condition}", "hypothesis": "H1", "scenario_id": sid, "condition": condition, "repetition": 1})
        if "H2" in selected:
            for condition in ["ADAPTIVE", "STATIC_COMPACT", "STATIC_STRUCTURED"]:
                plans.append({"trial_id": f"H2:{sid}:{condition}", "hypothesis": "H2", "scenario_id": sid, "condition": condition, "repetition": 1})
        if "H3" in selected and cell in {"complex_clear", "complex_ambiguous"}:
            for condition in ["FULL_REGENERATION", "SELECTIVE_CONTINUATION"]:
                plans.append({"trial_id": f"H3:{sid}:{condition}", "hypothesis": "H3", "scenario_id": sid, "condition": condition, "repetition": 1})
    return plans


def preflight(suite: dict, hypotheses: set[str] | None = None,
              scenario_ids: set[str] | None = None) -> dict:
    plans = trial_plan(suite, hypotheses, scenario_ids)
    # Conservative upper bound for analysis, plan, step execution, revision and
    # separate rubric calls. Retries/schema repair remain governed by CallBudget.
    estimate = 0
    for item in plans:
        h = item["hypothesis"]
        # Live H3 has a shared checkpoint, full-plan regeneration, a selective
        # branch, and six separate judge calls. 100 is the upper bound for the
        # current max-size 30-step plan, excluding retries/schema repair.
        estimate += {"H1": 4, "H2": 2, "H3": 100}[h]
    return {"trial_records": len(plans), "estimated_provider_calls_without_retries": estimate,
            "hypotheses": sorted(hypotheses or {"H1", "H2", "H3"}),
            "scenario_count": len(_selected_scenarios(suite, scenario_ids))}


def live_call_upper_bound(suite: dict) -> int:
    return preflight(suite, {"H1", "H2", "H3"})["estimated_provider_calls_without_retries"]


def _task_quality_unknown(scenario: dict) -> dict:
    values = {str(index): None for index, _ in enumerate(scenario.get("required_constraints", []), 1)}
    return constraint_satisfaction(values)


def _simple_mock_output(scenario: dict) -> str:
    features = scenario.get("expected_plan", {}).get("features", [])
    title = scenario.get("title", "the task")
    return f"Example plan for {title.lower()}: " + "; ".join(features or ["prepare the requested result"]) + "."


def simulate_mock(suite: dict, records: list[dict], run_id: str,
                  hypotheses: set[str] | None = None,
                  scenario_ids: set[str] | None = None) -> list[dict]:
    """Generate deterministic synthetic records; never label them participant data."""
    by_id = {s["id"]: s for s in suite["scenarios"]}
    for allocation in trial_plan(suite, hypotheses, scenario_ids):
        scenario = by_id[allocation["scenario_id"]]
        h, condition = allocation["hypothesis"], allocation["condition"]
        sid = scenario["id"]
        output_text = _simple_mock_output(scenario)
        rec: dict = {
            **allocation, "run_id": run_id, "timestamp": utc_now(),
            "scenario_suite_version": suite.get("suite_version", "unknown"),
            "provider": "mock", "model": "deterministic-fixtures-v1",
            "participants": 0,
            "gold_labels": scenario["gold"],
            "runtime_predictions": None,
            "runtime_prediction_source": "not_run_in_mock_fixture",
            "clarification": None,
            "clarification_interactions": {"count": 0, "metric_source": "simulated"},
            "corrective_turns": {"count": 0, "metric_source": "simulated_fixture_run; no participants"},
            "task_completion": {"status": "generated_for_review",
                                 "constraint_satisfaction": _task_quality_unknown(scenario)},
            "output_id": hashlib.sha256(f"{run_id}:{allocation['trial_id']}".encode()).hexdigest()[:16],
            "output_text": output_text,
            "provider_usage_records": [],
            "usage": {"provider": "mock", "simulated_call_count": 0,
                      "provider_reported_input_tokens": None,
                      "provider_reported_output_tokens": None,
                      "provider_reported_total_tokens": None,
                      "metric_source": "simulated"},
            "elapsed_seconds": 0.0,
            "elapsed_metric_source": "synthetic_fixture; not participant time",
            "review_text": output_text,
        }
        if h == "H1":
            shown = condition == "WITH_CLARIFICATION"
            rec["clarification"] = {"shown": shown, "scripted": True} if shown else None
            rec["clarification_interactions"] = {"count": 1 if shown else 0, "metric_source": "simulated"}
            rec["scripted_user_response"] = "Fixture response; not a participant response." if shown else None
        elif h == "H2":
            view = "compact" if condition == "STATIC_COMPACT" or (condition == "ADAPTIVE" and scenario["gold"]["complexity"] == "simple") else "structured"
            steps = 1 if view == "compact" else 3
            controls = 2 if view == "compact" else 4
            displayed = output_text if view == "compact" else output_text + "\nVisible steps: assess, prepare, review."
            rec.update({"clarification_condition": "WITHOUT_CLARIFICATION",
                        "interface_condition": condition,
                        "view": view,
                        "view_selection_source": "synthetic_gold_fixture; not classifier output",
                        "displayed_output_text": displayed,
                        "interface_information": information_quantity(displayed, steps, controls),
                        "preserved_step_ids": [], "regenerated_step_ids": [],
                        "revision_fallback": False,
                        "usage": {"provider": "mock", "simulated_call_count": 0,
                                  "provider_reported_input_tokens": None,
                                  "provider_reported_output_tokens": None,
                                  "provider_reported_total_tokens": None,
                                  "metric_source": "simulated"}})
        elif h == "H3":
            all_ids = ["step_1", "step_2", "step_3"]
            selective = condition == "SELECTIVE_CONTINUATION"
            preserved = ["step_1"] if selective else []
            regenerated = ["step_2", "step_3"] if selective else all_ids
            rec.update({"revision_checkpoint": hashlib.sha256(f"{sid}:shared-snapshot".encode()).hexdigest(),
                        "preserved_step_ids": preserved,
                        "regenerated_step_ids": regenerated,
                        "preservation_ratio": preservation_ratio(all_ids, preserved),
                        "revision_fallback": False,
                        "actual_strategy": condition,
                        "usage": {"provider": "mock", "simulated_call_count": len(regenerated),
                                  "provider_reported_input_tokens": None,
                                  "provider_reported_output_tokens": None,
                                  "provider_reported_total_tokens": None,
                                  "metric_source": "simulated"}})
        rec.setdefault("interface_information", information_quantity(output_text, 1, 2))
        rec.setdefault("preserved_step_ids", [])
        rec.setdefault("regenerated_step_ids", [])
        records.append(rec)
    return records


def _summarize(records: list[dict], run_id: str, provider: str) -> str:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in records:
        grouped[(row["hypothesis"], row["condition"])].append(row)
    lines = ["# Automated scenario evaluation results", "", f"Run: `{run_id}`", f"Provider: **{provider.upper()}**", "",
             "These are scenario-based system measurements. There were no human participants. Task-quality checks remain unknown and require blinded manual review.", "",
             "## Trial and condition results", "", "| Hypothesis | Condition | Planned | Completed | Failed | Information characters mean |", "|---|---|---:|---:|---:|---:|"]
    for (hypothesis, condition), rows in sorted(grouped.items()):
        chars = [r.get("interface_information", {}).get("characters") for r in rows]
        vals = [v for v in chars if isinstance(v, (int, float))]
        mean_chars = f"{statistics.mean(vals):.1f}" if vals else "unavailable"
        lines.append(f"| {hypothesis} | `{condition}` | {len(rows)} | {len(rows)} | 0 | {mean_chars} |")
    lines += ["", "## Interpretation limits", "", "H1 response choices are scripted fixtures, not real user behavior. H2 character/step/control quantities are objective display proxies; no interaction effort or perceived overload was measured. H3 elapsed times are local system measurements, not participant task time. The scenario suite is synthetic and is not an externally validated benchmark.", ""]
    return "\n".join(lines)


def write_outputs(suite: dict, records: list[dict], run_id: str, provider: str,
                  output_dir: Path | None = None, store: Store | None = None):
    output_dir = Path(output_dir or OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = output_dir / f"{run_id}.jsonl"
    summary_path = output_dir / f"{run_id}.md"
    review_path = output_dir / f"{run_id}_review_outputs.csv"
    key_path = output_dir / f"{run_id}_condition_key.csv"
    manifest_path = output_dir / f"{run_id}_manifest.json"
    allocation_path = output_dir / f"{run_id}_allocation.csv"
    comparisons_path = output_dir / f"{run_id}_comparisons.csv"
    results_path = output_dir / f"{run_id}_results.md"

    started = min((r.get("timestamp", utc_now()) for r in records), default=utc_now())
    finished = utc_now()
    settings = get_settings()
    judge_models = sorted({record["judge_model"] for record in records if record.get("judge_model")})
    judge_temperatures = sorted({record["automated_quality_evaluation"].get("judge_temperature")
                                 for record in records
                                 if record.get("automated_quality_evaluation", {}).get("judge_temperature") is not None})
    judge_repetitions = sorted({record["judge_repetitions"] for record in records if record.get("judge_repetitions")})
    metadata = {"record_type": "run_metadata", "run_id": run_id, "provider": provider,
                "suite_version": suite.get("suite_version", "unknown"), "started_at": started,
                "completed_at": finished, "trial_count": len(records), "record_count": len(records),
                "completed_trials": len(records), "failed_trials": 0, "participants": 0,
                "application_version": settings.app_version,
                "judge_models": judge_models,
                "judge_temperatures": judge_temperatures,
                "judge_repetitions": judge_repetitions,
                "status": "completed", "interpretation": "Automated scenario evaluation; no participant evidence."}
    with jsonl_path.open("w", encoding="utf-8") as f:
        f.write(json.dumps(metadata, ensure_ascii=False) + "\n")
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    summary = _summarize(records, run_id, provider)
    summary_path.write_text(summary, encoding="utf-8")
    results_path.write_text(summary, encoding="utf-8")

    criteria_by_scenario = {s["id"]: s.get("required_constraints", []) for s in suite["scenarios"]}
    with review_path.open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["output_id", "scenario_id", "criterion_id", "criterion_text", "score", "reviewer_notes", "output_text"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in records:
            for index, criterion in enumerate(criteria_by_scenario.get(row["scenario_id"], []), 1):
                writer.writerow({"output_id": row["output_id"], "scenario_id": row["scenario_id"],
                                 "criterion_id": f"constraint_{index:02d}", "criterion_text": criterion,
                                 "score": "", "reviewer_notes": "", "output_text": row.get("displayed_output_text", row.get("output_text", ""))})
    with key_path.open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["output_id", "run_id", "trial_id", "scenario_id", "hypothesis", "condition"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({key: row.get(key, "") for key in fields})
    with allocation_path.open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["trial_id", "hypothesis", "scenario_id", "condition", "repetition"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({key: row.get(key, "") for key in fields})
    with comparisons_path.open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["hypothesis", "condition", "record_count", "mean_information_characters", "mean_preservation_ratio"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for row in records: grouped[(row["hypothesis"], row["condition"])].append(row)
        for (hypothesis, condition), rows in sorted(grouped.items()):
            infos = [r.get("interface_information", {}).get("characters") for r in rows]
            infos = [v for v in infos if isinstance(v, (int, float))]
            ratios = [r.get("preservation_ratio", {}).get("ratio") for r in rows]
            ratios = [v for v in ratios if isinstance(v, (int, float))]
            writer.writerow({"hypothesis": hypothesis, "condition": condition, "record_count": len(rows),
                             "mean_information_characters": statistics.mean(infos) if infos else "",
                             "mean_preservation_ratio": statistics.mean(ratios) if ratios else ""})
    manifest = {**metadata, "evaluation_configuration_version": "adaptive-hci-eval-v3",
                "prompt_schema_version": "task-spec-v1/plan-v1/evaluator-v1",
                "scenario_ids": sorted({r["scenario_id"] for r in records}),
                "input_output_artifacts": [jsonl_path.name, review_path.name, key_path.name, allocation_path.name]}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    if store is not None:
        store.save_run(run_id, {**metadata, "provider": provider})
        for row in records:
            store.save_trial(run_id, row["trial_id"], row["scenario_id"], row["hypothesis"], row["condition"], "completed", row)
            for call in row.get("provider_usage_records", []):
                if call.get("call_id"):
                    store.save_provider_call(call)
    return jsonl_path, summary_path, review_path, key_path


def _run_mock_persisted(suite: dict, run_id: str, hypotheses: set[str], scenario_ids: set[str] | None,
                        store: Store, resume: bool = False, retry_failed: bool = False) -> list[dict]:
    if resume:
        stored = [row for row in store.list_trials(run_id) if row.get("record")]
        if stored and not retry_failed:
            return [row["record"] for row in stored]
    rows: list[dict] = []
    simulate_mock(suite, rows, run_id, hypotheses, scenario_ids)
    for row in rows:
        store.save_trial(run_id, row["trial_id"], row["scenario_id"], row["hypothesis"], row["condition"], "completed", row)
    store.save_run(run_id, {"status": "completed", "provider": "mock", "record_count": len(rows), "participants": 0})
    return rows


def _h2_base_session_from_artifact(artifact: dict) -> dict:
    if isinstance(artifact.get("session"), dict):
        return artifact["session"]
    return artifact


def _score_live_output(
    scenario: dict,
    output_text: str,
    evaluator,
    *,
    repetitions: int = 3,
    context: dict | None = None,
) -> dict:
    """Score with a separate judge; use majority agreement across three calls."""
    if repetitions != 3:
        raise ValueError("The live rubric protocol currently requires exactly three judgements")
    criteria = [
        {"criterion_id": f"constraint_{i:02d}", "criterion_text": text}
        for i, text in enumerate(scenario.get("required_constraints", []), 1)
    ]
    if not evaluator:
        raise ValueError("A separate judge provider is required for live scoring")
    samples = []
    judge_usages = []
    for repetition in range(repetitions):
        call_context = {
            **(context or {}),
            "operation_type": "independent_rubric_judgement",
            "parent_operation": f"evaluate_sample_{repetition + 1}",
        }
        _set_provider_context(evaluator, **call_context)
        parsed, usage = evaluator.generate(
            "evaluate",
            {"criteria": criteria, "final_output": output_text},
        )
        samples.append(parsed)
        judge_usages.append(usage)

    indexed_samples = [
        {item["criterion_id"]: item for item in sample.get("criteria", [])}
        for sample in samples
    ]
    scored = []
    answers: dict[str, bool | None] = {}
    lower_output = output_text.casefold()
    for criterion in criteria:
        items = [sample.get(criterion["criterion_id"], {}) for sample in indexed_samples]
        votes: dict[str, list[dict]] = defaultdict(list)
        for item in items:
            score = item.get("score", "UNSCORABLE")
            if score not in {"SATISFIED", "PARTIALLY_SATISFIED", "NOT_SATISFIED", "UNSCORABLE"}:
                score = "UNSCORABLE"
            votes[score].append(item)
        winner, winning_items = max(votes.items(), key=lambda pair: len(pair[1]))
        score = winner if len(winning_items) >= 2 else "UNSCORABLE"
        evidence = next((item.get("evidence", "") for item in winning_items if item.get("evidence")), "")
        evidence_verified = bool(evidence and evidence.casefold() in lower_output)
        if score in {"SATISFIED", "PARTIALLY_SATISFIED"} and not evidence_verified:
            score = "UNSCORABLE"
        answers[criterion["criterion_id"]] = (
            True if score == "SATISFIED"
            else False if score == "NOT_SATISFIED"
            else None
        )
        scored.append({
            "criterion_id": criterion["criterion_id"],
            "criterion_text": criterion["criterion_text"],
            "score": score,
            "evidence": evidence,
            "evidence_verified": evidence_verified,
            "vote_counts": {label: len(vote_items) for label, vote_items in votes.items()},
        })

    usage = {
        "input_tokens": sum(u.input_tokens for u in judge_usages if u.input_tokens is not None)
            if any(u.input_tokens is not None for u in judge_usages) else None,
        "output_tokens": sum(u.output_tokens for u in judge_usages if u.output_tokens is not None)
            if any(u.output_tokens is not None for u in judge_usages) else None,
        "total_tokens": sum(u.total_tokens for u in judge_usages if u.total_tokens is not None)
            if any(u.total_tokens is not None for u in judge_usages) else None,
        "calls": len(judge_usages),
    }
    deterministic_checks = [
        {
            "criterion_id": criterion["criterion_id"],
            "exact_phrase_present": criterion["criterion_text"].casefold() in lower_output,
        }
        for criterion in criteria if len(criterion["criterion_text"]) < 45
    ]
    return {
        "criteria": scored,
        "summary": samples[0].get("summary", ""),
        "constraint_satisfaction": constraint_satisfaction(answers),
        "deterministic_literal_checks": deterministic_checks,
        "metric_source": "separate_judge_model_majority_of_three_not_human_review",
        "judge_model": evaluator.model,
        "judge_temperature": getattr(evaluator, "temperature", None),
        "judge_repetitions": repetitions,
        "usage": usage,
        "_judge_usage_records": judge_usages,
    }


def _json_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _set_provider_context(provider, **context):
    if hasattr(provider, "set_call_context"):
        provider.set_call_context(**context)


def _call(provider, operation: str, payload: dict, context: dict, calls: list[dict]):
    _set_provider_context(provider, **context, parent_operation=operation)
    before = len(getattr(provider, "call_history", []))
    result, usage = provider.generate(operation, payload)
    new = list(getattr(provider, "call_history", []))[before:]
    if usage.call_records:
        new = usage.call_records
    calls.extend(new)
    return result, usage


def _usage_sum(usages: list, exclude: set[int] | None = None) -> dict:
    records = [u for index, u in enumerate(usages) if exclude is None or index not in exclude]
    return {"provider": records[0].provider if records else None,
            "input_tokens": sum(u.input_tokens for u in records if u.input_tokens is not None) if any(u.input_tokens is not None for u in records) else None,
            "output_tokens": sum(u.output_tokens for u in records if u.output_tokens is not None) if any(u.output_tokens is not None for u in records) else None,
            "total_tokens": sum(u.total_tokens for u in records if u.total_tokens is not None) if any(u.total_tokens is not None for u in records) else None,
            "simulated_call_count": sum(1 for u in records if u.simulated)}


def _run_live_h3(
    run_id: str,
    suite: dict,
    scenario: dict,
    provider,
    store: Store,
    condition_order_seed: str,
    *,
    judge_provider=None,
) -> list[dict]:
    """Run the paired H3 branches from one completed, shared plan snapshot."""
    existing = [item for item in store.list_trials(run_id) if item.get("hypothesis") == "H3" and item.get("scenario_id") == scenario["id"] and item.get("record")]
    if len(existing) == 2:
        return [item["record"] for item in existing]

    if judge_provider is None:
        raise ValueError("A separate GEMINI_JUDGE_MODEL provider is required for live H3 scoring")
    if judge_provider is provider or judge_provider.model == provider.model:
        raise ValueError("The rubric judge must use a different model from the task generator")

    sid = scenario["id"]
    trial_ids = {"FULL_REGENERATION": f"H3:{sid}:FULL_REGENERATION",
                 "SELECTIVE_CONTINUATION": f"H3:{sid}:SELECTIVE_CONTINUATION"}
    usages: list = []
    calls: list[dict] = []
    base_context = {"run_id": run_id, "scenario_id": sid, "hypothesis": "H3",
                    "condition": "SHARED_CHECKPOINT", "operation_type": "h3_shared_checkpoint"}

    facts, use = _call(provider, "analyze", {"user_prompt": scenario["initial_prompt"]}, base_context, calls)
    usages.append(use)
    initial = TaskPlan(steps=facts["proposed_steps"])
    # Complete the shared pre-revision snapshot before branching.
    for step in initial.steps:
        result, use = _call(provider, "execute_step", {"description": step.description,
                             "task_prompt": scenario["initial_prompt"],
                             "upstream_outputs": {s.id: s.output_summary for s in initial.steps if s.id in step.depends_on}}, base_context, calls)
        usages.append(use)
        step.status = StepStatus.COMPLETED
        step.output_summary = result["summary"]
    initial_snapshot = initial.model_dump(mode="json")
    initial_hash = _json_hash(initial_snapshot)
    checkpoint_hash = _json_hash({"scenario_id": sid, "plan": initial_snapshot,
                                  "checkpoint": scenario.get("revision", {}).get("checkpoint")})
    revision = scenario.get("revision") or {}
    change_request = revision.get("request", "Apply the scenario's specified change.")
    revision_context = {**base_context, "condition": "PAIRED_REVISION", "operation_type": "revision_interpretation"}
    interpretation, revision_use = _call(provider, "revise", {
        "change_request": change_request,
        "known_constraint_tags": sorted({tag for step in initial.steps for tag in step.constraint_tags}),
        "known_steps": [{"step_id": step.id, "description": step.description,
                         "constraint_tags": step.constraint_tags, "depends_on": step.depends_on} for step in initial.steps]}, revision_context, calls)
    usages.append(revision_use)
    request = RevisionRequest(change_request=change_request,
        changed_constraint_tags=interpretation.get("changed_constraint_tags", []),
        directly_affected_step_ids=interpretation.get("directly_affected_step_ids", []),
        updated_constraints=interpretation.get("updated_constraints", {}))
    mapping = plan_revision(initial, request)
    directly = set(mapping["directly_affected"])
    fallback = mapping["fallback"]

    outputs: dict[str, dict] = {}
    for condition in ["SELECTIVE_CONTINUATION", "FULL_REGENERATION"]:
        # Each branch begins from a fresh copy of the same checkpoint snapshot.
        branch = TaskPlan.model_validate(initial_snapshot)
        branch_hash = _json_hash(branch.model_dump(mode="json"))
        preserved: list[str] = []
        regenerated: list[str] = []
        fallback_used = condition == "SELECTIVE_CONTINUATION" and fallback
        if condition == "FULL_REGENERATION" or fallback_used:
            prompt = f"{scenario['initial_prompt']}\n\nRequested revision: {change_request}"
            new_plan_data, use = _call(provider, "plan", {
                "user_prompt": prompt, "complexity": "complex", "revision_request": change_request,
                "initial_plan_snapshot": initial_snapshot,
                "instruction": "Regenerate the full plan from the original task and apply the requested change."},
                {**base_context, "condition": condition, "operation_type": "full_regeneration"}, calls)
            usages.append(use)
            revised = TaskPlan.model_validate(new_plan_data)
            for step in revised.steps:
                result, use = _call(provider, "execute_step", {"description": step.description,
                    "task_prompt": prompt, "change_request": change_request,
                    "updated_constraints": request.updated_constraints,
                    "upstream_outputs": {s.id: s.output_summary for s in revised.steps if s.id in step.depends_on}},
                    {**base_context, "condition": condition, "operation_type": "full_regeneration"}, calls)
                usages.append(use)
                step.status = StepStatus.COMPLETED
                step.output_summary = result["summary"]
            regenerated = [step.id for step in revised.steps]
            actual = "FULL_REGENERATION_FALLBACK" if fallback_used else "FULL_REGENERATION"
            fallback_flag = fallback_used
        else:
            affected = set(mapping["affected"])
            for step in branch.steps:
                if step.id in affected:
                    result, use = _call(provider, "execute_step", {"description": step.description,
                        "task_prompt": scenario["initial_prompt"], "change_request": change_request,
                        "updated_constraints": request.updated_constraints,
                        "upstream_outputs": {s.id: s.output_summary for s in branch.steps if s.id in step.depends_on}},
                        {**base_context, "condition": condition, "operation_type": "selective_regeneration"}, calls)
                    usages.append(use)
                    outputs[step.id] = result["summary"]
            applied = apply_revision(branch, request, regenerated_outputs=outputs)
            revised = applied["plan"]
            preserved = applied["preserved"]
            regenerated = applied["regenerated"]
            actual = "DEGENERATE_SELECTIVE" if mapping["degenerate_selective"] else "SELECTIVE_CONTINUATION"
            fallback_flag = False

        output_text = "\n".join(step.output_summary or "" for step in revised.steps)
        judge_context = {
            "run_id": run_id,
            "scenario_id": sid,
            "hypothesis": "H3",
            "condition": condition,
            "operation_type": "independent_rubric_judgement",
        }
        judge_calls_before = len(getattr(judge_provider, "call_history", []))
        scored = _score_live_output(
            scenario,
            output_text,
            judge_provider,
            repetitions=3,
            context=judge_context,
        )
        judge_usages = scored.pop("_judge_usage_records")
        usages.extend(judge_usages)
        judge_calls = list(getattr(judge_provider, "call_history", []))[judge_calls_before:]
        for call in judge_calls:
            if call not in calls:
                calls.append(call)
        usage_summary = _usage_sum(usages)
        revision_usage = {"input_tokens": revision_use.input_tokens,
                          "output_tokens": revision_use.output_tokens,
                          "total_tokens": revision_use.total_tokens}
        record = {"run_id": run_id, "trial_id": trial_ids[condition], "scenario_id": sid,
                  "hypothesis": "H3", "condition": condition, "provider": provider.name,
                  "model": provider.model, "output_id": hashlib.sha256(f"{run_id}:{trial_ids[condition]}".encode()).hexdigest()[:16],
                  "application_version": get_settings().app_version, "initial_plan_hash": initial_hash,
                  "shared_snapshot_hash": checkpoint_hash, "branch_start_hash": branch_hash,
                  "branch_start_hash_matches": branch_hash == initial_hash,
                  "revision_request": change_request, "revision_usage": revision_usage,
                  "usage": usage_summary, "automated_quality_evaluation": scored,
                  "judge_model": judge_provider.model, "judge_repetitions": 3,
                  "goal_alignment_score": scored["constraint_satisfaction"].get("score"),
                  "output_text": output_text, "preserved_step_ids": preserved,
                  "regenerated_step_ids": regenerated, "revision_fallback": fallback_flag,
                  "actual_strategy": actual,
                  "degenerate_selective": bool(mapping["degenerate_selective"] and not fallback_used),
                  "mapping_fallback_reason": mapping["fallback_reason"] if fallback_used else None,
                  "preservation_ratio": preservation_ratio([step.id for step in initial.steps], preserved),
                  "elapsed_metric_source": "local_system_processing; not participant time",
                  "condition_order_seed": condition_order_seed, "participants": 0}
        outputs[condition] = record
        store.save_trial(run_id, trial_ids[condition], sid, "H3", condition, "completed", record)
    for call in calls:
        if call.get("call_id"):
            store.save_provider_call(call)
    store.save_run(run_id, {"provider": provider.name, "model": provider.model,
                            "status": "completed", "participants": 0, "hypothesis": "H3", "scenario_id": sid})
    return [outputs["FULL_REGENERATION"], outputs["SELECTIVE_CONTINUATION"]]


def _analyze_scores(run_id: str, score_path: Path, output_dir: Path, store: Store) -> Path:
    score_rows = list(csv.DictReader(Path(score_path).open(encoding="utf-8-sig", newline="")))
    by_output: dict[str, list[dict]] = defaultdict(list)
    for row in score_rows:
        by_output[row["output_id"]].append(row)
    jsonl_path = Path(output_dir) / f"{run_id}.jsonl"
    records = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    record_map = {r.get("output_id"): r for r in records if r.get("output_id")}
    output_lines = [f"# Blinded review analysis — {run_id}", ""]
    for output_id, rows in by_output.items():
        record = record_map.get(output_id)
        if not record:
            continue
        answers: dict[str, bool | None] = {}
        criteria = []
        for row in rows:
            score = (row.get("score") or "").strip().upper()
            answers[row["criterion_id"]] = True if score == "SATISFIED" else False if score == "NOT_SATISFIED" else None
            criteria.append({"criterion_id": row["criterion_id"], "criterion_text": row["criterion_text"],
                             "score": score or "UNSCORED", "reviewer_notes": row.get("reviewer_notes", "")})
        record["task_completion"] = {"status": "reviewed", "criteria": criteria,
                                      "constraint_satisfaction": {**constraint_satisfaction(answers),
                                          "metric_source": "independent_blinded_review"}}
        store.save_evaluation_record(record)
        output_lines.append(f"## Output {output_id}")
        output_lines.append(f"Scored criteria: {len(rows)}")
        output_lines.append("")
    analysis_path = Path(output_dir) / f"{run_id}_analysis.md"
    analysis_path.write_text("\n".join(output_lines), encoding="utf-8")
    return analysis_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Adaptive-HCI scenario evaluation.")
    parser.add_argument("--mock", action="store_true", help="Run deterministic fixture evaluation (default).")
    parser.add_argument("--hypothesis", choices=["ALL", "H1", "H2", "H3"], default="ALL")
    parser.add_argument("--scenario", action="append", dest="scenarios")
    args = parser.parse_args()
    suite = load_suite()
    hypotheses = {"H1", "H2", "H3"} if args.hypothesis == "ALL" else {args.hypothesis}
    run_id = f"mock-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{__import__('uuid').uuid4().hex[:8]}"
    rows: list[dict] = []
    simulate_mock(suite, rows, run_id, hypotheses, set(args.scenarios) if args.scenarios else None)
    jsonl, summary, review, key = write_outputs(suite, rows, run_id, "mock", store=Store(get_settings().database_path))
    print(json.dumps({"run_id": run_id, "records": len(rows), "jsonl": str(jsonl),
                      "summary": str(summary), "review_packet": str(review),
                      "condition_key": str(key)}, indent=2))


if __name__ == "__main__":
    main()