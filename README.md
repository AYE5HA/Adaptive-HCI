# Adaptive-HCI
### Exploring adaptive control in human–AI task steering

**How can an AI interface make progress independently while giving users meaningful control when they need it?**

Adaptive-HCI explores this question through a mixed-initiative workspace for multi-step tasks. The project brings together three interaction mechanisms: clarifying unclear goals, adapting visible task detail to task complexity, and allowing users to change direction while a task is in progress.

I developed the interaction design and research prototype, then examined its behaviour through an initial automated evaluation.

**Status:** Paused after the initial evaluation. The run exposed implementation and treatment-fidelity gaps; subsequent changes were started but were not fully verified.

## The problem

When people use AI for multi-step tasks, they may not know exactly what they want at the beginning. Their goals can become clearer—or change—while the system is working.

Two interaction patterns can make this difficult:

- **Full automation:** the system moves forward, but the user may only notice an incorrect assumption after the work is complete.
- **Continuous manual steering:** the user retains control, but inspecting and guiding every step can become unnecessary work.

The challenge is not simply to give users more control. It is to make the right kind of control available at the right time, without making every task feel complicated.

## From literature to design

I explored research on interactive reasoning, steerable chatbot controls, explanations during ongoing agent work, and human–agent co-generation of task interfaces. These papers approach different parts of the interaction problem:

| Paper | What it investigates | How it informed this project |
|---|---|---|
| [Interactive Reasoning: Visualizing and Controlling Chain-of-Thought Reasoning in Large Language Models](https://arxiv.org/abs/2506.23678) (Pang et al., 2025) | Organising model reasoning into an interactive structure that users can inspect and modify. | Motivated inspectable task structure and opportunities for user correction. Adaptive-HCI presents plans, steps, and progress summaries; it does not expose private model chain-of-thought. |
| [Steerable Chatbots: Exploring Personalization Control Interfaces via LLM Activation Steering](https://doi.org/10.1145/3830398.3830533) (Bo et al., UIST 2026) | Personalisation controls that explore different balances of user agency and system adaptivity. | Helped frame control as something that can vary between system-led and user-led interaction, rather than a fixed choice between automation and manual control. The project does not implement activation steering. |
| [AsyncVoice Agent: Real-Time Explanation for LLM Planning and Reasoning](https://arxiv.org/abs/2510.16156) (Lin et al., 2025) | An asynchronous agent interface that supports ongoing explanation, interruption, and user steering while inference continues. | Informed the importance of intervention during ongoing work, rather than limiting user correction to the beginning or end of a task. |
| [DuetUI: A Bidirectional Context Loop for Human-Agent Co-Generation of Task-Oriented Interfaces](https://arxiv.org/abs/2509.13444) (Xu et al., 2025) | A bidirectional interaction in which agent-generated interfaces and users' direct manipulation inform one another. | Informed the idea of treating the interface as an active part of the collaboration loop, where user input can redirect the agent as the task evolves. |

**The design direction emerged from the connection between these ideas:** inspectability, adjustable agency, interruption, and bidirectional interaction are related, but they are not the same mechanism. Adaptive-HCI brings them into one task workflow and asks when each kind of support should be available.

A further design decision was to distinguish **ambiguity from complexity**. A request can be simple but unclear, or complex but sufficiently specified. That distinction led to the two-axis task-state matrix below. The papers informed the interaction direction; the matrix and the combination of mechanisms are the design synthesis explored in this project.

For the paper-by-paper design rationale, see [Literature and design rationale](docs/literature-and-design-rationale.md).

## A key distinction: ambiguity is not complexity

| | Clear goal | Unclear goal |
|---|---|---|
| **Simple task** | Begin with a compact view. | Offer focused clarification, then use a compact view. |
| **Complex task** | Show a structured plan and relevant controls. | Clarify material gaps, then show a structured plan and relevant controls. |

This matrix is a starting point, not a restriction. Users should still be able to request more or less detail or intervene when they need to.

## The proposed interaction

1. **Clarify when an assumption matters.** If an important part of the goal is unclear, offer a focused clarification rather than turning every request into a questionnaire.
2. **Match visible detail to the task.** Use a compact presentation for straightforward tasks and a structured plan for tasks with more constraints or dependencies.
3. **Allow changes without necessarily starting over.** Let the user pause at a safe step boundary and update their intent. Identify affected steps and dependencies, preserve unaffected work when that mapping is reliable, and regenerate what needs to change. If mapping is uncertain, use a transparent full-regeneration fallback.

The interface presents **task plans, steps, and progress summaries**. It does not claim to expose a model's private chain-of-thought.

## Research question

How does an adaptive mixed-initiative interface—using goal clarification, complexity-aware task presentation, and mid-task revision—affect goal alignment, steering effort, and information presentation compared with more static or fully autonomous workflows?

The project examines three hypotheses:

- **H1 — Clarification:** Focused clarification can improve goal alignment and reduce later corrections when the initial request is ambiguous.
- **H2 — Complexity adaptation:** Adapting visible task structure to complexity can reduce unnecessary interaction and information while maintaining task quality.
- **H3 — Mid-task revision:** Selective continuation can reduce unnecessary regeneration after an intent change while maintaining task quality.

These are hypotheses to investigate, not established findings. The current evaluation operationalised task complexity; it did not establish a separate user-complexity model.

## Initial automated evaluation

An initial scenario-based evaluation was reported as completing **60 trial cells** using live Gemini calls.

| Mechanism | Reported observation |
|---|---|
| **H1 — Clarification** | The card appeared in **4 of 6** intended clarification cases. |
| **H2 — Routing** | Runtime complexity differed from authored scenario labels in **3 of 12** scenarios; ambiguity was missed in **2 of 12**. |
| **H3 — Selective continuation** | **0 of 6** assigned cases completed selectively; all fell back to full regeneration. |

The H3 fallback also used a different procedure from the full-regeneration baseline. The original run therefore cannot support a valid comparison between selective and full regeneration.

These findings are diagnostic. They do **not** show that the hypotheses are supported or disproved. They show that the intended interactions were not delivered reliably enough for their effects to be compared meaningfully. Authored scenario labels are reference expectations, not independently established ground truth.

The available summary does not fully explain how the reported H1, H2, and H3 subsets relate to all 60 trial cells. See the [evaluation report](docs/evaluation-report.md) for the recorded details and limits.

## What the evaluation clarified

The initial evaluation made the gap between an interaction idea and a testable implementation concrete:

- A clarification mechanism can only be evaluated when it appears in the cases it is intended to address.
- A complexity rubric depends on the quality of the evidence extracted from a task, not just on a consistent scoring rule.
- Selective continuation requires reliable mapping between a changed constraint and the steps that depend on it.
- A fair comparison requires the fallback and baseline procedures to be defined consistently.

For me, these are also design lessons: the interaction logic, implementation, and evaluation protocol have to agree with one another.

## Repository contents and scope

- [Literature and design rationale](docs/literature-and-design-rationale.md) — selected papers and how they informed the design.
- [Research design](docs/research-design.md) — research question, design principles, task-state matrix, and hypotheses.
- [Evaluation report](docs/evaluation-report.md) — initial run, reported observations, interpretation, and limitations.

**This repository is currently a research and evaluation summary, not a complete reproducible software release.** The application source code and raw trial/provider-call records remain in the original project workspace and are not included here. The findings are summarised from the available project records; they have not been independently re-analysed from raw files in this repository.

No human-participant study was conducted in the reported evaluation. The results therefore do not establish human usability, satisfaction, trust, perceived cognitive load, or human task performance.
