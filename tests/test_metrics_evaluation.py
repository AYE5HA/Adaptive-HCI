import json
from pathlib import Path

import pytest

from evaluation.metrics import constraint_satisfaction, information_quantity, preservation_ratio, provider_usage
from evaluation.run_evaluation import _h2_base_session_from_artifact, live_call_upper_bound, preflight, simulate_mock, trial_plan, write_outputs
from app.persistence.store import Store


def test_constraint_satisfaction_keeps_unknown_explicit():
    metric = constraint_satisfaction({"a": True, "b": None, "c": False})
    assert metric == {"satisfied": 1, "total": 3, "unknown": 1, "score": pytest.approx(1 / 3), "metric_source": "manual_review_required"}


def test_information_and_preservation_metrics():
    assert information_quantity("a short line", 2, 3)["words"] == 3
    assert preservation_ratio(["a", "b", "c"], ["b", "x"])["ratio"] == pytest.approx(1 / 3)
    assert preservation_ratio([], ["x"])["ratio"] is None


def test_usage_unknown_tokens_and_mock_live_separation():
    actual = provider_usage([{"provider":"gemini","input_tokens":12,"output_tokens":None,"total_tokens":None}])
    assert actual["input_tokens"] == 12
    assert actual["output_tokens"] is None
    simulated = provider_usage([{"provider":"mock"},{"provider":"mock"}])
    assert simulated["metric_source"] == "simulated"
    assert simulated["provider_reported_total_tokens"] is None
    with pytest.raises(ValueError):
        provider_usage([{"provider":"mock"},{"provider":"gemini"}])


def test_mock_evaluation_has_all_comparisons_without_claiming_participants():
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    records = []
    simulate_mock(suite, records, "test-run")
    assert sum(row["hypothesis"] == "H1" for row in records) == 12
    assert sum(row["hypothesis"] == "H2" for row in records) == 36
    assert sum(row["hypothesis"] == "H3" for row in records) == 12
    assert all(row["task_completion"]["constraint_satisfaction"]["score"] is None for row in records)
    selective = next(row for row in records if row["hypothesis"] == "H3" and row["condition"] == "SELECTIVE_CONTINUATION")
    full = next(row for row in records if row["hypothesis"] == "H3" and row["condition"] == "FULL_REGENERATION")
    assert selective["revision_checkpoint"] == full["revision_checkpoint"]
    assert selective["preserved_step_ids"] == ["step_1"]
    assert full["preserved_step_ids"] == []
    assert selective["usage"]["simulated_call_count"] == len(selective["regenerated_step_ids"])
    h2 = next(row for row in records if row["hypothesis"] == "H2")
    assert h2["usage"]["simulated_call_count"] == 0
    assert h2["provider_usage_records"] == []
    assert h2["runtime_predictions"] is None
    assert h2["runtime_prediction_source"] == "not_run_in_mock_fixture"
    assert h2["view_selection_source"] == "synthetic_gold_fixture; not classifier output"


def test_live_dry_run_cap_is_precomputable():
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    assert live_call_upper_bound(suite) == preflight(suite, {"H1", "H2", "H3"})["estimated_provider_calls_without_retries"]
    assert live_call_upper_bound(suite) > 103


