from app.persistence.store import Store


def test_evaluation_rows_are_retrievable_from_sqlite(tmp_path):
    store = Store(tmp_path / "research.sqlite3")
    row = {"run_id":"test-run","hypothesis":"H2","scenario_id":"S1-01","condition":"ADAPTIVE","provider":"mock"}
    store.save_evaluation_record(row)
    assert store.recent_evaluations(1) == [row]


def test_additive_trial_and_call_records_preserve_artifacts_and_deduplicate_calls(tmp_path):
    store = Store(tmp_path / "evaluation.sqlite3")
    store.save_run("run-1", {"provider":"mock"})
    store.save_trial("run-1", "trial-1", "S1-01", "H2", "ADAPTIVE", "running", None)
    store.save_trial_artifact("run-1", "trial-1", "checkpoint", {"value":"kept"})
    store.save_trial("run-1", "trial-1", "S1-01", "H2", "ADAPTIVE", "completed", {"status":"completed"})
    assert store.get_trial("run-1", "trial-1")["artifacts"]["checkpoint"]["value"] == "kept"
    call = {"call_id":"call-1", "run_id":"run-1", "trial_id":"trial-1", "scenario_id":"S1-01", "condition":"ADAPTIVE", "timestamp":"2026-01-01T00:00:00Z", "provider":"gemini", "input_tokens":None}
    store.save_provider_call(call)
    store.save_provider_call(call)
    assert store.list_provider_calls("run-1") == [call]