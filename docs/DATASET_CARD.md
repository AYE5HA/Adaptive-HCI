# Project task suite card

## Provenance and purpose

`data/task_suite.json` contains 12 original synthetic scenarios authored for this prototype. It is a controlled scenario suite, not a recognised public benchmark or externally validated dataset. Scenarios use bounded planning/decision tasks and do not need live facts, private data, professional advice, or external services.

## Composition

There are three scenarios in each independent ambiguity/complexity cell:

- Simple + clear: a break order, a desk-lunch suggestion, and one reading slot.
- Simple + ambiguous: a small gathering, a short study plan, and dinner with unknown dietary restrictions.
- Complex + clear: a half-day workshop, a study week, and a prototype sprint.
- Complex + ambiguous: a community event, a learning program, and a volunteer orientation.

Critical fields are outcome-defining. Optional missing fields have visible safe assumptions and do not trigger clarification. Gold complexity labels include the three binary rubric values; runtime predictions are computed separately from task facts. Required constraints are scored as a checklist where possible. Timing tasks additionally use bounded arithmetic checks. Unknown or qualitative aspects require manual review.

## Limitations and bias

The suite is small, English-only, synthetic, and biased toward planning tasks that can be expressed as schedules, lists, or constraint sets. It does not represent broad everyday use, varied accessibility needs, cultures, or domains. Gold labels are author judgments rather than independently validated annotations. Automated fixture runs do not count as user evidence.

## Adding a scenario

Add an object to `scenarios` using the existing schema: stable ID/title/domain/cell, initial prompt, gold ambiguity rationale and complexity criteria, independently stated intended goal, required constraints, scoring rubric, critical and optional omissions, assumptions, clarification options, expected plan features/dependencies, a revision fixture for suitable complex scenarios, and a cell rationale. Keep three scenarios per cell for the original balanced suite. Update tests if a schema or suite count changes. Never use the gold label to overwrite the runtime classifier output.


## Associated scripted responses

`data/scripted_clarification_responses.json` contains fixed answers for automated H1 clarification fixtures. These are authored test inputs, not observed participant responses. They should not be reported as evidence of user preferences or behaviour.