def test_live_quality_score_uses_three_independent_judge_calls_and_verifies_evidence():
    from evaluation.run_evaluation import _score_live_output, load_suite
    from app.services.llm.base import Usage

    scenario = next(item for item in load_suite()["scenarios"] if item["id"] == "S1-01")

    class Evaluator:
        model = "independent-judge"
        temperature = 0.0

        def __init__(self):
            self.calls = 0

        def set_call_context(self, **kwargs):
            self.call_context = kwargs

        def generate(self, operation, payload):
            self.calls += 1
            assert operation == "evaluate"
            criteria = payload["criteria"]
            result = {"criteria": [
                {"criterion_id": criteria[0]["criterion_id"], "score": "SATISFIED", "evidence": "stretch"},
                {"criterion_id": criteria[1]["criterion_id"], "score": "SATISFIED", "evidence": "invented quote"},
                {"criterion_id": criteria[2]["criterion_id"], "score": "UNSCORABLE", "evidence": "Not enough output detail."},
                {"criterion_id": criteria[3]["criterion_id"], "score": "NOT_SATISFIED", "evidence": "The duration is not stated."},
            ], "summary": "Test-only score."}
            return result, Usage("gemini", self.model, 1, 2, 3)

    evaluator = Evaluator()
    result = _score_live_output(
        scenario,
        "Stretch briefly, then refill water and look outside.",
        evaluator,
        context={"run_id": "test-run", "scenario_id": scenario["id"]},
    )
    assert evaluator.calls == 3
    assert result["metric_source"] == "separate_judge_model_majority_of_three_not_human_review"
    assert result["judge_model"] == "independent-judge"
    assert result["judge_temperature"] == 0.0
    assert result["judge_repetitions"] == 3
    assert result["usage"]["calls"] == 3
    assert result["criteria"][1]["score"] == "UNSCORABLE"
    assert result["criteria"][1]["evidence_verified"] is False


def test_preflight_and_scenario_selection_match_locked_trial_counts():
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    assert preflight(suite, {"H1"})["trial_records"] == 12
    assert preflight(suite, {"H2"})["trial_records"] == 36
    assert preflight(suite, {"H3"})["trial_records"] == 12
    assert preflight(suite, {"H1", "H2", "H3"})["trial_records"] == 60
    assert len(trial_plan(suite, {"H1", "H2", "H3"}, {"S1-01"})) == 3


def test_review_outputs_are_blinded_and_key_maps_each_output(tmp_path):
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    records = []
    simulate_mock(suite, records, "review-test", hypotheses={"H2"}, scenario_ids={"S3-01"})
    output_store=Store(tmp_path / "test.sqlite3")
    jsonl, _summary, review, key = write_outputs(suite, records, "review-test", "mock", output_dir=tmp_path, store=output_store)
    review_text = review.read_text(encoding="utf-8-sig")
    assert "ADAPTIVE" not in review_text
    assert "STATIC_COMPACT" not in review_text
    assert "STATIC_STRUCTURED" not in review_text
    mappings = list(__import__("csv").DictReader(key.open(encoding="utf-8-sig")))
    assert {row["output_id"] for row in mappings} == {row["output_id"] for row in records}
    assert all(row["clarification_condition"] == "WITHOUT_CLARIFICATION" for row in records)
    assert all(row["interface_information"]["metric_source"] == "objective_proxy" for row in records)
    assert len({row["output_text"] for row in records}) == 1
    assert len({row["displayed_output_text"] for row in records}) > 1
    assert jsonl.is_file()
    assert (tmp_path / "review-test_manifest.json").is_file()
    assert (tmp_path / "review-test_allocation.csv").is_file()
    assert (tmp_path / "review-test_comparisons.csv").is_file()
    assert (tmp_path / "review-test_results.md").is_file()
    assert "no human participants" in (tmp_path / "review-test_results.md").read_text(encoding="utf-8").lower()
    run_metadata=json.loads(jsonl.read_text(encoding="utf-8").splitlines()[0])
    assert run_metadata["started_at"] and run_metadata["completed_at"]
    assert run_metadata["trial_count"] == 3
    assert output_store.get_run("review-test")["status"] == "completed"


