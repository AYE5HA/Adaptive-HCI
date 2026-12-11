import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.analysis import assess_complexity, make_task_spec
from app.core.policy import InterfaceCondition, initial_view, matrix_cell
from app.models.domain import TaskPlan, TaskStep
from app.core.workflow import analyze_prompt
from app.core.workflow import create_session
from app.core.policy import ClarificationCondition


def assessment(constraints=(), subgoals=(), branch_points=0):
    pairs = [list(constraints[:2])] if len(constraints) >= 2 else []
    return assess_complexity(
        constraint_interactions=pairs,
        distinct_subgoals=list(subgoals),
        dependency_branch_points=branch_points,
    )


def test_complexity_threshold_and_criteria():
    assert assessment().label == "simple"
    assert assessment(constraints=["a", "b", "c"]).score == 1
    assert assessment(subgoals=["a", "b", "c"], branch_points=1).label == "complex"
    assert assess_complexity(
        constraint_interactions=[],
        distinct_subgoals=[],
        dependency_branch_points=0,
    ).multiple_interacting_constraints.met is False


def test_ambiguity_requires_two_materially_different_interpretations():
    simple = assessment()
    assert make_task_spec("Do a small task", optional_missing_fields=["color"], complexity=simple).ambiguity == "clear"
    assert make_task_spec("Plan an event", critical_missing_fields=["date"], complexity=simple).ambiguity == "clear"
    assert make_task_spec(
        "Plan an event", critical_missing_fields=["date"],
        material_interpretations=["A short event", "A full-day event"],
        complexity=simple,
    ).ambiguity == "ambiguous"
    assert make_task_spec(
        "Plan an event", material_interpretations=["A short event"], complexity=simple,
    ).ambiguity == "clear"


def test_ambiguity_and_complexity_are_independent():
    complex_assessment = assessment(constraints=["a", "b", "c"], subgoals=["a", "b", "c"])
    spec = make_task_spec("Plan", critical_missing_fields=["audience"], material_interpretations=["A small workshop", "A large workshop"], complexity=complex_assessment)
    assert spec.ambiguity == "ambiguous"
    assert spec.complexity.label == "complex"


@pytest.mark.parametrize("complexity,critical,expected", [("simple", False, "S1"), ("simple", True, "S2"), ("complex", False, "S3"), ("complex", True, "S4")])
def test_matrix_routing(complexity, critical, expected):
    score = assessment(constraints=["a", "b", "c"], subgoals=["x", "y", "z"]) if complexity == "complex" else assessment()
    task = make_task_spec(
        "task",
        critical_missing_fields=["x"] if critical else [],
        material_interpretations=["Interpretation A", "Interpretation B"] if critical else [],
        complexity=score,
    )
    assert matrix_cell(task) == expected


def test_dependency_criterion_requires_a_real_branch_not_a_linear_chain():
    from app.core.workflow import dependency_evidence

    linear = TaskPlan(steps=[
        TaskStep(id="a", description="A"),
        TaskStep(id="b", description="B", depends_on=["a"]),
        TaskStep(id="c", description="C", depends_on=["b"]),
    ])
    branching = TaskPlan(steps=[
        TaskStep(id="a", description="A"),
        TaskStep(id="b", description="B", depends_on=["a"]),
        TaskStep(id="c", description="C", depends_on=["a"]),
    ])
    assert dependency_evidence(linear)[1] == 0
    assert dependency_evidence(branching)[1] == 1


def test_plan_rejects_missing_dependency_and_cycle():
    with pytest.raises(ValidationError):
        TaskPlan(steps=[TaskStep(id="step_1", description="A", depends_on=["step_unknown"])])
    with pytest.raises(ValidationError):
        TaskPlan(steps=[TaskStep(id="step_1", description="A", depends_on=["step_2"]), TaskStep(id="step_2", description="B", depends_on=["step_1"])])


