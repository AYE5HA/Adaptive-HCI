# Literature and design rationale

This document records the selected papers that shaped the direction of Adaptive-HCI and the design questions I took from them. These papers do not propose the same system. Each addresses a different part of human–AI interaction; the design work explored how those ideas might inform one multi-step task interface.

## 1. Interactive Reasoning

**Rock Yuren Pang et al. (2025).** [Interactive Reasoning: Visualizing and Controlling Chain-of-Thought Reasoning in Large Language Models](https://arxiv.org/abs/2506.23678).

The paper presents an interaction design that organises model-generated reasoning into a hierarchy of topics that users can review and modify. Its prototype, Hippo, explores AI-assisted decision-making under uncertain trade-offs.

**Design question I took from it:** How can a user inspect an AI system's intermediate task representation and correct a direction before the final output is produced?

**Influence on Adaptive-HCI:** This motivated the use of visible task plans, steps, and progress as points where a user can understand and steer a task. This is an interaction-level influence, not a reproduction of the paper's approach. Adaptive-HCI presents task-level summaries and does not expose private model chain-of-thought.

## 2. Steerable Chatbots

**Jessica Y. Bo et al. (2026).** [Steerable Chatbots: Exploring Personalization Control Interfaces via LLM Activation Steering](https://doi.org/10.1145/3830398.3830533). UIST 2026.

The paper explores interfaces for expressing user preferences through activation steering. Its three interface designs—LEARN, SELECT, and CALIBRATE—vary across dimensions of agency (system-driven to user-led) and fluidity (static to adaptive).

**Design question I took from it:** How should an interface distribute control between the system and the user, and should that balance remain fixed or adapt?

**Influence on Adaptive-HCI:** This helped frame user control as a design dimension rather than a binary choice between full automation and manual operation. Adaptive-HCI does not implement activation steering or the paper's preference-personalisation method; the influence is in thinking about agency and adaptivity at the interface level.

## 3. AsyncVoice Agent

**Yueqian Lin et al. (2025).** [AsyncVoice Agent: Real-Time Explanation for LLM Planning and Reasoning](https://arxiv.org/abs/2510.16156). Accepted to the IEEE ASRU 2025 Demo Track.

The paper describes an asynchronous architecture that separates a streaming reasoning backend from a conversational voice frontend. The voice interface supports real-time explanation and interruption of the spoken interaction. The authors identify propagation of user feedback to upstream MCP servers as future work; the backend reasoning flow is therefore not yet bidirectionally steered by those interruptions.

**Design question I took from it:** How can a user interrupt an ongoing explanation, and how is that different from changing the underlying task or plan?

**Influence on Adaptive-HCI:** This distinction helped separate interruption of an explanation from revision of the task itself. Adaptive-HCI explores pause-at-boundary and intent-revision behaviour at the task-workflow level; it does not reproduce the paper's voice interface, narration architecture, or live reasoning explanation.

## 4. DuetUI

**Yuan Xu et al. (2025).** [DuetUI: A Bidirectional Context Loop for Human-Agent Co-Generation of Task-Oriented Interfaces](https://arxiv.org/abs/2509.13444).

DuetUI explores a bidirectional context loop for human–agent co-generation of task-oriented interfaces. The agent scaffolds an interface by decomposing a task, while the user's direct manipulation provides context that can steer subsequent generation.

**Design question I took from it:** How can the interface become part of the collaboration loop, so that a user's actions can shape what the agent does next?

**Influence on Adaptive-HCI:** This supported the idea of a workspace in which user intervention can change the ongoing task, rather than treating the interface as a passive display of generated output.

## 5. DesignerlyLoop

**Anqi Wang, Zhengyi Li, Xin Tong, and Pan Hui (2025; revised 2026).** [DesignerlyLoop: Forming Design Intent through Curated Reasoning for Human-LLM Alignment](https://arxiv.org/abs/2511.15331).

DesignerlyLoop explores curated reasoning for design-intent formation. Its two-canvas interaction separates design intent from model-generated reasoning structures and supports inspection, reorganisation, and selective regeneration. The paper is a particularly important comparison for Adaptive-HCI because selective regeneration and structured user control are already present in this related work.

**Design question I took from it:** How can users keep their own intent distinct from generated structure while still being able to inspect, reorganise, and selectively regenerate parts of the model's work?

**Influence on Adaptive-HCI:** DesignerlyLoop shaped the thinking around the two-canvas interface, user effort, and selective regeneration. The two-canvas arrangement makes the distinction between design intent and model reasoning explicit. My design concern was whether maintaining and navigating two connected canvases could add effort or context switching during ordinary task work. I therefore explored bringing the relevant controls into a single task workspace while keeping user intent, task steps, and system progress distinguishable. This is a design rationale, not a measured finding that one layout is more usable than the other.

DesignerlyLoop also establishes that inspection, reorganisation, and selective regeneration are not mechanisms that Adaptive-HCI can claim as new in themselves. The project needs to position its contribution more narrowly around the use of ambiguity and task complexity to determine initial interaction support, and the research questions raised by combining this with step-level revision.

## Synthesis: from related work to the proposed framework

The selected papers address different but overlapping concerns:

- **Interactive Reasoning:** inspectability and user correction of intermediate reasoning structures.
- **Steerable Chatbots:** user agency and the adaptivity of control interfaces.
- **AsyncVoice Agent:** interruption of an ongoing explanation, while leaving upstream reasoning feedback propagation as future work.
- **DuetUI:** bidirectional interaction between user actions, interface structure, and agent generation.
- **DesignerlyLoop:** keeping user design intent distinct from generated reasoning, with inspection, reorganisation, and selective regeneration across two canvases.

Together, these works led to a broader design question: **when should an AI system ask, when should it structure the task, and when should it hand control back to the user?**

The proposed Adaptive-HCI framework explores three connected decisions:

1. Clarify a materially ambiguous goal.
2. Adapt the visible task structure to task complexity.
3. Support a change in intent during execution, preserving unaffected work where dependencies can be identified reliably.

A separate design decision was to model ambiguity and complexity as different axes. A task can be simple but ambiguous, or complex but clear. That distinction produces four task states and avoids assuming that every complex task needs clarification or every ambiguous task needs a detailed plan.

The single-workspace direction is not claimed as a novel interface paradigm. It is the design choice explored in this prototype, motivated by the desire to expose the relevant task controls without requiring the user to manage two separate canvases.

## Scope of this bibliography

These five papers are the selected works currently documented in this repository. They are not the complete literature review. The larger literature table, detailed reading notes, and additional ideas remain in the original Notion research page and have not yet been transferred here. The summaries above describe the design relevance used in this project; consult the linked papers for their full methods, results, and limitations.
