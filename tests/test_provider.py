import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.services.llm.gemini import CallBudget, GeminiProvider, ProviderError, _retry_after_seconds


class FakeTypes:
    class GenerateContentConfig:
        def __init__(self, **kwargs):
            self.values = kwargs


class FakeModels:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


def fake_provider(responses):
    provider = object.__new__(GeminiProvider)
    provider.name = "gemini"
    provider.model = "gemini-test-model"
    provider.temperature = 0.1
    provider._types = FakeTypes
    provider._client = SimpleNamespace(models=FakeModels(responses))
    provider.call_history = []
    provider.call_budget = None
    return provider


def response(parsed, prompt_tokens=None, output_tokens=None, total_tokens=None):
    usage = SimpleNamespace(prompt_token_count=prompt_tokens, candidates_token_count=output_tokens, total_token_count=total_tokens)
    return SimpleNamespace(parsed=parsed, text=json.dumps(parsed), usage_metadata=usage, response_id="response-id")


def test_mock_provider_does_not_need_a_gemini_key():
    from app.services.llm.mock import MockProvider
    output, usage = MockProvider().generate("execute_step", {"description":"a step"})
    assert output["summary"].startswith("SIMULATED DEMO RESPONSE")
    assert usage.simulated is True


def test_gemini_structured_output_is_validated_and_repair_usage_is_kept():
    provider = fake_provider([response({"wrong": "shape"}, 10, 2, 12), response({"summary":"Done"}, 8, 3, 11)])
    output, usage = provider.generate("execute_step", {"description":"A step"})
    assert output == {"summary":"Done"}
    assert len(provider._client.models.calls) == 2
    assert len(usage.call_records) == 2
    assert usage.input_tokens == 18
    assert usage.output_tokens == 5
    assert all(call["config"].values["response_mime_type"] == "application/json" for call in provider._client.models.calls)


def test_automated_evaluator_response_is_schema_validated_and_raw_text_retained():
    result = {"criteria":[{"criterion_id":"constraint_01","score":"SATISFIED","evidence":"The output quote."}],"summary":"Criterion is explicitly present."}
    provider = fake_provider([response(result, 25, 12, 37)])
    parsed, usage = provider.generate("evaluate", {"criteria":[{"criterion_id":"constraint_01","criterion_text":"Include the output quote."}],"final_output":"The output quote."})
    assert parsed == result
    assert usage.call_records[0]["response_text"] == json.dumps(result)
    assert usage.input_tokens == 25


def test_revision_wire_schema_normalizes_constraint_pairs_to_existing_dict_schema():
    from app.services.llm.gemini import RevisionInterpretation, api_response_schema
    schema = api_response_schema(RevisionInterpretation)
    assert schema["properties"]["updated_constraints"]["type"] == "array"
    assert "additionalProperties" not in schema["properties"]["updated_constraints"]
    result = {"changed_constraint_tags":["session_duration"],"updated_constraints":[{"tag":"session_duration","value":"30 minutes"}],"explanation":"Mapped to the requested duration."}
    provider = fake_provider([response(result, 12, 8, 20)])
    parsed, _usage = provider.generate("revise", {"change_request":"Shorten the session."})
    assert parsed["updated_constraints"] == {"session_duration":"30 minutes"}


def test_unreported_usage_is_null_and_provider_errors_never_turn_into_mock_success():
    provider = fake_provider([response({"summary":"Done"})])
    _, usage = provider.generate("execute_step", {"description":"A step"})
    assert usage.input_tokens is None
    assert usage.output_tokens is None
    assert usage.total_tokens is None
    failed = fake_provider([RuntimeError("quota exceeded")])
    with pytest.raises(ProviderError) as error:
        failed.generate("execute_step", {"description":"A step"})
    assert error.value.category == "rate_limit_or_quota"
    assert "quota" in error.value.public_message.lower()
    assert len(failed._client.models.calls) == 1


