import json
from pathlib import Path

from app.core.policy import ClarificationCondition, InterfaceCondition
from app.core.revision import apply_revision, downstream_closure
from app.core.workflow import analyze_prompt, apply_clarification, clarification_card, create_session, make_plan
from app.models.domain import RevisionRequest, TaskPlan, TaskStep


def scenario(scenario_id):
    path = Path(__file__).parents[1] / "data" / "task_suite.json"
    return next(s for s in json.loads(path.read_text(encoding="utf-8"))["scenarios"] if s["id"] == scenario_id)


def test_four_task_states_and_adaptive_policy():
    s1 = create_session(scenario("S1-01")["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, scenario("S1-01"))
    s2 = create_session(scenario("S2-01")["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, scenario("S2-01"))
    s3 = create_session(scenario("S3-01")["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, scenario("S3-01"))
    s4 = create_session(scenario("S4-01")["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, scenario("S4-01"))
    assert (s1["matrix_cell"], s1["view"], s1["status"]) == ("S1", "compact", "ready")
    assert (s2["matrix_cell"], s2["view"], s2["status"]) == ("S2", "compact", "awaiting_clarification")
    assert (s3["matrix_cell"], s3["view"], s3["status"]) == ("S3", "structured", "ready")
    assert (s4["matrix_cell"], s4["view"], s4["status"]) == ("S4", "structured", "awaiting_clarification")


def test_static_policies_do_not_adapt_to_complexity():
    item = scenario("S3-01")
    compact = create_session(item["initial_prompt"], InterfaceCondition.STATIC_COMPACT, ClarificationCondition.WITHOUT_CLARIFICATION, item)
    structured = create_session(item["initial_prompt"], InterfaceCondition.STATIC_STRUCTURED, ClarificationCondition.WITHOUT_CLARIFICATION, item)
    assert compact["view"] == "compact"
    assert structured["view"] == "structured"
    assert compact["clarification_card"] is None


def test_clarification_custom_answer_and_skip_keep_assumptions_visible():
    item = scenario("S2-01")
    answered = create_session(item["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, item)
    apply_clarification(answered, {"date_time": "Next Saturday", "guest_count": "8 people"}, False)
    assert answered["clarification"]["interaction_count"] == 1
    assert answered["clarification_interactions"] == 1
    assert any("Next Saturday" in value for value in answered["assumptions"])
    assert answered["plan"]
    skipped = create_session(item["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, item)
    apply_clarification(skipped, {}, True)
    assert skipped["clarification"]["skipped"] is True
    assert skipped["clarification_interactions"] == 1
    assert skipped["assumptions"] == item["assumptions"]


def test_without_clarification_starts_with_visible_assumptions():
    item = scenario("S4-01")
    session = create_session(item["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITHOUT_CLARIFICATION, item)
    assert session["clarification_card"] is None
    assert session["status"] == "ready"
    assert session["assumptions"] == item["assumptions"]


def test_h1_controlled_clarification_is_independent_of_runtime_model_classification():
    from app.services.llm.base import Usage

    class GeminiWithMissedGap:
        name = "gemini"
        model = "fake-gemini"
        call_history = []
        def generate(self, operation, payload):
            assert operation == "analyze"
            facts = {"goals":["Plan a group activity"],"constraints":[],"distinct_subgoals":["one activity"],"proposed_steps":[{"id":"step_1","description":"Prepare an activity","constraint_tags":["activity"]}],"critical_missing_fields":[],"optional_missing_fields":["audience"],"assumptions":[],"material_interpretations":[],"constraint_interactions":[]}
            return facts, Usage("gemini", self.model, None, None, None, False, [])

    item = scenario("S4-01")
    session = create_session(item["initial_prompt"], InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, item, GeminiWithMissedGap())
    assert session["analysis"]["ambiguity"] == "clear"
    assert session["clarification_card"] is not None
    assert session["status"] == "awaiting_clarification"


def test_revision_ignores_unknown_ids_when_a_valid_step_mapping_remains():
    plan = TaskPlan(steps=[
        TaskStep(id="step_1", description="independent", constraint_tags=["scope"], status="completed", output_summary="keep"),
        TaskStep(id="step_2", description="changed", constraint_tags=["timing"], status="completed", output_summary="old"),
        TaskStep(id="step_3", description="depends", depends_on=["step_2"], constraint_tags=["review"], status="completed", output_summary="old review"),
    ])
    mapped = apply_revision(plan, RevisionRequest(change_request="Change the session length", directly_affected_step_ids=["step_2", "unknown"], changed_constraint_tags=["timing", "unknown_tag"]), regenerated_outputs={"step_2":"new","step_3":"new review"})
    assert mapped["fallback"] is False
    assert mapped["directly_affected"] == ["step_2"]
    assert mapped["preserved"] == ["step_1"]
    assert mapped["plan"].steps[0].output_summary == "keep"
    unknown = apply_revision(plan, RevisionRequest(change_request="Change", directly_affected_step_ids=["missing"]))
    assert unknown["fallback"] is True
    assert len(unknown["regenerated"]) == 3


def test_revision_changed_tag_matches_downstream_and_preserves_other_outputs():
    plan = TaskPlan(steps=[
        TaskStep(id="step_1", description="scope", constraint_tags=["scope"], status="completed", output_summary="keep exactly"),
        TaskStep(id="step_2", description="schedule", constraint_tags=["time"], depends_on=["step_1"], status="completed", output_summary="old schedule"),
        TaskStep(id="step_3", description="check", constraint_tags=["check"], depends_on=["step_2"], status="completed", output_summary="old check"),
        TaskStep(id="step_4", description="extras", constraint_tags=["extras"], status="completed", output_summary="untouched"),
    ])
    assert downstream_closure(plan, {"step_2"}) == {"step_2", "step_3"}
    result = apply_revision(plan, RevisionRequest(change_request="Change the time", changed_constraint_tags=["time"]), regenerated_outputs={"step_2":"new schedule","step_3":"new check"})
    assert result["directly_affected"] == ["step_2"]
    assert result["regenerated"] == ["step_2", "step_3"]
    assert result["preserved"] == ["step_1", "step_4"]
    revised_by_id = {step.id: step for step in result["plan"].steps}
    assert revised_by_id["step_1"].output_summary == "keep exactly"
    assert revised_by_id["step_4"].output_summary == "untouched"
    assert revised_by_id["step_2"].output_summary == "new schedule"


def test_linear_closure_is_recorded_as_degenerate_selective():
    plan = TaskPlan(steps=[
        TaskStep(id="a", description="A", constraint_tags=["start"]),
        TaskStep(id="b", description="B", constraint_tags=["middle"], depends_on=["a"]),
        TaskStep(id="c", description="C", constraint_tags=["end"], depends_on=["b"]),
    ])
    result = apply_revision(
        plan,
        RevisionRequest(change_request="Change the first condition", changed_constraint_tags=["start"]),
    )
    assert result["fallback"] is False
    assert result["degenerate_selective"] is True
    assert result["preserved"] == []
    assert set(result["affected"]) == {"a", "b", "c"}


def test_empty_or_unmatched_revision_uses_full_regeneration_fallback():
    plan = make_plan("complex", True)
    empty = apply_revision(plan, RevisionRequest(change_request="Something changed"))
    assert empty["fallback"] is True
    assert empty["fallback_reason"] == "no_valid_mapping"
    assert empty["regenerated"] == [step.id for step in plan.steps]
    unknown = apply_revision(plan, RevisionRequest(change_request="Change", changed_constraint_tags=["not-known"]))
    assert unknown["fallback"] is True

def test_clarification_defaults_match_field_types_and_allow_free_text():
    analysis = analyze_prompt("Plan a workshop")
    card = clarification_card(
        analysis,
        controlled_fields=["available time or duration", "audience size", "unclassified detail"],
    )
    assert card is not None
    fields = {field["field"]: field for field in card["fields"]}
    assert fields["available time or duration"]["options"] == ["30 minutes", "1 hour", "2 hours", "Half day"]
    assert fields["audience size"]["options"] == ["1–5", "6–15", "16–30", "More than 30"]
    assert fields["unclassified detail"]["options"] == []
    assert fields["unclassified detail"]["custom_allowed"] is True
