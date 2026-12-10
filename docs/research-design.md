# Research design

## Motivation

As AI systems take on longer, multi-step tasks, the interaction model becomes important. Users may want the system to make progress independently while still being able to correct assumptions, inspect task progress, or change direction.

Adaptive-HCI investigates a mixed-initiative approach: the AI system can plan and proceed, while users retain meaningful opportunities to steer the task.

## Research question

How does an adaptive mixed-initiative interface—using goal clarification, complexity-aware task presentation, and mid-task revision—affect goal alignment, steering effort, and information presentation compared with more static or fully autonomous workflows?

## Design foundation

The design direction was informed by four selected strands of literature:

- Interactive reasoning and user oversight of intermediate task representations.
- Steerable chatbot controls and the balance between user agency and system adaptivity.
- Asynchronous interaction and intervention while agent work is ongoing.
- Bidirectional human–agent co-generation, where user actions can influence subsequent system behaviour.

The paper-by-paper discussion is in [Literature and design rationale](literature-and-design-rationale.md).

## A key distinction: ambiguity is not complexity

Ambiguity and complexity are treated as separate task properties.

- **Ambiguity:** Is information missing or unclear in a way that could materially change the result?
- **Complexity:** Does the task involve interacting constraints, multiple dependent stages, or sequential dependencies that make a structured plan useful?

This produces a 2×2 task-state matrix:

| | Clear goal | Unclear goal |
|---|---|---|
| **Simple task** | Compact presentation and direct execution. | Focused clarification, then compact execution. |
| **Complex task** | Structured plan and relevant controls. | Clarify material gaps, then structured execution. |

The matrix is a routing concept, not a fixed restriction. Users should retain the ability to ask for more or less detail and to intervene when needed.

## Mechanisms under investigation

### 1. Clarification of ambiguous goals

When a missing detail could materially change the result, the system should ask a focused question rather than silently choosing a consequential default. The intention is to clarify when needed without turning every task into a questionnaire.

### 2. Complexity-aware task presentation

Straightforward tasks should receive a compact presentation. Tasks with interacting constraints or dependent stages may benefit from structured plans and visible progress. Ambiguity and complexity should not be conflated.

### 3. Mid-task revision

Users should be able to pause at a safe step boundary and update their intent. Where affected steps can be identified reliably, the system should regenerate those steps and their downstream dependencies while preserving unaffected completed work. If mapping is uncertain, it should use a transparent full-regeneration fallback.

## Hypotheses

- **H1 — Clarification:** A focused clarification step for materially ambiguous requests can reduce downstream correction and improve initial goal alignment.
- **H2 — Complexity adaptation:** Adapting visible task structure to task complexity can reduce unnecessary interaction and information while maintaining task quality.
- **H3 — Mid-task revision:** Selective continuation after a change in intent can reduce unnecessary regeneration compared with full regeneration while maintaining task quality.

These are hypotheses to investigate, not established findings.

## Scope and implementation boundary

The reported evaluation operationalised task complexity. It did not establish a separate user-complexity model.

The interface is intended to present task plans, steps, progress, and concise action summaries. It does not need to reveal private model chain-of-thought to support user oversight.

The current evidence is from an automated, scenario-based system evaluation. It is not a human-participant HCI study and cannot establish perceived usability, cognitive load, satisfaction, trust, or real-world human performance.
