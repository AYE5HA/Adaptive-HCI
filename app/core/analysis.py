"""Transparent ambiguity and complexity rubric."""

from app.models.domain import Ambiguity, Complexity, ComplexityAssessment, Criterion, TaskSpec


def assess_complexity(
    *,
    constraint_interactions: list[list[str]],
    distinct_subgoals: list[str],
    dependency_branch_points: int,
) -> ComplexityAssessment:
    """Score task structure from explicit relationships, not plan length or list size."""
    valid_interactions = [
        pair for pair in constraint_interactions
        if len(pair) == 2 and pair[0] != pair[1]
    ]
    has_interacting_constraints = bool(valid_interactions)
    distinct = len(set(distinct_subgoals))
    criteria = {
        "multiple_interacting_constraints": Criterion(
            met=has_interacting_constraints,
            evidence=(
                "At least one explicit pair of mutually interacting constraints"
                if has_interacting_constraints
                else "No explicit interacting-constraint pair was identified"
            ),
        ),
        "multiple_distinct_subgoals": Criterion(
            met=distinct >= 3,
            evidence=f"{distinct} separately assessable subgoals",
        ),
        "dependency_structure": Criterion(
            met=dependency_branch_points >= 1,
            evidence=f"{dependency_branch_points} dependency branch point(s)",
        ),
    }
    score = sum(item.met for item in criteria.values())
    return ComplexityAssessment(
        **criteria,
        score=score,
        label=Complexity.COMPLEX if score >= 2 else Complexity.SIMPLE,
    )


def make_task_spec(
    user_prompt: str,
    *,
    goals: list[str] | None = None,
    constraints: list[str] | None = None,
    constraint_interactions: list[list[str]] | None = None,
    distinct_subgoals: list[str] | None = None,
    proposed_steps: list | None = None,
    critical_missing_fields: list[str] | None = None,
    optional_missing_fields: list[str] | None = None,
    assumptions: list[str] | None = None,
    material_interpretations: list[str] | None = None,
    complexity: ComplexityAssessment,
) -> TaskSpec:
    """Build a validated TaskSpec; ambiguity includes distinct plausible task interpretations."""
    critical = critical_missing_fields or []
    interpretations = material_interpretations or []
    ambiguity = Ambiguity.AMBIGUOUS if len(interpretations) >= 2 else Ambiguity.CLEAR
    return TaskSpec(
        user_prompt=user_prompt,
        goals=goals or [],
        constraints=constraints or [],
        constraint_interactions=constraint_interactions or [],
        distinct_subgoals=distinct_subgoals or [],
        proposed_steps=proposed_steps or [],
        critical_missing_fields=critical,
        optional_missing_fields=optional_missing_fields or [],
        assumptions=assumptions or [],
        material_interpretations=interpretations,
        complexity=complexity,
        ambiguity=ambiguity,
    )
