"""Interaction-condition and S1–S4 routing rules."""

from enum import StrEnum

from app.models.domain import Ambiguity, Complexity, TaskSpec


class InterfaceCondition(StrEnum):
    ADAPTIVE = "ADAPTIVE"
    STATIC_COMPACT = "STATIC_COMPACT"
    STATIC_STRUCTURED = "STATIC_STRUCTURED"


class ClarificationCondition(StrEnum):
    WITH_CLARIFICATION = "WITH_CLARIFICATION"
    WITHOUT_CLARIFICATION = "WITHOUT_CLARIFICATION"


def initial_view(task: TaskSpec, condition: InterfaceCondition = InterfaceCondition.ADAPTIVE) -> str:
    if condition == InterfaceCondition.STATIC_COMPACT:
        return "compact"
    if condition == InterfaceCondition.STATIC_STRUCTURED:
        return "structured"
    return "structured" if task.complexity.label == Complexity.COMPLEX else "compact"


def matrix_cell(task: TaskSpec) -> str:
    if task.complexity.label == Complexity.COMPLEX:
        return "S3" if task.ambiguity == Ambiguity.CLEAR else "S4"
    return "S1" if task.ambiguity == Ambiguity.CLEAR else "S2"