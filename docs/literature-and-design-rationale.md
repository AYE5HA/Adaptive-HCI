# Literature and design rationale

This document records the selected papers that shaped the direction of Adaptive-HCI and the design questions I took from them. The aim is not to claim that the papers propose the same system. Each addresses a different part of human–AI interaction; the project explores how those ideas might work together in a multi-step task interface.

## 1. Interactive Reasoning

**Rock Yuren Pang et al. (2025).** [Interactive Reasoning: Visualizing and Controlling Chain-of-Thought Reasoning in Large Language Models](https://arxiv.org/abs/2506.23678).

The paper presents an interaction design that organises model-generated reasoning into a hierarchy of topics that users can review and modify. Its prototype, Hippo, explores AI-assisted decision-making under uncertain trade-offs.

**Design question I took from it:** How can a user inspect an AI system's intermediate task representation and correct a direction before the final output is produced?

**Influence on Adaptive-HCI:** The project uses visible task plans, steps, and progress as points where a user can understand and steer the task. This is an interaction-level influence, not a reproduction of the paper's approach. Adaptive-HCI does not expose private model chain-of-thought.

## 2. Steerable Chatbots

**Jessica Y. Bo et al. (2026).** [Steerable Chatbots: Exploring Personalization Control Interfaces via LLM Activation Steering](https://doi.org/10.1145/3830398.3830533). UIST 2026.

The paper explores interfaces for expressing user preferences through activation steering. Its three interface designs—LEARN, SELECT, and CALIBRATE—vary across dimensions of agency (system-driven to user-led) and fluidity (static to adaptive).

**Design question I took from it:** How should an interface distribute control between the system and the user, and should that balance remain fixed or adapt?

**Influence on Adaptive-HCI:** This helped frame user control as a design dimension rather than a binary choice between full automation and manual operation. Adaptive-HCI does not implement activation steering or the paper's preference-personalisation method; the influence is in thinking about agency and adaptivity at the interface level.

## 3. AsyncVoice Agent

**Yueqian Lin et al. (2025).** [AsyncVoice Agent: Real-Time Explanation for LLM Planning and Reasoning](https://arxiv.org/abs/2510.16156). Accepted to the IEEE ASRU 2025 Demo Track.

The paper describes an asynchronous architecture that separates a streaming language-model backend from a conversational voice frontend. This enables explanation to occur while inference continues and allows the user to interrupt, query, and steer the ongoing process.

**Design question I took from it:** How can a user intervene while an AI task is still in progress, instead of having to wait until the system finishes?

**Influence on Adaptive-HCI:** This informed the idea of mid-task intervention and pause-at-boundary behaviour. Adaptive-HCI does not reproduce the paper's voice interface, narration architecture, or real-time reasoning explanations.

## 4. DuetUI

**Yuan Xu et al. (2025).** [DuetUI: A Bidirectional Context Loop for Human-Agent Co-Generation of Task-Oriented Interfaces](https://arxiv.org/abs/2509.13444).

DuetUI explores a bidirectional context loop for human–agent co-generation of task-oriented interfaces. Agent-generated interface structures and users' direct manipulation feed back into the interaction.

**Design question I took from it:** How can the interface become part of the collaboration loop, so that a user's actions can shape what the agent does next?

**Influence on Adaptive-HCI:** This supported the idea of a workspace in which user intervention changes the ongoing task, rather than treating the interface as a passive display of the model's output.

## Synthesis: from individual mechanisms to one interaction model

The four papers do not describe one unified solution:

- Interactive Reasoning foregrounds inspectability and user correction.
- Steerable Chatbots foregrounds agency and the degree of adaptivity in user controls.
- AsyncVoice Agent foregrounds intervention while the model is still working.
- DuetUI foregrounds a bidirectional loop between user actions, the interface, and agent generation.

I brought these strands together around a broader design question: **when should an AI system ask, when should it structure the task, and when should it hand control back to the user?**

That synthesis led to three mechanisms in Adaptive-HCI:

1. Clarify a materially ambiguous goal.
2. Adapt the visible task structure to task complexity.
3. Support a change in intent during execution, preserving unaffected work where dependencies can be identified reliably.

A separate design decision was to model ambiguity and complexity as different axes. A task can be simple but ambiguous, or complex but clear. That distinction produces four task states and avoids assuming that every complex task needs clarification or every ambiguous task needs a detailed plan.

## Scope of this bibliography

These four papers are the selected works named in the current project summary. They are not represented as the complete literature review. The larger literature table, detailed reading notes, and additional ideas remain in the original Notion research page and have not yet been transferred into this public repository. The summaries above describe the design relevance used in this project; consult the linked papers for their full methods, results, and limitations.
