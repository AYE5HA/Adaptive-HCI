"""Dependency-aware selective continuation with a conservative fallback."""

from copy import deepcopy

from app.models.domain import RevisionRequest, StepStatus, TaskPlan


def downstream_closure(plan: TaskPlan, directly_affected: set[str]) -> set[str]:
    """Return changed-tag matches and every transitive dependent step."""
    affected = set(directly_affected)
    changed = True
    while changed:
        changed = False
        for step in plan.steps:
            if step.id not in affected and set(step.depends_on) & affected:
                affected.add(step.id)
                changed = True
    return affected


def apply_revision(plan: TaskPlan, request: RevisionRequest, *, regenerated_outputs: dict[str, str] | None = None, force_full: bool = False) -> dict:
    """Regenerate affected steps; preserve untouched step objects and outputs exactly."""
    known_tags = {tag for step in plan.steps for tag in step.constraint_tags}
    known_ids = {step.id for step in plan.steps}
    unknown = set(request.changed_constraint_tags) - known_tags
    requested_ids = set(request.directly_affected_step_ids)
    unknown_ids = requested_ids - known_ids
    fallback = not force_full and (not request.mapping_confident or not (request.changed_constraint_tags or requested_ids) or bool(unknown) or bool(unknown_ids))
    direct = ({step.id for step in plan.steps if set(step.constraint_tags) & set(request.changed_constraint_tags)} | (requested_ids & known_ids))
    if not direct and not force_full:
        fallback = True
    affected = {step.id for step in plan.steps} if fallback or force_full else downstream_closure(plan, direct)
    original = plan.model_dump()
    revised = deepcopy(plan)
    outputs = regenerated_outputs or {}
    for step in revised.steps:
        if step.id in affected:
            step.status = StepStatus.COMPLETED
            step.output_summary = outputs.get(step.id, f"Revised: {step.description}")
    preserved = [step.id for step in plan.steps if step.id not in affected]
    regenerated = [step.id for step in plan.steps if step.id in affected]
    # Guard the core invariant, even if later edits modify this algorithm.
    after = revised.model_dump()
    for step_id in preserved:
        before_step = next(s for s in original["steps"] if s["id"] == step_id)
        after_step = next(s for s in after["steps"] if s["id"] == step_id)
        assert before_step == after_step
    return {"plan": revised, "directly_affected": sorted(direct), "affected": sorted(affected), "preserved": preserved, "regenerated": regenerated, "fallback": fallback, "preservation_ratio": len(preserved) / len(plan.steps)}