"""Deterministic fixtures for offline prototype use."""

from typing import Any

from app.services.llm.base import Usage


class MockProvider:
    name = "mock"
    model = "deterministic-fixtures-v1"

    def generate(self, operation: str, payload: dict[str, Any]) -> tuple[dict[str, Any], Usage]:
        """Return stable, clearly simulated data for supported operations."""
        if operation == "analyze":
            return payload["analysis"], Usage(self.name, self.model, simulated=True)
        if operation == "plan":
            return payload["plan"], Usage(self.name, self.model, simulated=True)
        if operation == "execute_step":
            return {"summary": f"SIMULATED DEMO RESPONSE — example action: {payload['description']}"}, Usage(self.name, self.model, simulated=True)
        if operation == "revise":
            return payload["revision"], Usage(self.name, self.model, simulated=True)
        raise ValueError(f"Unsupported mock operation: {operation}")