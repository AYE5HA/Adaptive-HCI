"""Transparent ambiguity and complexity rubric."""

from app.models.domain import Ambiguity, Complexity, ComplexityAssessment, Criterion, TaskSpec


def assess_complexity(*, interacting_constraints: list[str], distinct_subgoals: list[str], dependency_depth: int, dependent_branches: int = 0) -> ComplexityAssessment:
    """Score the three independent binary criteria from explicit task evidence."""
    criteria = {
        "multiple_interacting_constraints": Criterion(met=len(set(interacting_constraints)) >= 3, evidence="At least three independently testable constraints" if len(set(interacting_constraints)) >= 3 else f"{len(set(interacting_constraints))} independently testable constraints"),
        "multiple_distinct_subgoals": Criterion(met=len(set(distinct_subgoals)) >= 3, evidence="At least three separately assessable subgoals" if len(set(distinct_subgoals)) >= 3 else f"{len(set(distinct_subgoals))} separately assessable subgoals"),
        "dependency_structure": Criterion(met=dependency_depth >= 3 or dependent_branches >= 2, evidence=f"Dependency depth {dependency_depth}; dependent branches {dependent_branches}"),
    }
    score = sum(c.met for c in criteria.values())
    return ComplexityAssessment(**criteria, score=score, label=Complexity.COMPLEX if score >= 2 else Complexity.SIMPLE)


def make_task_spec(user_prompt: str, *, goals: list[str] | None = None, constraints: list[str] | None = None, distinct_subgoals: list[str] | None = None, proposed_steps: list | None = None, critical_missing_fields: list[str] | None = None, optional_missing_fields: list[str] | None = None, assumptions: list[str] | None = None, material_interpretations: list[str] | None = None, complexity: ComplexityAssessment) -> TaskSpec:
    """Build a validated TaskSpec; optional omissions never trigger a clarification."""
    critical = critical_missing_fields or []
    return TaskSpec(user_prompt=user_prompt, goals=goals or [], constraints=constraints or [], distinct_subgoals=distinct_subgoals or [], proposed_steps=proposed_steps or [], critical_missing_fields=critical, optional_missing_fields=optional_missing_fields or [], assumptions=assumptions or [], material_interpretations=material_interpretations or [], complexity=complexity, ambiguity=Ambiguity.AMBIGUOUS if critical else Ambiguity.CLEAR)