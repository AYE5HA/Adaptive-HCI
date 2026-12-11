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

def cohen_kappa(rater_a: list[str | None], rater_b: list[str | None]) -> dict:
    """Compute Cohen's kappa over rows scored by both raters."""
    if len(rater_a) != len(rater_b):
        raise ValueError("Rater score arrays must have equal length")
    paired = [(a, b) for a, b in zip(rater_a, rater_b)
              if a not in (None, "") and b not in (None, "")]
    n = len(paired)
    if not n:
        return {"n": 0, "observed_agreement": None, "expected_agreement": None, "kappa": None}
    categories = sorted({score for pair in paired for score in pair})
    observed = sum(a == b for a, b in paired) / n
    pa = {category: sum(a == category for a, _ in paired) / n for category in categories}
    pb = {category: sum(b == category for _, b in paired) / n for category in categories}
    expected = sum(pa[category] * pb[category] for category in categories)
    kappa = (observed - expected) / (1 - expected) if expected < 1 else None
    return {"n": n, "observed_agreement": observed, "expected_agreement": expected, "kappa": kappa}


def paired_bootstrap_ci(
    baseline: list[float],
    treatment: list[float],
    *,
    repetitions: int = 5000,
    confidence: float = 0.95,
    seed: int = 20261211,
) -> dict:
    """Bootstrap paired mean differences (treatment minus baseline)."""
    import random

    if len(baseline) != len(treatment):
        raise ValueError("Paired samples must have equal lengths")
    if not baseline:
        return {"n": 0, "mean_difference": None, "lower": None, "upper": None}
    if repetitions < 100:
        raise ValueError("Use at least 100 bootstrap repetitions")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    differences = [float(t) - float(b) for b, t in zip(baseline, treatment)]
    rng = random.Random(seed)
    n = len(differences)
    means = sorted(
        sum(rng.choice(differences) for _ in range(n)) / n
        for _ in range(repetitions)
    )
    alpha = (1.0 - confidence) / 2.0
    lo = max(0, min(repetitions - 1, int(alpha * repetitions)))
    hi = max(0, min(repetitions - 1, int((1.0 - alpha) * repetitions) - 1))
    return {
        "n": n, "mean_difference": sum(differences) / n,
        "lower": means[lo], "upper": means[hi],
        "confidence": confidence, "repetitions": repetitions,
        "metric_source": "paired_bootstrap_descriptive_interval",
    }


def view_selection_accuracy(gold_complexity: list[str], selected_views: list[str]) -> dict:
    """Compare compact/structured selection with authored simple/complex references."""
    if len(gold_complexity) != len(selected_views):
        raise ValueError("Gold labels and selected views must have equal lengths")
    expected = ["structured" if label == "complex" else "compact" for label in gold_complexity]
    correct = sum(actual == target for actual, target in zip(selected_views, expected))
    total = len(expected)
    return {
        "correct": correct,
        "total": total,
        "accuracy": correct / total if total else None,
        "metric_source": "policy_view_selection_against_authored_reference",
    }


def classification_confusion_matrix(
    reference: list[str], predicted: list[str], *, labels: list[str] | None = None
) -> dict:
    """Return a labelled count matrix and accuracy for a single-label classifier."""
    if len(reference) != len(predicted):
        raise ValueError("Reference and prediction arrays must have equal lengths")
    classes = labels or sorted(set(reference) | set(predicted))
    matrix = {actual: {guess: 0 for guess in classes} for actual in classes}
    for actual, guess in zip(reference, predicted):
        if actual not in matrix or guess not in matrix:
            raise ValueError("Observed labels must be included in labels")
        matrix[actual][guess] += 1
    total = len(reference)
    correct = sum(matrix[label][label] for label in classes)
    return {
        "labels": classes,
        "matrix": matrix,
        "correct": correct,
        "total": total,
        "accuracy": correct / total if total else None,
    }
