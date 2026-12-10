# Adaptive-HCI: Adaptive Mixed-Initiative Control for AI Task Steering

Adaptive-HCI investigates how an AI interface can adjust the guidance and control it provides as task requirements and user intent change.

The project began with a broader question about the balance between automation and manual steering. It developed into a proposed interaction framework combining goal clarification, complexity-aware task presentation, and mid-task revision. An initial research prototype and automated, scenario-based evaluation were subsequently reported.

## Research question and scope

**How does an adaptive mixed-initiative interface—using goal clarification, complexity-aware task presentation, and mid-task revision—affect goal alignment, steering effort, and information presentation compared with more static or fully autonomous workflows?**

The broader question concerns human–AI interaction. The initial evaluation addressed a narrower system-level question: **whether the intended interaction mechanisms were delivered in the authored scenarios.** It does not establish human usability, perceived cognitive load, or the effectiveness of the proposed design.

See [Research design](docs/research-design.md) for the design decisions and hypotheses, and the [Evaluation report](docs/evaluation-report.md) for the reported run and its limitations.

**Current status:** Paused after the initial automated evaluation. The run exposed implementation and treatment-fidelity gaps; subsequent changes were started but were not fully verified.

## Research context

The design draws on related work in interactive reasoning, steerable chatbot controls, asynchronous agent interaction, human–agent co-generation, and curated reasoning for design-intent formation:

- **[Interactive Reasoning](https://arxiv.org/abs/2506.23678)** explores how users can inspect and modify structured representations of model reasoning. It motivated the question of how users might inspect and correct intermediate task information.
- **[Steerable Chatbots](https://arxiv.org/abs/2505.04260)** explores personalization controls that vary in user agency and adaptivity. It informed the broader question of how control can be distributed between the user and the system.
- **[AsyncVoice Agent](https://arxiv.org/abs/2510.16156)** separates an ongoing reasoning backend from a conversational voice interface. It supports interruption of the spoken explanation; propagation of user feedback to upstream reasoning servers is described as future work. This distinction helped separate interrupting an explanation from revising the task itself.
- **[DuetUI](https://arxiv.org/abs/2509.13444)** investigates human–agent co-generation through a bidirectional interaction loop. It informed the idea of treating the interface as part of an ongoing collaboration, rather than only as a display of generated output.
- **[DesignerlyLoop](https://arxiv.org/abs/2511.15331)** explores curated reasoning through two connected canvases for design intent and model reasoning, including inspection, reorganisation, and selective regeneration. It is a close point of comparison for the project's thinking about structured control and selective revision.

These works address related aspects of human–AI interaction; they do not establish the novelty of this project. The paper-by-paper discussion and design implications are in [Literature and design rationale](docs/literature-and-design-rationale.md).

## Proposed interaction framework

The proposed framework combines several mechanisms in one task workspace:

| Mechanism | Intended role |
|---|---|
| **Goal clarification** | Identify materially unclear intent and offer a focused clarification before proceeding. |
| **Complexity-aware presentation** | Adjust the amount of visible task structure and steering controls according to the task. |
| **Mid-task revision** | Let the user pause at a step boundary and update their intent. |
| **Selective continuation** | Preserve unaffected work and regenerate affected steps when their dependencies can be identified reliably. |
| **Full-regeneration fallback** | Regenerate more broadly when the effect of a change cannot be mapped with sufficient confidence. |

The intended interaction sits between fully autonomous execution and continuous manual steering. The system can progress without requiring approval at every step, while the user retains opportunities to inspect and intervene.

The interface is intended to present **task plans, steps, and progress summaries**. It does not claim to expose a model's private chain-of-thought.

### Ambiguity and complexity

A central design decision is to treat ambiguity and complexity as separate dimensions. A simple request can be unclear, while a complex task can be well specified.

| | Clear goal | Unclear goal |
|---|---|---|
| **Simple task** | Start with a compact view. | Offer clarification, then use a compact view. |
| **Complex task** | Show a structured plan and controls. | Clarify important gaps, then show a structured plan and controls. |

The matrix describes an initial interaction strategy, not a restriction on the user. The user should still be able to request more or less detail and intervene when needed.

Each mechanism also introduces a trade-off. Clarification can prevent incorrect assumptions but adds an interaction before execution. A compact view can reduce visible information but may hide detail a user wants to inspect. Selective continuation can avoid repeating unaffected work, but an incorrect dependency map can preserve work that should have changed. These trade-offs motivate visible assumptions, user control, and a conservative fallback when the system is uncertain.

The current research direction focuses on **task complexity**. It does not establish a separate model of user complexity.

### Proposed interaction flow

The diagram below describes the intended design logic. It is a **proposed interaction flow**, not a verified system architecture or a claim that every path worked in the initial evaluation.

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

### Selective continuation

The proposed revision mechanism represents a task as steps with explicit dependencies. When the user changes an instruction, the mechanism is **intended** to identify affected steps and their downstream dependants, then preserve unaffected completed work where the mapping is reliable.

For example, if the budget in a travel plan changes, a budget-dependent flight selection may need revision while an independently specified travel date may remain unchanged. Whether a step can actually be preserved depends on the task and its dependencies.

The prototype includes revision and dependency-handling code paths, but the initial live evaluation did not demonstrate successful selective continuation: **0 of 6** assigned cases completed selectively. All six selective-condition cases used a fallback that re-executed steps from the prior snapshot. This differed from the full-regeneration baseline, which generated a new plan and executed it. The two procedures are not equivalent.

## Novelty boundary

The individual ideas in Adaptive-HCI are informed by existing research on interactive reasoning, personalization controls, explanations during ongoing agent work, human–agent collaboration, and curated reasoning for design-intent formation. DesignerlyLoop is a particularly close point of comparison: it already explores inspection, reorganisation, and selective regeneration of reasoning structures. Hippo and DuetUI also overlap with aspects of inspectability and user steering.

The intended contribution is therefore not the invention of these individual mechanisms or the claim that combining them is automatically novel. It is the particular design synthesis explored here: using ambiguity and task complexity as separate signals for choosing the initial level of support, while considering how users can revise a multi-step task without unnecessarily discarding unaffected work.

A further design consideration came from DesignerlyLoop's two-canvas approach. Separate spaces can make the distinction between user intent and model-generated structure explicit, but I was concerned that maintaining and navigating two canvases could add interaction effort. I therefore explored these controls within a single task workspace. This is a design concern and rationale, not a measured usability finding.

The current project does **not** establish that this synthesis is novel or that it improves human interaction outcomes. A stronger novelty claim would require a fuller comparison with related work. Claims about effectiveness would require an appropriate evaluation.

## Hypotheses and initial evaluation

The project is organised around three hypothesis areas:

- **H1 — Clarification:** Whether focused clarification improves goal alignment and reduces later correction when the initial request is ambiguous.
- **H2 — Complexity adaptation:** Whether adapting visible task structure reduces unnecessary interaction and information while maintaining task quality.
- **H3 — Mid-task revision:** Whether selective continuation reduces unnecessary regeneration while maintaining task quality after an intent change.

An initial automated evaluation was reported as completing **60 trial records** using live Gemini calls.

| Mechanism | Initial observation |
|---|---|
| **H1 — Clarification** | The clarification card appeared in **4 of 6** intended cases. |
| **H2 — Routing** | Runtime complexity differed from authored labels in **3 of 12** scenarios; ambiguity was missed in **2 of 12**. |
| **H3 — Selective continuation** | **0 of 6** assigned cases completed selectively. All used a fallback that re-executed steps from the prior snapshot; the baseline generated a new plan. |

The repository's evaluation tests encode 60 planned trial records: 12 for H1, 36 for H2, and 12 for H3. The scenario suite contains 12 scenarios, with three scenarios in each ambiguity/complexity cell. The H2 tests include adaptive, static-compact, and static-structured presentation conditions. The exact live-run allocation and per-condition completion should still be checked against the original evaluation runner and raw records. Authored scenario labels are reference expectations, not independently established ground truth.

**Hypothesis status:** The initial run is diagnostic and does not establish whether H1, H2, or H3 is supported or disproved. The intended interactions must be delivered reliably, and the comparison procedures must be aligned, before their effects can be meaningfully evaluated.

The amount of information shown can be recorded using system-level proxies such as displayed words, steps, or controls. Whether a person experiences information overload requires a human-participant measure; that was not assessed in the reported run. No human participants were involved, so the evaluation does not establish usability, satisfaction, trust, perceived cognitive load, or human task performance.

## Repository scope

This repository is a **research and evaluation summary**, not a complete reproducible software release.

- [Literature and design rationale](docs/literature-and-design-rationale.md) — related work and design rationale.
- [Research design](docs/research-design.md) — research question, interaction framework, and hypotheses.
- [Evaluation report](docs/evaluation-report.md) — reported evaluation, findings, interpretation, and limitations.

The application source code and raw trial/provider-call records remain in the original project workspace and are not included here. The findings have not been independently re-analysed from raw files in this repository.
