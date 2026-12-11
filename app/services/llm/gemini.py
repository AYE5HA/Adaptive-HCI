"""Backend-only Google Gemini adapter with schema validation and call ledger."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.models.domain import TaskPlan, TaskStep
from app.services.llm.base import Usage

logger = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """Sanitized provider failure with structured diagnostics safe for API output."""

    def __init__(self, category: str, public_message: str, usage_record: dict | None = None, diagnostics: dict | None = None):
        super().__init__(public_message)
        self.category = category
        self.public_message = public_message
        self.usage_record = usage_record
        self.diagnostics = diagnostics or {}


class CallBudget:
    """Hard cap on every outbound call, including retries and schema repair."""

    def __init__(self, limit: int):
        if limit < 1:
            raise ValueError("Call budget must be positive")
        self.limit = limit
        self.used = 0

    def consume(self) -> None:
        if self.used >= self.limit:
            raise ProviderError("call_limit", "The configured Gemini call limit was reached; no additional request was made.", diagnostics={"limit": self.limit, "used": self.used})
        self.used += 1


class AnalysisFacts(BaseModel):
    goals: list[str] = Field(min_length=1, max_length=8)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    distinct_subgoals: list[str] = Field(default_factory=list, max_length=12)
    proposed_steps: list[TaskStep] = Field(min_length=1, max_length=30)
    critical_missing_fields: list[str] = Field(default_factory=list)
    optional_missing_fields: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    material_interpretations: list[str] = Field(default_factory=list)
    constraint_interactions: list[list[str]] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def validate_constraint_interactions(self):
        available = set(self.constraints)
        for pair in self.constraint_interactions:
            if len(pair) != 2 or pair[0] == pair[1] or not set(pair) <= available:
                raise ValueError("Constraint interactions must be pairs of distinct declared constraints")
        return self


class StepOutput(BaseModel):
    summary: str = Field(min_length=1, max_length=1000)


class RevisionInterpretation(BaseModel):
    changed_constraint_tags: list[str] = Field(default_factory=list)
    directly_affected_step_ids: list[str] = Field(default_factory=list)
    updated_constraints: dict[str, str] = Field(default_factory=dict)
    explanation: str = Field(min_length=1, max_length=500)


class CriterionEvaluation(BaseModel):
    criterion_id: str = Field(min_length=1, max_length=80)
    score: Literal["SATISFIED", "PARTIALLY_SATISFIED", "NOT_SATISFIED", "UNSCORABLE"]
    evidence: str = Field(min_length=1, max_length=500)


class AutomatedEvaluation(BaseModel):
    criteria: list[CriterionEvaluation] = Field(min_length=1, max_length=30)
    summary: str = Field(min_length=1, max_length=600)


SCHEMAS: dict[str, type[BaseModel]] = {"analyze": AnalysisFacts, "plan": TaskPlan, "execute_step": StepOutput, "revise": RevisionInterpretation, "evaluate": AutomatedEvaluation}
INSTRUCTIONS = {
    "analyze": "Extract goals, independently testable constraints, explicit constraint_interactions, distinct user-valued subgoals, critical and optional missing information, material_interpretations, safe assumptions, and a concise proposed TaskStep list with genuine dependencies. Each constraint_interactions entry must be a pair of two distinct strings that exactly match entries in constraints; include a pair only when satisfying either constraint changes how the other can be satisfied. Do not infer interactions merely because several constraints are present. Count outcomes the user would recognize as separate deliverables as subgoals; do not count implementation stages or paraphrases. Use depends_on only for genuine prerequisites, not merely because steps can be placed in sequence. Mark outcome-changing missing fields as critical. material_interpretations must list concise, materially different plausible plans for the user's request, not paraphrases or different wordings of one plan. Include at least two interpretations only when the output would materially differ, and identify the critical field or fields that distinguish them. Ambiguity is present only when there are at least two materially different plausible plans. If there are two or more material interpretations, critical_missing_fields must contain the detail(s) that distinguish them so the interface can ask a focused question. Do not infer a complexity or ambiguity label; Python applies the rubric. Do not expose private reasoning.\n\nFew-shot examples:\n- S4-01: 'Plan a community event with a schedule, activities, and a basic materials list.' Critical fields: expected attendee count and event duration. Material interpretations: a small short event for a handful of attendees; a large half-day event for a community group. The schedule and material quantities change materially between these plans.\n- S4-03: 'Create a volunteer orientation plan with preparation, activities, and a follow-up checklist.' Critical fields: volunteer count and available duration. Material interpretations: a short orientation for a small volunteer group; a half-day orientation for a larger group. Group format and activity design change between these plans.\n- S2-01: 'Plan a small get-together for me.' Critical fields: date/time and guest count. Material interpretations: a weekday evening for a few guests; a weekend gathering for a larger group.",
    "plan": "Return a concise valid task plan. Use stable step IDs, constraint tags, only genuine dependencies, and brief user-facing actions. No private reasoning.",
    "execute_step": "Return only a short user-facing action summary/result. Do not provide private chain-of-thought.",
    "revise": "Map the user's change to known constraint tags and directly affected step IDs using the supplied descriptions, tags, and dependencies. Return updated_constraints as an array of objects, each with tag and value strings. Identify only directly affected steps; the application adds downstream dependants. Return empty mappings when there is no defensible match. Do not emit a confidence score or guess a step to avoid an empty mapping.",
    "evaluate": "Evaluate each supplied criterion against only the final output. Return exactly one entry for each criterion_id. Use SATISFIED only when the output explicitly supports the requirement; PARTIALLY_SATISFIED when it addresses but weakens it; NOT_SATISFIED when contradicted or absent; UNSCORABLE only when the output is insufficient to judge. For SATISFIED or PARTIALLY_SATISFIED, evidence must be a short verbatim quote copied from the final output. For NOT_SATISFIED or UNSCORABLE, explain what is missing without inventing evidence. Do not infer anything not present. Do not score the system, interface, hypothesis, or experimental condition.",
}

DEFAULT_GENERATION_CONFIG = {"temperature": 0.1, "top_p": 0.8, "max_output_tokens": 1600, "response_mime_type": "application/json"}
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def api_response_schema(schema_type: type[BaseModel]) -> dict[str, Any]:
    """Return the API-facing schema while retaining strict local Pydantic validation.

    Google has reproduced HTTP 400 responses for `maxItems` in structured
    response schemas on Gemini 3.5 Flash-Lite. We omit that one API keyword;
    the original Pydantic model still enforces every bound after generation.
    """
    schema = schema_type.model_json_schema()

    def remove_api_max_items(node: Any) -> None:
        if isinstance(node, dict):
            node.pop("maxItems", None)
            for value in node.values():
                remove_api_max_items(value)
        elif isinstance(node, list):
            for value in node:
                remove_api_max_items(value)

    remove_api_max_items(schema)
    if schema_type is RevisionInterpretation:
        # Gemini structured outputs do not support dictionary-valued
        # additionalProperties. Use explicit pairs on the wire, then normalize
        # back to the application's existing dictionary schema.
        schema["properties"]["updated_constraints"] = {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"tag": {"type": "string"}, "value": {"type": "string"}},
                "required": ["tag", "value"],
            },
        }
        schema["properties"]["directly_affected_step_ids"] = {"type": "array", "items": {"type": "string"}}
    return schema


def _safe_error_text(value: Any) -> str:
    text = str(value or "")
    text = re.sub(r"(?i)(AIza[0-9A-Za-z_-]{20,})", "[REDACTED]", text)
    text = re.sub(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,\"']+", r"\1[REDACTED]", text)
    text = re.sub(r"(?i)(api[_ -]?key|authorization|x-goog-api-key)(\s*[:=]\s*[\"']?)[^\s,\"']+", r"\1\2[REDACTED]", text)
    return text[:4000]


def _exception_status(exc: Exception) -> int | None:
    value = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _error_details(exc: Exception) -> Any:
    details = getattr(exc, "details", None)
    if details is None:
        return None
    try:
        value = json.loads(json.dumps(details, default=str))
        def redact(item: Any) -> Any:
            if isinstance(item, dict):
                return {key: redact(entry) for key, entry in item.items()}
            if isinstance(item, list):
                return [redact(entry) for entry in item]
            return _safe_error_text(item) if isinstance(item, str) else item
        return redact(value)
    except (TypeError, ValueError):
        return _safe_error_text(details)


def _retry_after_seconds(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or getattr(exc, "headers", None)
    raw = headers.get("Retry-After") if headers and hasattr(headers, "get") else None
    if raw:
        try:
            return min(30.0, max(0.0, float(raw)))
        except ValueError:
            try:
                return min(30.0, max(0.0, (parsedate_to_datetime(raw) - datetime.now(timezone.utc)).total_seconds()))
            except (TypeError, ValueError, OverflowError):
                pass
    retry_info = getattr(exc, "retry_delay", None)
    seconds = getattr(retry_info, "seconds", None)
    nanos = getattr(retry_info, "nanos", 0) or 0
    if seconds is not None:
        return min(30.0, max(0.0, float(seconds) + float(nanos) / 1_000_000_000))
    # google-genai may expose Google's RetryInfo only in the exception text,
    # e.g. "Please retry in 49.039570065s". Respect it instead of retrying
    # after the generic short exponential backoff and compounding a quota hit.
    match = re.search(r"retry\s+in\s+(\d+(?:\.\d+)?)\s*s", str(exc), re.IGNORECASE)
    if match:
        return min(300.0, max(0.0, float(match.group(1))))
    return None


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_ms: int = 30000, call_budget: CallBudget | None = None, max_attempts: int = 3, temperature: float = 0.1):
        if not api_key:
            raise ProviderError("authentication", "Gemini mode requires GEMINI_API_KEY in the server environment.")
        if not model:
            raise ProviderError("configuration", "Gemini mode requires GEMINI_MODEL.")
        from google import genai
        from google.genai import types

        self.model = model
        if not 0.0 <= temperature <= 2.0:
            raise ValueError("temperature must be between 0 and 2")
        self.temperature = temperature
        self._types = types
        # SDK retries are disabled so every actual HTTP attempt is visible and budgeted here.
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)))
        self.call_history: list[dict[str, Any]] = []
        self.call_budget = call_budget
        self.max_attempts = max(1, max_attempts)
        self.call_context: dict[str, Any] = {}
        self.minimum_request_interval_seconds = 0.0
        self._last_request_started = 0.0

    def set_call_context(self, **context: Any) -> None:
        """Set trial/session identifiers attached to subsequent provider calls."""
        allowed = {"run_id", "trial_id", "scenario_id", "condition", "session_id", "operation_type", "parent_operation"}
        self.call_context = {key: value for key, value in context.items() if key in allowed}

    def _generation_config(self, operation: str, retry_number: int) -> dict[str, Any]:
        return {**DEFAULT_GENERATION_CONFIG, "temperature": self.temperature, "operation": operation, "retry_number": retry_number, "schema_repair": retry_number > 0}

    def _invoke(self, operation: str, payload: dict[str, Any], retry_number: int = 0) -> tuple[dict, dict]:
        schema_type = SCHEMAS[operation]
        prompt = f"{INSTRUCTIONS[operation]}\n\nInput JSON:\n{json.dumps(payload, ensure_ascii=False)}"
        if retry_number > 0:
            prompt += "\n\nThe previous output failed validation. Correct these issues without adding unsupported details: Return a complete response matching the requested schema."
        config_snapshot = self._generation_config(operation, retry_number)
        config = self._types.GenerateContentConfig(
            temperature=self.temperature,
            top_p=DEFAULT_GENERATION_CONFIG["top_p"],
            max_output_tokens=DEFAULT_GENERATION_CONFIG["max_output_tokens"],
            response_mime_type="application/json",
            response_schema=api_response_schema(schema_type),
        )
        last_exc: Exception | None = None
        max_attempts = getattr(self, "max_attempts", 1)
        for attempt in range(1, max_attempts + 1):
            # A rejected budget check is not an outbound call and must not enter
            # the provider-call ledger as one.
            if self.call_budget:
                self.call_budget.consume()
            interval = max(0.0, float(getattr(self, "minimum_request_interval_seconds", 0.0)))
            elapsed = time.monotonic() - getattr(self, "_last_request_started", 0.0)
            if interval and elapsed < interval:
                time.sleep(interval - elapsed)
            self._last_request_started = time.monotonic()
            call_id = str(uuid4())
            call_record = {
                **getattr(self, "call_context", {}),
                "call_id": call_id,
                "operation": "schema_repair" if retry_number else operation,
                "operation_type": "schema_repair" if retry_number else ("retry" if attempt > 1 else getattr(self, "call_context", {}).get("operation_type", operation)),
                "parent_operation": operation if retry_number else getattr(self, "call_context", {}).get("parent_operation"),
                "provider": "gemini",
                "model": self.model,
                "simulated": False,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "pending",
                "retry_number": retry_number + attempt - 1,
                "attempt": attempt,
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "usage_metadata_source": "unavailable",
                "generation_config": config_snapshot,
                "error": None,
            }
            try:
                response = self._client.models.generate_content(model=self.model, contents=prompt, config=config)
            except Exception as exc:
                last_exc = exc
                status = _exception_status(exc)
                call_record.update({
                    "status": "failed",
                    "error": {"http_status": status, "message": _safe_error_text(getattr(exc, "message", None) or exc), "status": _safe_error_text(getattr(exc, "status", None)), "details": _error_details(exc)},
                })
                self.call_history.append(call_record)
                diagnostics = self._diagnostics(operation, call_record)
                logger.error("Gemini call failed: %s", json.dumps(diagnostics, ensure_ascii=False))
                if attempt < max_attempts and status in RETRYABLE_STATUS:
                    delay = _retry_after_seconds(exc)
                    time.sleep(delay if delay is not None else min(2 ** (attempt - 1), 4))
                    continue
                raise self._provider_error(exc, operation, call_record) from exc

            metadata = getattr(response, "usage_metadata", None)
            raw_response = getattr(response, "text", None)
            call_record.update({
                "status": "succeeded",
                "input_tokens": getattr(metadata, "prompt_token_count", None) if metadata else None,
                "output_tokens": getattr(metadata, "candidates_token_count", None) if metadata else None,
                "total_tokens": getattr(metadata, "total_token_count", None) if metadata else None,
                "usage_metadata_source": "provider_reported" if metadata and any(getattr(metadata, key, None) is not None for key in ("prompt_token_count", "candidates_token_count", "total_token_count")) else "unavailable",
                "response_id": getattr(response, "response_id", None),
                "response_text": raw_response,
            })
            try:
                parsed = getattr(response, "parsed", None)
                if parsed is None:
                    text = raw_response
                    if not text:
                        raise ValueError("The provider returned no structured text.")
                    parsed = json.loads(text)
                elif isinstance(parsed, BaseModel):
                    parsed = parsed.model_dump(mode="json")
                if operation == "revise" and isinstance(parsed, dict) and isinstance(parsed.get("updated_constraints"), list):
                    parsed["updated_constraints"] = {
                        item["tag"]: item["value"] for item in parsed["updated_constraints"]
                        if isinstance(item, dict) and isinstance(item.get("tag"), str) and isinstance(item.get("value"), str)
                    }
                result = schema_type.model_validate(parsed)
                self.call_history.append(call_record)
                return result.model_dump(mode="json"), call_record
            except (ValidationError, ValueError, TypeError) as exc:
                call_record["status"] = "validation_failed"
                call_record["error"] = {"http_status": None, "message": _safe_error_text(exc), "validation_details": exc.errors(include_url=False) if isinstance(exc, ValidationError) else []}
                self.call_history.append(call_record)
                logger.error("Gemini structured response validation failed: %s", json.dumps(self._diagnostics(operation, call_record), ensure_ascii=False))
                error = ProviderError("malformed_output", f"Gemini returned an invalid structured {operation} response.", call_record, self._diagnostics(operation, call_record))
                raise error from exc
        assert last_exc is not None
        raise self._provider_error(last_exc, operation, {"call_id": str(uuid4()), "model": self.model, "generation_config": config_snapshot})

    @staticmethod
    def _diagnostics(operation: str, record: dict) -> dict:
        return {"call_id": record.get("call_id"), "operation": operation, "model": record.get("model"), "http_status": (record.get("error") or {}).get("http_status"), "provider_status": (record.get("error") or {}).get("status"), "provider_error": (record.get("error") or {}).get("message"), "provider_error_details": (record.get("error") or {}).get("details"), "validation_details": (record.get("error") or {}).get("validation_details"), "generation_config": record.get("generation_config"), "retry_number": record.get("retry_number")}

    @classmethod
    def _provider_error(cls, exc: Exception, operation: str, record: dict) -> ProviderError:
        status = (record.get("error") or {}).get("http_status") or _exception_status(exc)
        raw = getattr(exc, "message", None) or str(exc)
        message = _safe_error_text(raw)
        lowered = message.lower()
        if status in (401, 403) or "api key" in lowered or "unauthorized" in lowered:
            category = "authentication"
        elif status == 429 or "rate limit" in lowered or "quota" in lowered:
            category = "rate_limit_or_quota"
        elif status in RETRYABLE_STATUS:
            category = "transient_provider_error"
        elif status == 400:
            category = "bad_request"
        elif "timeout" in lowered or "timed out" in lowered:
            category = "timeout"
        elif "connection" in lowered or "network" in lowered:
            category = "network"
        else:
            category = "provider_error"
        record.setdefault("error", {"http_status": status, "message": message})
        diagnostics = cls._diagnostics(operation, record)
        diagnostics["provider_error"] = message
        return ProviderError(category, message or "Gemini request failed.", record, diagnostics)

    def generate(self, operation: str, payload: dict[str, Any], *, allow_schema_repair: bool = True) -> tuple[dict[str, Any], Usage]:
        """Call Gemini, optionally making one schema-repair call after invalid output."""
        if operation not in SCHEMAS:
            raise ValueError(f"Unsupported Gemini operation: {operation}")
        history_start = len(self.call_history)
        try:
            result, _record = self._invoke(operation, payload)
        except ProviderError as exc:
            if exc.category != "malformed_output" or not allow_schema_repair:
                raise
            result, _record = self._invoke(operation, payload, retry_number=1)
        records = self.call_history[history_start:]
        input_values = [record["input_tokens"] for record in records]
        output_values = [record["output_tokens"] for record in records]
        total_values = [record["total_tokens"] for record in records]
        usage = Usage(
            "gemini", self.model,
            sum(input_values) if all(value is not None for value in input_values) else None,
            sum(output_values) if all(value is not None for value in output_values) else None,
            sum(total_values) if all(value is not None for value in total_values) else None,
            simulated=False, call_records=records,
        )
        return result, usage