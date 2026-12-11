"""Mock-mode analysis, one-pass clarification, and compact/structured planning."""

from uuid import uuid4
from datetime import datetime, timezone

from app.core.analysis import assess_complexity, make_task_spec
from app.core.policy import ClarificationCondition, InterfaceCondition, initial_view, matrix_cell
from app.models.domain import TaskPlan, TaskStep


def analyze_prompt(prompt: str, scenario: dict | None = None, provider=None) -> dict:
    """Return transparent deterministic task analysis for the local mock prototype."""
    text = prompt.lower()
    # These fixtures identify only material gaps for the fixed controlled scenarios.
    if provider is not None and provider.name == "gemini":
        facts, _ = provider.generate("analyze", {"user_prompt": prompt})
        proposed = TaskPlan.model_validate({"steps": facts["proposed_steps"]})
        critical = facts["critical_missing_fields"]
        optional = facts["optional_missing_fields"]
        assumptions = facts["assumptions"]
        interpretations = facts["material_interpretations"]
        constraints = facts["constraints"]
        constraint_interactions = facts["constraint_interactions"]
        subgoals = facts["distinct_subgoals"]
        goals = facts["goals"]
        proposed_steps = proposed.steps
        _, branch_points = dependency_evidence(proposed)
    elif scenario:
        critical = scenario["critical_missing_fields"]
        optional = scenario["optional_missing_fields"]
        assumptions = scenario["assumptions"]
        interpretations = scenario.get("material_interpretations", [])
        constraints = scenario["required_constraints"]
        constraint_interactions = scenario.get("constraint_interactions", [])
        subgoals = scenario["expected_plan"]["features"]
        goals = [scenario["intended_goal"]]
        proposed_steps = []
        _, branch_points = dependency_branch_evidence(scenario["expected_plan"].get("dependencies", []))
    else:
        critical = []
        if not any(cue in text for cue in ["for ", "with ", "between ", "under ", "by "]):
            if any(word in text for word in ["plan", "schedule", "organize", "design"]):
                critical = ["audience or scope", "available time or duration"]
        optional = ["preferred style"]
        assumptions = ["Use a practical default where optional preferences are not specified."]
        interpretations = (
            [f"A plan that assumes {critical[0]}.", f"A materially different plan that assumes another value for {critical[0]}."]
            if critical else []
        )
        constraints = [segment.strip() for segment in text.replace(" and ", ";").split(";") if segment.strip()]
        constraint_interactions = []
        subgoals = [w for w in ["schedule", "materials", "activities", "follow-up", "budget", "agenda"] if w in text]
        goals = [prompt.strip()]
        proposed_steps = []
        branch_points = 0
    complexity = assess_complexity(
        constraint_interactions=constraint_interactions,
        distinct_subgoals=subgoals,
        dependency_branch_points=branch_points,
    )
    spec = make_task_spec(
        prompt, goals=goals, constraints=constraints,
        constraint_interactions=constraint_interactions,
        distinct_subgoals=subgoals, proposed_steps=proposed_steps,
        critical_missing_fields=critical, optional_missing_fields=optional,
        assumptions=assumptions, material_interpretations=interpretations,
        complexity=complexity,
    )
    return {"task_spec": spec, "matrix_cell": matrix_cell(spec), "usage_records": list(getattr(provider, "call_history", [])) if provider else []}


def dependency_branch_evidence(edges: list[list[str]]) -> tuple[int, int]:
    """Return longest dependency depth and actual DAG branch points."""
    nodes = {node for edge in edges for node in edge}
    parents = {node: set() for node in nodes}
    children = {node: set() for node in nodes}
    for source, target in edges:
        parents.setdefault(target, set()).add(source)
        children.setdefault(source, set()).add(target)
        parents.setdefault(source, set())
        children.setdefault(target, set())

    def depth(node: str, visiting: set[str] | None = None) -> int:
        visiting = visiting or set()
        if node in visiting:
            return 0
        return 1 + max(
            (depth(child, visiting | {node}) for child in children.get(node, set())),
            default=0,
        )

    max_depth = max((depth(node) for node in nodes), default=0)
    branch_points = sum(
        len(parents.get(node, set())) >= 2 or len(children.get(node, set())) >= 2
        for node in nodes
    )
    return max_depth, branch_points


def dependency_evidence(plan: TaskPlan) -> tuple[int, int]:
    """Derive depth for diagnostics and true branching for the complexity rubric."""
    edges = [[parent, step.id] for step in plan.steps for parent in step.depends_on]
    return dependency_branch_evidence(edges)


def _default_clarification_field(field: str) -> dict:
    """Return field-appropriate choices; unknown fields stay free text."""
    key = field.casefold()
    if any(term in key for term in ("attendee", "guest", "volunteer", "participant", "learner", "audience")):
        options = ["1–5", "6–15", "16–30", "More than 30"]
    elif any(term in key for term in ("duration", "available time", "time horizon", "time budget")):
        options = ["30 minutes", "1 hour", "2 hours", "Half day"]
    elif any(term in key for term in ("date", "when", "time window")):
        options = ["Today", "This week", "This weekend", "Flexible"]
    elif any(term in key for term in ("subject", "topic")):
        options = ["Maths", "Writing", "Science"]
    elif "diet" in key:
        options = ["No restrictions", "Vegetarian", "Other restrictions"]
    else:
        options = []
    return {"field": field, "options": options, "custom_allowed": True}


