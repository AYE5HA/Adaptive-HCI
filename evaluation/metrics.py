"""Small, explicit metrics with provenance kept separate from values."""
from __future__ import annotations


def constraint_satisfaction(values: dict[str, bool | None]) -> dict:
    total = len(values)
    satisfied = sum(value is True for value in values.values())
    unknown = sum(value is None for value in values.values())
    score = (satisfied / total) if total and unknown < total else None
    return {
        "satisfied": satisfied,
        "total": total,
        "unknown": unknown,
        "score": score,
        "metric_source": "manual_review_required" if unknown else "deterministic_check",
    }


def information_quantity(text: str, visible_steps: int, visible_controls: int) -> dict:
    words = len(text.split())
    return {
        "words": words,
        "characters": len(text),
        "visible_steps": int(visible_steps),
        "visible_controls": int(visible_controls),
        "metric_source": "objective_proxy",
    }


def preservation_ratio(original_step_ids: list[str], preserved_step_ids: list[str]) -> dict:
    original = set(original_step_ids)
    preserved = set(preserved_step_ids) & original
    ratio = len(preserved) / len(original) if original else None
    return {"preserved": len(preserved), "eligible_preexisting": len(original), "ratio": ratio, "metric_source": "measured"}


def provider_usage(records: list[dict]) -> dict:
    providers = {record.get("provider") for record in records if record.get("provider")}
    if len(providers) > 1:
        raise ValueError("A usage summary cannot mix mock and live provider records")
    provider = next(iter(providers), None)
    simulated = provider == "mock" or any(record.get("simulated") is True for record in records)

    def sum_known(name: str):
        vals = [r.get(name) for r in records if isinstance(r.get(name), (int, float))]
        return sum(vals) if vals else None

    return {
        "provider": provider,
        "call_count": len(records),
        "input_tokens": sum_known("input_tokens"),
        "output_tokens": sum_known("output_tokens"),
        "provider_reported_total_tokens": sum_known("total_tokens"),
        "metric_source": "simulated" if simulated else "provider_reported",
    }