def test_fake_live_h3_uses_one_shared_plan_and_revision_phase_ledger(tmp_path):
    from app.services.llm.base import Usage
    from evaluation.run_evaluation import _run_live_h3, load_suite

    scenario = next(item for item in load_suite()["scenarios"] if item["id"] == "S3-01")
    class FakeGemini:
        name = "gemini"
        model = "fake-gemini"
        def __init__(self, uncertain=False): self.call_history = []; self.context = {}; self.revision_payload = None; self.uncertain = uncertain
        def set_call_context(self, **kwargs): self.context = kwargs
        def generate(self, operation, payload):
            call = {**self.context, "call_id":f"{self.model}-{len(self.call_history)+1}", "provider":"gemini", "model":self.model, "status":"succeeded", "input_tokens":10, "output_tokens":5, "total_tokens":15, "usage_metadata_source":"provider_reported", "retry_number":0}
            self.call_history.append(call)
            if operation == "analyze":
                return {"goals":["Plan sessions"],"constraints":["time","audience","materials"],
                    "constraint_interactions":[["time","audience"],["audience","materials"]],
                    "distinct_subgoals":["session one","session two","review"],"proposed_steps":[
                    {"id":"step_1","description":"Prepare session one","constraint_tags":["session_1_duration"]},
                    {"id":"step_2","description":"Prepare session two","constraint_tags":["session_2_duration"],"depends_on":["step_1"]},
                    {"id":"step_3","description":"Review the plan","constraint_tags":["review"],"depends_on":["step_2"]}],
                    "critical_missing_fields":[],"optional_missing_fields":[],"assumptions":[],
                    "material_interpretations":[]}, Usage("gemini",self.model,10,5,15,False,[call])
            if operation == "execute_step": return {"summary":"Completed step"}, Usage("gemini",self.model,10,5,15,False,[call])
            if operation == "revise":
                self.revision_payload = payload
                return {"changed_constraint_tags":[] if self.uncertain else ["session_2_duration"],"directly_affected_step_ids":[] if self.uncertain else ["step_2"],"updated_constraints":{},"explanation":"Uncertain mapping." if self.uncertain else "Mapped to session two."}, Usage("gemini",self.model,10,5,15,False,[call])
            if operation == "plan": return {"steps":[{"id":"fresh_1","description":"Revised session one","constraint_tags":["session_1_duration"]},{"id":"fresh_2","description":"Revised session two","constraint_tags":["session_2_duration"],"depends_on":["fresh_1"]},{"id":"fresh_3","description":"Review revised plan","constraint_tags":["review"],"depends_on":["fresh_2"]}]}, Usage("gemini",self.model,10,5,15,False,[call])
            if operation == "evaluate": return {"criteria":[{"criterion_id":criterion["criterion_id"],"score":"UNSCORABLE","evidence":"Fake output is too brief to assess the criterion."} for criterion in payload["criteria"]],"summary":"Fake evaluator result."}, Usage("gemini",self.model,10,5,15,False,[call])
            raise AssertionError(operation)

    fake = FakeGemini()
    judge = FakeGemini()
    judge.model = "fake-independent-judge"
    judge.temperature = 0.0
    store = Store(tmp_path / "live-fake.sqlite3")
    rows = _run_live_h3("fake-run", load_suite(), scenario, fake, store, "fixed-seed", judge_provider=judge)
    assert len(rows) == 2
    selective = next(row for row in rows if row["condition"] == "SELECTIVE_CONTINUATION")
    full = next(row for row in rows if row["condition"] == "FULL_REGENERATION")
    assert selective["initial_plan_hash"] == full["initial_plan_hash"]
    assert selective["shared_snapshot_hash"] == full["shared_snapshot_hash"]
    assert selective["branch_start_hash_matches"] and full["branch_start_hash_matches"]
    assert selective["revision_request"] == full["revision_request"]
    assert selective["revision_usage"]["input_tokens"] is not None
    assert selective["automated_quality_evaluation"]["metric_source"] == "separate_judge_model_majority_of_three_not_human_review"
    assert selective["automated_quality_evaluation"]["judge_model"] == "fake-independent-judge"
    assert selective["automated_quality_evaluation"]["judge_repetitions"] == 3
    assert selective["usage"]["input_tokens"] > selective["revision_usage"]["input_tokens"]
    assert selective["preserved_step_ids"] == ["step_1"]
    assert fake.revision_payload["known_steps"][1]["step_id"] == "step_2"
    assert selective["actual_strategy"] == "SELECTIVE_CONTINUATION"
    assert set(selective["regenerated_step_ids"]) == {"step_2", "step_3"}
    assert set(full["regenerated_step_ids"]) == {"fresh_1", "fresh_2", "fresh_3"}
    assert all(record.get("run_id") == "fake-run" for record in store.list_provider_calls("fake-run"))
    previous_calls=len(fake.call_history)
    previous_judge_calls=len(judge.call_history)
    resumed=_run_live_h3("fake-run",load_suite(),scenario,fake,store,"fixed-seed",judge_provider=judge)
    assert len(fake.call_history)==previous_calls
    assert len(judge.call_history)==previous_judge_calls
    assert {row["trial_id"] for row in resumed}=={row["trial_id"] for row in rows}
    fake_uncertain = FakeGemini(uncertain=True)
    judge_uncertain = FakeGemini()
    judge_uncertain.model = "fake-independent-judge"
    judge_uncertain.temperature = 0.0
    fallback_rows = _run_live_h3("fallback-run", load_suite(), scenario, fake_uncertain, Store(tmp_path / "fallback.sqlite3"), "fixed-seed", judge_provider=judge_uncertain)
    fallback_selective = next(row for row in fallback_rows if row["condition"] == "SELECTIVE_CONTINUATION")
    fallback_full = next(row for row in fallback_rows if row["condition"] == "FULL_REGENERATION")
    assert fallback_selective["revision_fallback"] is True
    assert fallback_selective["actual_strategy"] == "FULL_REGENERATION_FALLBACK"
    assert set(fallback_selective["regenerated_step_ids"]) == {"fresh_1", "fresh_2", "fresh_3"}
    assert fallback_selective["regenerated_step_ids"] == fallback_full["regenerated_step_ids"]


