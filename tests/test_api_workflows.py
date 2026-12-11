import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.persistence.store import Store
from app.services.llm.base import Usage


@pytest.fixture
def client(tmp_path):
    routes._sessions.clear()
    routes._execution_tasks.clear()
    routes._store = Store(tmp_path / "sessions.sqlite3")
    with TestClient(app) as test_client:
        yield test_client
    routes._sessions.clear()
    routes._execution_tasks.clear()
    routes._store = None


def start(client, scenario_id, **overrides):
    scenario = next(s for s in client.get("/api/research/scenarios").json()["scenarios"] if s["id"] == scenario_id)
    body = {"prompt": scenario["initial_prompt"], "scenario_id": scenario_id, **overrides}
    response = client.post("/api/research/sessions", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def wait_for_session(client, session_id, expected="completed"):
    for _ in range(100):
        session = client.get(f"/api/sessions/{session_id}").json()
        if session["status"] in {expected, "failed"}:
            return session
        time.sleep(0.01)
    raise AssertionError(f"Session did not reach {expected}; last status was {session['status']}")


def test_simple_clear_full_mock_workflow_and_persistence(client):
    session = start(client, "S1-01")
    assert session["matrix_cell"] == "S1"
    completed = client.post(f"/api/sessions/{session['id']}/steps/next", json={}).json()
    assert completed["status"] == "completed"
    assert completed["plan"]["steps"][0]["output_summary"].startswith("SIMULATED DEMO RESPONSE")
    routes._sessions.pop(session["id"])
    restored = client.get(f"/api/sessions/{session['id']}").json()
    assert restored["status"] == "completed"
    event = next(event for event in restored["events"] if event["kind"] == "step_completed")
    usage_record = restored["model_usage"][-1]
    assert usage_record["simulated"] is True
    assert event["usage_is_simulated"] is usage_record["simulated"]
    assert usage_record["input_tokens"] is None
    assert usage_record["output_tokens"] is None
    assert usage_record["total_tokens"] is None


def test_gemini_step_event_matches_persisted_usage_with_unknown_tokens(client, monkeypatch):
    class FakeGemini:
        name = "gemini"
        model = "fake-gemini"
        call_history = []

        def generate(self, operation, payload):
            record = {"provider":"gemini", "model":self.model, "input_tokens":None, "output_tokens":None, "total_tokens":None, "simulated":False}
            self.call_history.append(record)
            usage = Usage("gemini", self.model, simulated=False, call_records=[record])
            if operation == "analyze":
                facts = {
                    "goals":["Prepare a summary"], "constraints":[], "distinct_subgoals":[],
                    "proposed_steps":[
                        {"id":"step_1", "description":"Review the notes"},
                        {"id":"step_2", "description":"Prepare the summary", "depends_on":["step_1"]},
                        {"id":"step_3", "description":"Add a conclusion", "depends_on":["step_2"]}],
                    "critical_missing_fields":[], "optional_missing_fields":[], "assumptions":[],
                    "material_interpretations":[], "constraint_interactions":[],
                }
                return facts, usage
            assert operation == "execute_step"
            return {"summary":"Prepared by fake Gemini"}, usage

    fake_gemini = FakeGemini()
    monkeypatch.setattr(routes, "get_provider", lambda settings: fake_gemini)
    created = client.post("/api/sessions", json={"prompt":"Summarize these notes."})
    assert created.status_code == 200, created.text
    session_id = created.json()["id"]
    completed = wait_for_session(client, session_id)
    assert completed["status"] == "completed"

    routes._sessions.pop(session_id)
    restored = client.get(f"/api/sessions/{session_id}").json()
    event = next(event for event in restored["events"] if event["kind"] == "step_completed")
    usage_record = restored["model_usage"][-1]
    assert usage_record["provider"] == "gemini"
    assert usage_record["simulated"] is False
    assert event["usage_is_simulated"] is usage_record["simulated"] is False
    assert usage_record["input_tokens"] is None
    assert usage_record["output_tokens"] is None
    assert usage_record["total_tokens"] is None
    assert len(restored["plan"]["steps"]) == 1
    assert not any(event["kind"] == "paused_at_boundary" for event in restored["events"])


def test_ordinary_complex_gemini_task_advances_without_manual_continue(client, monkeypatch):
    class FakeGemini:
        name = "gemini"
        model = "fake-gemini"
        call_history = []

        def generate(self, operation, payload):
            record = {"provider":"gemini", "model":self.model, "operation":operation,
                      "input_tokens":None, "output_tokens":None, "total_tokens":None, "simulated":False}
            self.call_history.append(record)
            usage = Usage("gemini", self.model, simulated=False, call_records=[record])
            if operation == "analyze":
                return {"goals":["Prepare a workshop"], "constraints":["a","b","c"],
                    "distinct_subgoals":["agenda","materials","follow-up"],
                    "proposed_steps":[
                        {"id":"step_1","description":"Draft the agenda","constraint_tags":["agenda"]},
                        {"id":"step_2","description":"Prepare materials","constraint_tags":["materials"],"depends_on":["step_1"]},
                        {"id":"step_3","description":"Write the follow-up","constraint_tags":["follow_up"],"depends_on":["step_2"]}],
                    "critical_missing_fields":[], "optional_missing_fields":[], "assumptions":[],
                    "material_interpretations":[], "constraint_interactions":[["a","b"]]}, usage
            assert operation == "execute_step"
            return {"summary":f"Completed {payload['description']}"}, usage

    fake = FakeGemini()
    monkeypatch.setattr(routes, "get_provider", lambda settings: fake)
    response = client.post("/api/sessions", json={"prompt":"Prepare a workshop with an agenda, materials, and follow-up."})
    assert response.status_code == 200, response.text
    session = wait_for_session(client, response.json()["id"])
    assert session["analysis"]["complexity"]["label"] == "complex"
    assert session["status"] == "completed"
    assert [step["status"] for step in session["plan"]["steps"]] == ["completed"] * 3
    assert sum(record["operation"] == "execute_step" for record in fake.call_history) == 3


def test_assistant_pause_takes_effect_after_current_step_and_resumes(client, monkeypatch):
    class FakeGemini:
        name = "gemini"
        model = "fake-gemini"
        first_step_started = threading.Event()
        release_first_step = threading.Event()
        call_history = []

        def generate(self, operation, payload):
            record = {"provider":"gemini", "model":self.model, "operation":operation,
                      "input_tokens":None, "output_tokens":None, "total_tokens":None, "simulated":False}
            self.call_history.append(record)
            usage = Usage("gemini", self.model, simulated=False, call_records=[record])
            if operation == "analyze":
                return {"goals":["Prepare a workshop"], "constraints":["a","b","c"],
                    "distinct_subgoals":["agenda","materials","follow-up"],
                    "proposed_steps":[
                        {"id":"step_1","description":"Draft the agenda","constraint_tags":["agenda"]},
                        {"id":"step_2","description":"Prepare materials","constraint_tags":["materials"],"depends_on":["step_1"]},
                        {"id":"step_3","description":"Write the follow-up","constraint_tags":["follow_up"],"depends_on":["step_2"]}],
                    "critical_missing_fields":[], "optional_missing_fields":[], "assumptions":[],
                    "material_interpretations":[], "constraint_interactions":[["a","b"]]}, usage
            if payload["description"] == "Draft the agenda":
                self.first_step_started.set()
                assert self.release_first_step.wait(5)
            return {"summary":f"Completed {payload['description']}"}, usage

    fake = FakeGemini()
    monkeypatch.setattr(routes, "get_provider", lambda settings: fake)
    created = client.post("/api/sessions", json={"prompt":"Prepare a workshop with agenda, materials and follow-up."}).json()
    assert fake.first_step_started.wait(2)
    response = client.post(f"/api/sessions/{created['id']}/pause", json={})
    assert response.status_code == 200
    assert response.json()["pause_requested"] is True
    fake.release_first_step.set()
    paused = wait_for_session(client, created["id"], expected="paused_at_boundary")
    assert paused["status"] == "paused_at_boundary"
    assert paused["plan"]["steps"][0]["status"] == "completed"
    assert paused["plan"]["steps"][1]["status"] == "pending"
    resumed = client.post(f"/api/sessions/{created['id']}/resume", json={})
    assert resumed.status_code == 200
    completed = wait_for_session(client, created["id"])
    assert completed["status"] == "completed"
    assert all(step["status"] == "completed" for step in completed["plan"]["steps"])


def test_simple_ambiguous_skip_displays_assumptions_and_continues(client):
    session = start(client, "S2-01")
    assert session["status"] == "awaiting_clarification"
    continued = client.post(f"/api/sessions/{session['id']}/clarify", json={"skipped":True,"answers":{}}).json()
    assert continued["status"] == "ready"
    assert continued["clarification"]["skipped"] is True
    assert continued["clarification_interactions"] == 1
    assert continued["assumptions"]
    assert client.post(f"/api/sessions/{session['id']}/steps/next", json={}).json()["status"] == "completed"


def test_h1_with_and_without_clarification_conditions(client):
    with_card = start(client, "S2-02", clarification_condition="WITH_CLARIFICATION")
    without_card = start(client, "S2-02", clarification_condition="WITHOUT_CLARIFICATION")
    assert with_card["clarification_card"] is not None
    assert without_card["clarification_card"] is None
    assert without_card["assumptions"]
    answered = client.post(f"/api/sessions/{with_card['id']}/clarify", json={"answers":{"subject":"Maths"}}).json()
    assert answered["clarification_interactions"] == 1
    assert answered["corrective_turns"] == 0


def test_custom_clarification_then_complex_structured_execution(client):
    session = start(client, "S4-01")
    fields = {item["field"] for item in session["clarification_card"]["fields"]}
    answers = {field:"A user supplied constraint" for field in fields}
    session = client.post(f"/api/sessions/{session['id']}/clarify", json={"answers":answers}).json()
    assert session["analysis"]["complexity"]["label"] == "complex"
    assert session["view"] == "structured"
    session = client.post(f"/api/sessions/{session['id']}/steps/next", json={}).json()
    assert session["status"] == "paused_at_boundary"
    assert session["plan"]["steps"][0]["status"] == "completed"


def test_adaptive_and_static_interface_conditions_are_independent(client):
    adaptive = start(client, "S3-01")
    compact = start(client, "S3-01", interface_condition="STATIC_COMPACT")
    structured = start(client, "S1-01", interface_condition="STATIC_STRUCTURED")
    assert adaptive["view"] == "structured"
    assert compact["view"] == "compact"
    assert structured["view"] == "structured"
    assert client.post(f"/api/sessions/{compact['id']}/view", json={"view":"structured"}).status_code == 200


@pytest.mark.parametrize("condition,expected_preserved", [("SELECTIVE_CONTINUATION", ["step_1"]), ("FULL_REGENERATION", [])])
def test_h3_selective_and_full_regeneration_at_same_checkpoint(client, condition, expected_preserved):
    session = start(client, "S3-01")
    session = client.post(f"/api/sessions/{session['id']}/steps/next", json={}).json()
    request = {"change_request":"Shorten the second session.","changed_constraint_tags":["session_2_duration"],"updated_constraints":{"session_2_duration":"30 minutes"}}
    result = client.post(f"/api/sessions/{session['id']}/revise", json={**request,"strategy":condition}).json()
    assert result["revision"]["preserved"] == expected_preserved
    assert result["revision"]["fallback"] is False
    assert result["revision"]["regenerated"]


def test_unknown_changed_tag_conservatively_regenerates_full_plan(client):
    session = start(client, "S3-01")
    session = client.post(f"/api/sessions/{session['id']}/steps/next", json={}).json()
    request = {"change_request":"Change something unclear.","changed_constraint_tags":["not-known"]}
    result = client.post(f"/api/sessions/{session['id']}/revise", json=request).json()
    assert result["revision"]["fallback"] is True
    assert result["revision"]["preserved"] == []


def test_mock_mode_does_not_require_gemini_key(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from app.config import get_settings
    get_settings.cache_clear()
    routes._store = Store(tmp_path / "no-key.sqlite3")
    try:
        response = TestClient(app).post("/api/sessions", json={"prompt":"A clear task with a specific goal."})
        assert response.status_code == 200
        assert response.json()["provider"] == "mock"
    finally:
        get_settings.cache_clear()
        routes._store = None


def test_live_mode_missing_key_returns_error_not_mock_success(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from app.config import get_settings
    get_settings.cache_clear()
    routes._store = Store(tmp_path / "no-fallback.sqlite3")
    try:
        response = TestClient(app).post("/api/sessions", json={"prompt":"A task."})
        assert response.status_code == 502
        assert "GEMINI_API_KEY" in response.json()["detail"]["message"]
    finally:
        get_settings.cache_clear()
        routes._store = None


def test_assistant_page_has_no_research_controls(client):
    response = client.get("/")
    assert response.status_code == 200
    page = response.text.lower()
    assert 'data-page="assistant"' in page
    assert 'id="task-form"' in page
    assert 'id="scenario"' not in page
    assert 'id="interface-condition"' not in page
    assert 'id="clarification-condition"' not in page
    assert 'id="hypothesis"' not in page
    assert "research question" not in page
    assert "hci research prototype" not in page
    assert "does not interpret arbitrary requests" in page
    script=(routes.ROOT / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'activeSession.status!=="paused_at_boundary"' in script
    assert '${activeSession.id}/pause' in script


def test_assistant_workflow_needs_only_prompt_and_routes_automatically(client):
    response = client.post("/api/sessions", json={"prompt":"Plan a short team meeting with a clear agenda."})
    assert response.status_code == 200
    session = response.json()
    assert session["scenario_id"] is None
    assert session["interface_condition"] == "ADAPTIVE"
    assert session["clarification_condition"] == "WITH_CLARIFICATION"
    assert session["view"] in {"compact", "structured"}
    assert session["analysis"]["complexity"]["label"] in {"simple", "complex"}


def test_interactive_session_events_and_controlled_export(client, monkeypatch):
    session = client.post("/api/sessions", json={"prompt":"Prepare a clear summary."}).json()
    events = client.get(f"/api/sessions/{session['id']}").json()["events"]
    kinds = {event["kind"] for event in events}
    assert {"session_started", "initial_task_submitted", "presentation_selected"} <= kinds
    assert client.post(f"/api/sessions/{session['id']}/events", json={"kind":"pause_requested", "details":{"api_key":"do-not-store"}}).status_code == 200
    denied = client.get("/api/research/sessions/export")
    assert denied.status_code == 503

    from types import SimpleNamespace
    monkeypatch.setattr(
        "app.api.routes.get_settings",
        lambda: SimpleNamespace(research_export_token="test-research-token"),
    )
    forbidden = client.get(
        "/api/research/sessions/export",
        headers={"X-Research-Export-Token": "wrong-token"},
    )
    assert forbidden.status_code == 403
    exported = client.get(
        "/api/research/sessions/export",
        headers={"X-Research-Export-Token": "test-research-token"},
    )
    assert exported.status_code == 200
    assert session["id"] in exported.text
    assert "pause_requested" in exported.text
    assert "do-not-store" not in exported.text


def test_research_console_retains_controlled_conditions_and_scenario_suite(client):
    page = client.get("/research")
    assert page.status_code == 200
    assert 'id="scenario"' in page.text
    assert 'id="interface-condition"' in page.text
    assert 'id="clarification-condition"' in page.text
    assert 'id="hypothesis"' in page.text
    scenarios = client.get("/api/research/scenarios").json()["scenarios"]
    assert len(scenarios) == 12
    controlled = client.post("/api/research/sessions", json={"prompt":scenarios[0]["initial_prompt"],"scenario_id":scenarios[0]["id"],"interface_condition":"STATIC_STRUCTURED","clarification_condition":"WITHOUT_CLARIFICATION"})
    assert controlled.status_code == 200
    assert controlled.json()["interface_condition"] == "STATIC_STRUCTURED"
    assert controlled.json()["clarification_condition"] == "WITHOUT_CLARIFICATION"


def test_mock_analysis_shows_clarification_only_for_material_gap(client):
    clear = client.post("/api/sessions", json={"prompt":"Summarize these notes in three bullet points."}).json()
    ambiguous = client.post("/api/sessions", json={"prompt":"Organize the celebration."}).json()
    assert clear["clarification_card"] is None
    assert wait_for_session(client, clear["id"])["status"] == "completed"
    assert ambiguous["clarification_card"] is not None
    assert ambiguous["status"] == "awaiting_clarification"