"""Application service for interpreting and applying task revisions."""

from app.core.revision import apply_revision, plan_revision
from app.core.workflow import make_plan
from app.models.domain import RevisionRequest, StepStatus, TaskPlan


def _usage_records(usage) -> list[dict]:
    if usage.call_records:
        return usage.call_records
    return [{
        "provider": usage.provider,
        "model": usage.model,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "total_tokens": usage.total_tokens,
        "simulated": usage.simulated,
    }]


def _set_context(provider, session: dict, operation_type: str, parent_operation: str) -> None:
    setter = getattr(provider, "set_call_context", None)
    if setter:
        setter(
            run_id=f"session:{session['id']}",
            trial_id=session["id"],
            session_id=session["id"],
            scenario_id=session.get("scenario_id"),
            condition=session["interface_condition"],
            operation_type=operation_type,
            parent_operation=parent_operation,
        )


def execute_revision(session: dict, plan: TaskPlan, request: RevisionRequest, provider) -> tuple[dict, RevisionRequest, list[dict]]:
    """Run one revision path; fallback and explicit full regeneration share the same implementation."""
    usage_records: list[dict] = []
    if provider.name == "gemini":
        _set_context(provider, session, "revision_interpretation", "revise")
        interpretation, usage = provider.generate(
            "revise",
            {
                "change_request": request.change_request,
                "known_constraint_tags": sorted({
                    tag for step in plan.steps for tag in step.constraint_tags
                }),
                "known_steps": [
                    {
                        "step_id": step.id,
                        "description": step.description,
                        "constraint_tags": step.constraint_tags,
                        "depends_on": step.depends_on,
                    }
                    for step in plan.steps
                ],
            },
        )
        request = RevisionRequest(
            change_request=request.change_request,
            changed_constraint_tags=interpretation.get("changed_constraint_tags", []),
            directly_affected_step_ids=interpretation.get("directly_affected_step_ids", []),
            updated_constraints=interpretation.get("updated_constraints", {}),
            strategy=request.strategy,
        )
        usage_records.extend(_usage_records(usage))

    force_full = request.strategy.value == "FULL_REGENERATION"
    mapping = plan_revision(plan, request, force_full=force_full)
    revised_prompt = f"{session['prompt']}\n\nRequested revision: {request.change_request}"

    # Both an explicit full-regeneration request and an unmappable selective
    # request use this same branch and therefore the same baseline procedure.
    if force_full or mapping["fallback"]:
        plan_payload = {
            "user_prompt": revised_prompt,
            "clarification_answers": request.updated_constraints,
            "complexity": session["analysis"]["complexity"]["label"],
            "revision_request": request.change_request,
            "initial_plan_snapshot": plan.model_dump(mode="json"),
            "instruction": (
                "Regenerate the full plan from the original task and apply the requested "
                "changes. Do not preserve prior step outputs."
            ),
        }
        _set_context(provider, session, "full_regeneration", "plan")
        if provider.name == "gemini":
            regenerated_data, usage = provider.generate("plan", plan_payload)
        else:
            deterministic_plan = make_plan(
                session["prompt"],
                session["analysis"]["complexity"]["label"] == "complex",
                revision_tags=request.changed_constraint_tags,
            )
            regenerated_data, usage = provider.generate(
                "plan",
                {**plan_payload, "plan": deterministic_plan.model_dump(mode="json")},
            )
        usage_records.extend(_usage_records(usage))
        revised_plan = TaskPlan.model_validate(regenerated_data)

        for step in revised_plan.steps:
            _set_context(provider, session, "full_regeneration", "execute_step")
            output, usage = provider.generate(
                "execute_step",
                {
                    "description": step.description,
                    "task_prompt": revised_prompt,
                    "change_request": request.change_request,
                    "updated_constraints": request.updated_constraints,
                    "upstream_outputs": {
                        previous.id: previous.output_summary
                        for previous in revised_plan.steps
                        if previous.id in step.depends_on
                    },
                },
            )
            step.status = StepStatus.COMPLETED
            step.output_summary = output["summary"]
            usage_records.extend(_usage_records(usage))

        summary = {
            "plan": revised_plan,
            "directly_affected": mapping["directly_affected"],
            "affected": sorted(step.id for step in plan.steps),
            "preserved": [],
            "regenerated": [step.id for step in revised_plan.steps],
            "fallback": mapping["fallback"],
            "fallback_reason": mapping["fallback_reason"],
            "degenerate_selective": False,
            "actual_strategy": (
                "FULL_REGENERATION_FALLBACK" if mapping["fallback"]
                else "FULL_REGENERATION"
            ),
            "preservation_ratio": 0.0,
        }
        return summary, request, usage_records

    outputs: dict[str, str] = {}
    affected = set(mapping["affected"])
    for step in plan.steps:
        if step.id in affected:
            _set_context(provider, session, "selective_regeneration", "execute_step")
            output, usage = provider.generate(
                "execute_step",
                {
                    "description": step.description,
                    "task_prompt": session["prompt"],
                    "change_request": request.change_request,
                    "updated_constraints": request.updated_constraints,
                    "upstream_outputs": {
                        previous.id: previous.output_summary
                        for previous in plan.steps
                        if previous.id in step.depends_on
                    },
                },
            )
            outputs[step.id] = output["summary"]
            usage_records.extend(_usage_records(usage))

    summary = apply_revision(plan, request, regenerated_outputs=outputs)
    summary["actual_strategy"] = (
        "DEGENERATE_SELECTIVE"
        if summary["degenerate_selective"]
        else "SELECTIVE_CONTINUATION"
    )
    return summary, request, usage_records