def test_shared_call_budget_blocks_before_extra_request():
    provider = fake_provider([response({"summary":"first"}), response({"summary":"second"})])
    provider.call_budget = CallBudget(1)
    provider.generate("execute_step", {"description":"First"})
    with pytest.raises(ProviderError) as error:
        provider.generate("execute_step", {"description":"Second"})
    assert error.value.category == "call_limit"
    assert len(provider._client.models.calls) == 1
    assert provider.call_budget.used == 1
    assert len(provider.call_history) == 1


def test_call_context_is_kept_in_authoritative_provider_ledger():
    provider = fake_provider([response({"summary":"Done"}, 4, 2, 6)])
    provider.set_call_context(run_id="run-1", trial_id="H1:S2-01:WITH_CLARIFICATION", scenario_id="S2-01", condition="WITH_CLARIFICATION", operation_type="initial_analysis", parent_operation="analyze")
    _, usage = provider.generate("execute_step", {"description":"A step"})
    call = usage.call_records[0]
    assert call["run_id"] == "run-1"
    assert call["trial_id"] == "H1:S2-01:WITH_CLARIFICATION"
    assert call["scenario_id"] == "S2-01"
    assert call["condition"] == "WITH_CLARIFICATION"
    assert call["operation_type"] == "initial_analysis"
    assert call["parent_operation"] == "analyze"
    assert call["input_tokens"] == 4
    assert call["simulated"] is False


def test_gemini_error_diagnostics_redact_secrets():
    from app.services.llm.gemini import _error_details
    error = RuntimeError("request failed")
    fake_key = "AIza" + "123456789012345678901234567890"
    error.details = {"message":f"bad key {fake_key}", "nested":["Authorization: Bearer secret-value"]}
    details = _error_details(error)
    assert "AIza" not in str(details)
    assert "secret-value" not in str(details)


def test_gemini_retry_delay_is_extracted_from_google_quota_error_text():
    error = RuntimeError("Quota exceeded. Please retry in 49.039570065s.")
    assert _retry_after_seconds(error) == pytest.approx(49.039570065)


def test_api_schema_omits_known_incompatible_array_keyword_but_local_schema_keeps_bounds():
    from app.services.llm.gemini import AnalysisFacts, api_response_schema
    def walk(value):
        if isinstance(value, dict):
            assert "maxItems" not in value
            for nested in value.values(): walk(nested)
        elif isinstance(value, list):
            for nested in value: walk(nested)
    walk(api_response_schema(AnalysisFacts))
    with pytest.raises(ValidationError):
        AnalysisFacts.model_validate({"goals":[str(value) for value in range(9)],"proposed_steps":[{"id":"step_1","description":"Do the task"}]})

def test_separate_judge_provider_uses_a_different_model_at_zero_temperature(monkeypatch):
    from app.services.llm import gemini
    from app.services.llm.factory import get_judge_provider

    captured = {}

    class CapturedProvider:
        def __init__(self, api_key, model, **kwargs):
            captured.update(api_key=api_key, model=model, **kwargs)

    monkeypatch.setattr(gemini, "GeminiProvider", CapturedProvider)
    settings = SimpleNamespace(
        provider="gemini",
        gemini_api_key="test-key",
        gemini_model="task-model",
        gemini_judge_model="independent-judge-model",
    )
    get_judge_provider(settings)
    assert captured["model"] == "independent-judge-model"
    assert captured["temperature"] == 0.0

    settings.gemini_judge_model = "task-model"
    with pytest.raises(ValueError, match="must differ"):
        get_judge_provider(settings)


def test_analysis_facts_reject_interaction_pairs_not_matching_declared_constraints():
    from app.services.llm.gemini import AnalysisFacts

    with pytest.raises(ValidationError, match="declared constraints"):
        AnalysisFacts.model_validate({
            "goals": ["Plan a workshop"],
            "constraints": ["duration", "audience"],
            "constraint_interactions": [["duration", "unknown"]],
            "proposed_steps": [{"id": "step_1", "description": "Prepare the agenda"}],
        })
