"""Small provider interface and usage record."""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class Usage:
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    simulated: bool = False
    call_records: list[dict[str, Any]] = field(default_factory=list)


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(self, operation: str, payload: dict[str, Any]) -> tuple[dict[str, Any], Usage]: ...