def test_review_score_join_writes_scored_trials_and_descriptive_report(tmp_path):
    import csv
    from evaluation.run_evaluation import _analyze_scores
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    records = []
    simulate_mock(suite, records, "score-test", hypotheses={"H2"}, scenario_ids={"S3-01"})
    _jsonl, _summary, review, _key = write_outputs(suite, records, "score-test", "mock", output_dir=tmp_path, store=Store(tmp_path / "scores.sqlite3"))
    rows=list(csv.DictReader(review.open(encoding="utf-8-sig",newline="")))
    for row in rows: row["score"]="SATISFIED"
    scored=tmp_path/"scored.csv"
    with scored.open("w",encoding="utf-8-sig",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    store=Store(tmp_path/"scores.sqlite3")
    reviewed=_analyze_scores("score-test",scored,tmp_path,store)
    assert reviewed.is_file()
    assert (tmp_path/"score-test_analysis.md").is_file()
    scored_trials=[row for row in store.recent_evaluations(20) if row.get("run_id")=="score-test"]
    assert scored_trials
    assert all(row["task_completion"]["constraint_satisfaction"]["metric_source"]=="independent_blinded_review" for row in scored_trials)


def test_h2_resume_unwraps_persisted_base_session_artifact():
    session = {"analysis":{"complexity":{"label":"simple"}},"plan":{"steps":[]}}
    assert _h2_base_session_from_artifact({"scenario_id":"S2-01","session":session}) is session
    assert _h2_base_session_from_artifact(session) is session

def test_interrater_bootstrap_view_and_confusion_metrics():
    from evaluation.metrics import cohen_kappa, paired_bootstrap_ci, view_selection_accuracy, classification_confusion_matrix

    agreement = cohen_kappa(
        ["SATISFIED", "NOT_SATISFIED", "SATISFIED", "PARTIALLY_SATISFIED"],
        ["SATISFIED", "NOT_SATISFIED", "PARTIALLY_SATISFIED", "PARTIALLY_SATISFIED"],
    )
    assert agreement["n"] == 4

    interval = paired_bootstrap_ci([0.2, 0.4, 0.6], [0.3, 0.5, 0.7], repetitions=1000, seed=7)
    assert interval["mean_difference"] == pytest.approx(0.1)

    accuracy = view_selection_accuracy(
        ["simple", "complex", "simple", "complex"],
        ["compact", "structured", "structured", "compact"],
    )
    assert accuracy["accuracy"] == pytest.approx(0.5)

    confusion = classification_confusion_matrix(
        ["simple", "simple", "complex", "complex"],
        ["simple", "complex", "simple", "complex"],
        labels=["simple", "complex"],
    )
    assert confusion["matrix"]["simple"] == {"simple": 1, "complex": 1}
    assert confusion["accuracy"] == pytest.approx(0.5)
