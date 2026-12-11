# Research design

## Motivation

As AI systems take on longer, multi-step tasks, the interaction model becomes important. Users may want the system to make progress independently while still being able to correct assumptions, inspect task progress, or change direction.

Adaptive-HCI investigates a mixed-initiative approach: the AI system can plan and proceed, while users retain meaningful opportunities to steer the task.

## Research question

How does an adaptive mixed-initiative interface—using goal clarification, complexity-aware task presentation, and mid-task revision—affect goal alignment, steering effort, and information presentation compared with more static or fully autonomous workflows?

The research question frames a broader human–AI interaction agenda. The initial evaluation was a system-level scenario study and did not measure human experience.

## Design foundation

The design direction was informed by five related strands of literature:

- Interactive reasoning and user oversight of intermediate task representations.
- Steerable chatbot controls and the balance between user agency and system adaptivity.
- Asynchronous interaction and the distinction between interrupting an explanation and steering the underlying task.
- Bidirectional human–agent co-generation, where user actions can influence subsequent system behaviour.
- Curated reasoning and the separation of user intent from model-generated structures, including selective regeneration.

The paper-by-paper discussion is in [Literature and design rationale](literature-and-design-rationale.md).

## A key distinction: ambiguity is not complexity

Ambiguity and complexity are treated as separate task properties.

- **Ambiguity:** Do at least two materially different plausible plans remain? Critical missing fields identify the details that distinguish those interpretations and should be clarified.
- **Complexity:** Does the task include explicit interactions between constraints, at least three distinct user-valued subgoals, or a genuine dependency branch where a step has at least two prerequisites or at least two downstream dependants? A simple linear chain does not count as dependency branching.

This produces a 2×2 task-state matrix:

| | Clear goal | Unclear goal |
|---|---|---|
| **Simple task** | Compact presentation and direct execution. | Focused clarification, then compact execution. |
| **Complex task** | Structured plan and relevant controls. | Clarify material gaps, then structured execution. |

The matrix is a routing concept, not a fixed restriction. Users should retain the ability to ask for more or less detail and to intervene when needed.

## Proposed interaction framework

The proposed framework combines three primary interaction decisions and a revision path:

1. Clarify a materially ambiguous goal rather than silently relying on consequential defaults.
2. Adapt the amount of visible task structure to task complexity.
3. Allow the user to pause at a safe step boundary and revise the task.
4. Where a change can be mapped reliably, regenerate affected steps and downstream dependants while preserving unaffected completed work. Use a transparent fallback when the mapping is uncertain.

The intended interaction flow is shown below. It is a **design proposal**, not a verified implementation architecture.

```mermaid
flowchart TD
    A[User request] --> B[Assess ambiguity and task complexity]
    B --> C{Material ambiguity?}
    C -- Yes --> D[Offer focused clarification]
    C -- No --> E[Continue with visible assumptions]
    D --> F[Set task intent]
    E --> F
    F --> G{Task complexity?}
    G -- Simple --> H[Compact task presentation]
    G -- Complex --> I[Structured plan and controls]
    H --> J[Execute and show progress]
    I --> J
    J --> K{User changes intent?}
    K -- No --> L[Complete task]
    K -- Yes --> M[Pause at a safe step boundary]
    M --> N[Map affected steps and dependencies]
    N --> O{Mapping reliable?}
    O -- Yes --> P[Selective continuation]
    O -- No --> Q[Full-regeneration fallback]
    P --> L
    Q --> L
```

## Design trade-offs

Each mechanism has a cost as well as an intended benefit:

- **Clarification** can prevent a consequential wrong assumption, but it adds an interaction before the task begins.
- **Compact presentation** can reduce visible information, but it may hide details that a user wants to inspect.
- **Structured plans** can make dependencies visible, but may introduce unnecessary detail for a straightforward task.
- **Selective continuation** may avoid repeating unaffected work, but an incorrect dependency map can preserve work that should have changed.
- **Multiple canvases** can clearly separate user intent from model-generated structure, as explored by DesignerlyLoop, but may also add navigation and context-switching effort. Adaptive-HCI explored a single task workspace as a design choice; this concern was not evaluated as a usability comparison.

These trade-offs motivate visible assumptions, user control, and a conservative fallback when the system is uncertain.

## Mechanisms under investigation

### 1. Clarification of ambiguous goals

When a missing detail could materially change the result, the system should ask a focused question rather than silently choosing a consequential default. The intention is to clarify when needed without turning every task into a questionnaire.

### 2. Complexity-aware task presentation

Straightforward tasks should receive a compact presentation. Tasks with interacting constraints or dependent stages may benefit from structured plans and visible progress. Ambiguity and complexity should not be conflated.

### 3. Mid-task revision

The proposed revision mechanism represents a task as steps with dependencies. When the user changes an instruction, it is intended to identify affected steps and their downstream dependants, preserve unaffected completed work where the mapping is reliable, and regenerate what needs to change. If mapping is uncertain, it should use a transparent fallback.

The prototype contains revision and dependency-handling code paths. However, the initial live evaluation did not demonstrate successful selective continuation: all six assigned selective-condition cases used a fallback that re-executed steps from the prior snapshot. This differs from the full-regeneration baseline, which generated a new plan.

## Hypotheses and intended comparisons

The following are the comparisons the research is designed to examine. They describe intended contrasts; they should not be read as a claim that every contrast was delivered successfully in the initial live run. In a controlled H1 condition, the assigned clarification intervention is taken from authored scenario fields to ensure treatment delivery; runtime ambiguity prediction is recorded separately and compared with the scenario reference label.

- **H1 — Clarification:** Compare a focused clarification step with starting without that clarification for the same materially ambiguous task. The intended question is whether clarification improves initial goal alignment and reduces later correction.
- **H2 — View selection:** Compare the view selected by the ambiguity/complexity policy with the reference view implied by the scenario's independently checked task label. Report view-selection accuracy and information-quantity proxies (such as displayed words, steps, and controls). Do not use plan-level goal alignment as an outcome when all views render the same plan. Whether the view improves human experience requires a participant study.
- **H3 — Mid-task revision:** Compare selective continuation with full regeneration after the same intent change at the same revision checkpoint. Both arms must use the same full-plan regeneration procedure whenever selective mapping fails. If the downstream closure covers every step, report `DEGENERATE_SELECTIVE`, not a successful selective-continuation case.

These are hypotheses to investigate, not established findings.

## Information presentation and information overload

The amount of information displayed can be measured with system-level proxies such as visible words, steps, controls, or interface elements. These measures describe the interface; they do not establish whether a person feels overloaded.

**Perceived information overload requires a human-participant measure.** No such measure was collected in the reported automated evaluation.

## Scope and implementation boundary

The current task suite is version 1.1. Its complexity rubric uses explicit interacting-constraint pairs, at least three distinct subgoals, and actual dependency branch points. A linear dependency chain alone does not satisfy the dependency criterion. The annotations are single-author reference labels and need independent review. The reported December 9 evaluation used suite version 1.0 and must not be described as testing the revised 1.1 rubric.

The reported evaluation operationalised task complexity. It did not establish a separate user-complexity model.

The interface is intended to present task plans, steps, progress, and concise action summaries. It does not need to reveal private model chain-of-thought to support user oversight.

The current evidence is from an automated, scenario-based system evaluation. It is not a human-participant HCI study and cannot establish perceived usability, cognitive load, satisfaction, trust, or real-world human performance.