def test_plan_is_ordered_in_valid_topological_execution_order():
    plan = TaskPlan(steps=[TaskStep(id="step_2", description="Later action", depends_on=["step_1"]), TaskStep(id="step_1", description="Prerequisite")])
    assert [step.id for step in plan.steps] == ["step_1", "step_2"]


def test_suite_has_three_scenarios_per_cell():
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    counts = {cell: sum(s["cell"] == cell for s in suite["scenarios"]) for cell in {s["cell"] for s in suite["scenarios"]}}
    assert len(suite["scenarios"]) == 12
    assert counts == {"simple_clear": 3, "simple_ambiguous": 3, "complex_clear": 3, "complex_ambiguous": 3}


def test_suite_gold_labels_match_cell():
    suite = json.loads((Path(__file__).parents[1] / "data" / "task_suite.json").read_text(encoding="utf-8"))
    for s in suite["scenarios"]:
        assert s["gold"]["complexity"] == ("complex" if s["cell"].startswith("complex") else "simple")
        assert s["gold"]["ambiguity"] == ("ambiguous" if s["cell"].endswith("ambiguous") else "clear")
        criteria = s["gold"]["criteria"]
        score = sum(criteria.values())
        assert (score >= 2) == (s["gold"]["complexity"] == "complex")
        prediction = analyze_prompt(s["initial_prompt"], s)["task_spec"].complexity
        assert prediction.label == s["gold"]["complexity"]
        assert prediction.multiple_interacting_constraints.met == criteria["interacting_constraints"]
        assert prediction.multiple_distinct_subgoals.met == criteria["distinct_subgoals"]
        assert prediction.dependency_structure.met == criteria["dependency_structure"]


def test_gemini_facts_drive_automatic_ambiguity_rubric_and_plan():
    steps = [
        TaskStep(id="step_1", description="Confirm the goal", constraint_tags=["goal"]),
        TaskStep(id="step_2", description="Prepare the schedule", constraint_tags=["timing"], depends_on=["step_1"]),
        TaskStep(id="step_3", description="Check the plan", constraint_tags=["quality"], depends_on=["step_2"]),
    ]
    facts = {
        "goals":["Plan the workshop"], "constraints":["three days", "under budget", "accessible"],
        "constraint_interactions":[["three days", "under budget"], ["under budget", "accessible"]],
        "distinct_subgoals":["venue", "agenda", "materials"],
        "proposed_steps":[step.model_dump(mode="json") for step in steps], "critical_missing_fields":["attendee count"],
        "optional_missing_fields":["preferred color"], "assumptions":["Use a moderate group size if skipped"],
        "material_interpretations":["A small workshop for fewer than 20 people","A half-day workshop for more than 50 people"],
    }
    class FakeGemini:
        name = "gemini"
        model = "test-model"
        call_history = []
        def generate(self, operation, payload):
            assert operation == "analyze"
            return facts, None

    session = create_session("Plan a workshop", InterfaceCondition.ADAPTIVE, ClarificationCondition.WITH_CLARIFICATION, provider=FakeGemini())
    assert session["matrix_cell"] == "S4"
    assert session["analysis"]["ambiguity"] == "ambiguous"
    assert session["analysis"]["complexity"]["label"] == "complex"
    assert session["view"] == "structured"
    assert session["status"] == "awaiting_clarification"
    assert session["plan"] == {"steps": [step.model_dump(mode="json") for step in steps]}


@pytest.mark.parametrize("hypothesis,expected", [("H1", {"H1"}), ("H2", {"H2"}), ("H3", {"H3"})])
def test_mock_evaluation_runner_preserves_each_hypothesis(hypothesis, expected):
    from evaluation.run_evaluation import load_suite, simulate_mock
    records = []
    simulate_mock(load_suite(), records, "mock-20261208T000000Z-abcdef01", hypotheses={hypothesis})
    assert records
    assert {record["hypothesis"] for record in records} == expected