def clarification_card(analysis: dict, scenario: dict | None = None, *, controlled_fields: list[str] | None = None) -> dict | None:
    spec = analysis["task_spec"]
    missing = controlled_fields if controlled_fields is not None else spec.critical_missing_fields
    if not missing:
        return None
    if scenario and controlled_fields is not None:
        fields = scenario.get("clarification_options") or [_default_clarification_field(field) for field in missing[:3]]
    elif scenario and scenario.get("clarification_options"):
        fields = scenario["clarification_options"]
    else:
        fields = [_default_clarification_field(field) for field in missing[:3]]
    labels = [item["field"].replace("_", " ") for item in fields[:3]]
    question = "To tailor this task, could you share " + (", and ".join(labels) if len(labels) > 1 else labels[0]) + "?"
    assumptions = scenario["assumptions"] if controlled_fields is not None and scenario else spec.assumptions
    return {
        "title": "A quick clarification",
        "question": question,
        "fields": fields[:3],
        "skip_label": "Skip and continue",
        "assumptions": assumptions,
    }


def make_plan(prompt: str, complex_task: bool, answers: dict[str, str] | None = None, provider=None, revision_tags: list[str] | None = None) -> TaskPlan:
    """Create a small deterministic plan; no step text represents private reasoning."""
    # A simple task is a direct request for its finished result. Do not expose
    # intermediate stages returned by an LLM's analysis as an approval workflow.
    if not complex_task:
        return TaskPlan(steps=[TaskStep(id="step_1", description="Prepare the requested result directly.", constraint_tags=["task_goal"])])
    if provider is not None and provider.name == "gemini":
        payload = {"user_prompt": prompt, "clarification_answers": answers or {}, "complexity": "complex" if complex_task else "simple"}
        result, _ = provider.generate("plan", payload)
        return TaskPlan.model_validate(result)
    return TaskPlan(steps=[
        TaskStep(id="step_1", description="Confirm the goal, constraints, and stated assumptions.", constraint_tags=["task_goal", "scope"]),
        TaskStep(id="step_2", description="Draft the main schedule or ordered activities.", constraint_tags=["schedule", "timing", "audience", *(revision_tags or [])], depends_on=["step_1"]),
        TaskStep(id="step_3", description="Check the draft against constraints and provide the final summary.", constraint_tags=["quality_check", "materials"], depends_on=["step_2"]),
    ])


def apply_clarification(session: dict, answers: dict[str, str], skipped: bool, provider=None) -> dict:
    """Record the single clarification interaction and create its task plan."""
    if session["status"] != "awaiting_clarification":
        raise ValueError("No clarification card is awaiting an answer")
    card = session["clarification_card"]
    allowed = {item["field"] for item in card["fields"]}
    if set(answers) - allowed:
        raise ValueError("Answer includes a field that was not on the clarification card")
    session["clarification"] = {"answers": answers, "skipped": skipped, "shown": True, "interaction_count": 1}
    session["clarification_interactions"] = 1
    session["assumptions"] = card["assumptions"] if skipped else [f"{field.replace('_', ' ')}: {value}" for field, value in answers.items()]
    old_calls = len(getattr(provider, "call_history", [])) if provider else 0
    session["plan"] = make_plan(session["prompt"], session["analysis"]["complexity"]["label"] == "complex", answers, provider, session.get("revision_tags")).model_dump(mode="json")
    if provider and hasattr(provider, "call_history"):
        session.setdefault("model_usage", []).extend(provider.call_history[old_calls:])
    session["status"] = "ready"
    return session


def create_session(prompt: str, condition: InterfaceCondition, clarification_condition: ClarificationCondition, scenario: dict | None = None, provider=None, session_id: str | None = None) -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    analysis = analyze_prompt(prompt, scenario, provider)
    # In the controlled H1 arm, the scenario's authored critical fields define
    # the intervention shown to every participant. Runtime model classifications
    # remain separately recorded in analysis and are never overwritten by gold.
    controlled_fields = scenario.get("critical_missing_fields", []) if scenario and clarification_condition == ClarificationCondition.WITH_CLARIFICATION else None
    card = clarification_card(analysis, scenario, controlled_fields=controlled_fields) if clarification_condition == ClarificationCondition.WITH_CLARIFICATION else None
    view = initial_view(analysis["task_spec"], condition)
    spec = analysis["task_spec"]
    plan = None
    if provider is not None and provider.name == "gemini" and spec.proposed_steps and spec.complexity.label == "complex":
        plan = TaskPlan(steps=spec.proposed_steps).model_dump(mode="json")
    elif card is None:
        plan = make_plan(prompt, spec.complexity.label == "complex", provider=provider, revision_tags=scenario["revision"]["changed_constraint_tags"] if scenario and scenario.get("revision") else []).model_dump(mode="json")
    return {"id": session_id or str(uuid4()), "prompt": prompt, "provider": provider.name if provider else "mock", "model": provider.model if provider else "deterministic-fixtures-v1", "model_usage": analysis["usage_records"], "generation_settings": {"temperature": 0.1, "top_p": 0.8, "max_output_tokens": 1600} if provider and provider.name == "gemini" else {"source": "deterministic fixture"}, "scenario_id": scenario["id"] if scenario else None, "revision_tags": scenario["revision"]["changed_constraint_tags"] if scenario and scenario.get("revision") else [], "interface_condition": condition.value, "clarification_condition": clarification_condition.value, "analysis": spec.model_dump(mode="json"), "matrix_cell": analysis["matrix_cell"], "clarification_card": card, "clarification": None, "clarification_interactions": 0, "corrective_turns": 0, "assumptions": spec.assumptions, "view": view, "plan": plan, "status": "awaiting_clarification" if card else "ready", "current_step_index": 0, "started_at": started_at, "completed_at": None, "results": [], "revision": None}