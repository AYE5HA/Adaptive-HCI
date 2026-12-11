"""Dependency-aware selective continuation with a single conservative fallback rule."""

from copy import deepcopy

from app.models.domain import RevisionRequest, StepStatus, TaskPlan


def downstream_closure(plan: TaskPlan, directly_affected: set[str]) -> set[str]:
    """Return directly changed steps and every transitive dependant."""
    affected = set(directly_affected)
    changed = True
    while changed:
        changed = False
        for step in plan.steps:
            if step.id not in affected and set(step.depends_on) & affected:
                affected.add(step.id)
                changed = True
    return affected


def plan_revision(plan: TaskPlan, request: RevisionRequest, *, force_full: bool = False) -> dict:
    """Resolve valid mappings; ignore unknown identifiers and fall back only if none remain."""
    known_ids = {step.id for step in plan.steps}
    directly_affected = {
        step.id for step in plan.steps
        if set(step.constraint_tags) & set(request.changed_constraint_tags)
    }
    directly_affected.update(set(request.directly_affected_step_ids) & known_ids)

    fallback = not force_full and not directly_affected
    if force_full or fallback:
        affected = set(known_ids)
    else:
        affected = downstream_closure(plan, directly_affected)

    degenerate = (
        not force_full
        and not fallback
        and bool(known_ids)
        and affected == known_ids
    )
    return {
        "directly_affected": sorted(directly_affected),
        "affected": sorted(affected),
        "fallback": fallback,
        "fallback_reason": "no_valid_mapping" if fallback else None,
        "degenerate_selective": degenerate,
    }


def apply_revision(
    plan: TaskPlan,
    request: RevisionRequest,
    *,
    regenerated_outputs: dict[str, str] | None = None,
    force_full: bool = False,
) -> dict:
    """Apply a planned mapping while preserving unaffected step values exactly."""
    mapping = plan_revision(plan, request, force_full=force_full)
    affected = set(mapping["affected"])
    original = plan.model_dump()
    revised = deepcopy(plan)
    outputs = regenerated_outputs or {}

    for step in revised.steps:
        if step.id in affected:
            step.status = StepStatus.COMPLETED
            step.output_summary = outputs.get(step.id, f"Revised: {step.description}")

    preserved = [step.id for step in plan.steps if step.id not in affected]
    regenerated = [step.id for step in plan.steps if step.id in affected]
    after = revised.model_dump()
    for step_id in preserved:
        before_step = next(s for s in original["steps"] if s["id"] == step_id)
        after_step = next(s for s in after["steps"] if s["id"] == step_id)
        if before_step != after_step:
            raise RuntimeError(f"Revision invariant failed: preserved step {step_id!r} changed")

    return {
        "plan": revised,
        **mapping,
        "preserved": preserved,
        "regenerated": regenerated,
        "preservation_ratio": len(preserved) / len(plan.steps),
    }
