"""Typed task, plan, and revision models used by the prototype."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Ambiguity(StrEnum):
    CLEAR = "clear"
    AMBIGUOUS = "ambiguous"


class Complexity(StrEnum):
    SIMPLE = "simple"
    COMPLEX = "complex"


class StepStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"


class RevisionStrategy(StrEnum):
    SELECTIVE_CONTINUATION = "SELECTIVE_CONTINUATION"
    FULL_REGENERATION = "FULL_REGENERATION"


class Criterion(BaseModel):
    met: bool
    evidence: str


class ComplexityAssessment(BaseModel):
    multiple_interacting_constraints: Criterion
    multiple_distinct_subgoals: Criterion
    dependency_structure: Criterion
    score: int = Field(ge=0, le=3)
    label: Complexity

    @model_validator(mode="after")
    def score_matches_criteria(self):
        expected = sum((self.multiple_interacting_constraints.met,
                        self.multiple_distinct_subgoals.met,
                        self.dependency_structure.met))
        if self.score != expected:
            raise ValueError("Complexity score must equal the number of met criteria")
        if self.label != (Complexity.COMPLEX if expected >= 2 else Complexity.SIMPLE):
            raise ValueError("Complexity label does not match the rubric threshold")
        return self


class TaskStep(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    id: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=1000)
    constraint_tags: list[str] = Field(default_factory=list, max_length=40)
    depends_on: list[str] = Field(default_factory=list, max_length=40)
    status: StepStatus = StepStatus.PENDING
    output_summary: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def dependency_values_are_unique(self):
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("A step cannot repeat a dependency")
        if self.id in self.depends_on:
            raise ValueError("A step cannot depend on itself")
        return self


class TaskPlan(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    steps: list[TaskStep] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def validate_and_order_dependencies(self):
        by_id = {step.id: step for step in self.steps}
        if len(by_id) != len(self.steps):
            raise ValueError("Task step IDs must be unique")
        for step in self.steps:
            missing = set(step.depends_on) - set(by_id)
            if missing:
                raise ValueError(f"Unknown dependency in {step.id}: {sorted(missing)}")

        # Stable topological ordering: independent steps retain their authored order.
        original = {step.id: index for index, step in enumerate(self.steps)}
        remaining = set(by_id)
        ordered: list[TaskStep] = []
        completed: set[str] = set()
        while remaining:
            ready = [step_id for step_id in remaining if set(by_id[step_id].depends_on) <= completed]
            if not ready:
                raise ValueError("Task plan dependencies contain a cycle")
            ready.sort(key=original.__getitem__)
            for step_id in ready:
                ordered.append(by_id[step_id])
                completed.add(step_id)
                remaining.remove(step_id)
        object.__setattr__(self, "steps", ordered)
        return self


class TaskSpec(BaseModel):
    user_prompt: str = Field(min_length=1, max_length=4000)
    goals: list[str] = Field(default_factory=list, max_length=8)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    distinct_subgoals: list[str] = Field(default_factory=list, max_length=12)
    proposed_steps: list[TaskStep] = Field(default_factory=list, max_length=30)
    critical_missing_fields: list[str] = Field(default_factory=list, max_length=30)
    optional_missing_fields: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    material_interpretations: list[str] = Field(default_factory=list, max_length=30)
    constraint_interactions: list[list[str]] = Field(default_factory=list, max_length=40)
    complexity: ComplexityAssessment
    ambiguity: Ambiguity

    @model_validator(mode="after")
    def validate_analysis_evidence(self):
        available = set(self.constraints)
        for pair in self.constraint_interactions:
            if len(pair) != 2 or pair[0] == pair[1]:
                raise ValueError("Each constraint interaction must contain two distinct constraints")
            if not set(pair) <= available:
                raise ValueError("Constraint interaction entries must match declared constraints")
        if len(self.material_interpretations) >= 2 and not self.critical_missing_fields:
            raise ValueError("Materially different interpretations require critical fields to clarify")
        expected = (
            Ambiguity.AMBIGUOUS
            if len(self.material_interpretations) >= 2
            else Ambiguity.CLEAR
        )
        if self.ambiguity != expected:
            raise ValueError("Ambiguity must follow at least two materially different interpretations")
        return self


class RevisionRequest(BaseModel):
    change_request: str = Field(min_length=1, max_length=1500)
    changed_constraint_tags: list[str] = Field(default_factory=list, max_length=40)
    directly_affected_step_ids: list[str] = Field(default_factory=list, max_length=30)
    updated_constraints: dict[str, str] = Field(default_factory=dict, max_length=40)
    strategy: RevisionStrategy = RevisionStrategy.SELECTIVE_CONTINUATION

    @model_validator(mode="after")
    def unique_mapping_fields(self):
        if len(set(self.changed_constraint_tags)) != len(self.changed_constraint_tags):
            raise ValueError("Changed constraint tags must be unique")
        if len(set(self.directly_affected_step_ids)) != len(self.directly_affected_step_ids):
            raise ValueError("Directly affected step IDs must be unique")
        return self