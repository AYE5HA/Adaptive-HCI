# Adaptive-HCI

**A research prototype for adaptive mixed-initiative interaction in multi-step AI tasks.**

How should an AI agent decide when to ask, how much task structure to show, and when to return control to a user? Adaptive-HCI explores these decisions through a task workspace that responds to ambiguity and complexity while preserving opportunities for user-directed revision.

The design treats **ambiguity** and **complexity** as separate task properties. A task can be simple but ambiguous, or complex but clear.

![Adaptive-HCI task workspace showing task progress, assumptions, and pause-and-revise controls](docs/images/task-assistant.png)

## Research question

How does an adaptive mixed-initiative interface—using goal clarification, complexity-aware task presentation, and mid-task revision—affect goal alignment, steering effort, and information presentation compared with more static or fully autonomous workflows?

The design is informed by [Interactive Reasoning](https://arxiv.org/abs/2506.23678), [Steerable Chatbots](https://arxiv.org/abs/2505.04260), [AsyncVoice Agent](https://doi.org/10.1109/ASRU65441.2025.11434747), [DuetUI](https://arxiv.org/abs/2509.13444), and [DesignerlyLoop](https://doi.org/10.1145/3800645.3812885). Their relevance and the boundaries of the project's contribution are discussed in [Literature and design rationale](docs/literature-and-design-rationale.md).

## Prototype

| Mechanism | Design intent |
|---|---|
| Goal clarification | Ask about missing information when different plausible interpretations would materially change the task. |
| Complexity-aware presentation | Use a compact view for straightforward tasks and a structured view when constraints or dependencies warrant it. |
| Mid-task revision | Let users revise intent at a step boundary and map the change to affected work. |
| Selective continuation and fallback | Preserve unaffected work when the mapping is reliable; use full regeneration when it is not. |

The workspace surfaces task plans, assumptions, steps, and progress summaries. It presents action and result summaries rather than private model chain-of-thought.

## Initial system evaluation

An initial live Gemini evaluation completed **60 automated trial records** across 12 authored synthetic scenarios. It involved no human participants.

The diagnostic findings shaped the subsequent design and implementation work:

- The clarification card appeared in **4 of 6** intended cases.
- Selective continuation succeeded in **0 of 6** assigned cases; the historical path fell back to re-executing work from the prior snapshot.
- The original H2 goal-alignment comparison was not a valid measure of view effectiveness because all three interface conditions rendered the same plan.

The source and evaluation logic were subsequently revised. The historical run used application version `adaptivehci-5e48fd87e5a53ad2` and task-suite version 1.0; the current suite is version 1.1. The revised source has not been evaluated in a new live run. Historical rubric scores were produced by the same configured Gemini model used for generation, not by independent human reviewers.

See [Evaluation and results](docs/evaluation.md) and [Reproducibility](docs/reproducibility.md) for the source boundary, metrics, and interpretation.

## Implementation

Python 3.11 · FastAPI · Pydantic · SQLite · optional Gemini API integration.

The default provider is deterministic mock mode. Gemini runs only when explicitly configured on the server.

## Run locally

```bash
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload
```

Open the task assistant at `http://127.0.0.1:8000/` and the controlled research console at `http://127.0.0.1:8000/research`. For Gemini, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in the private `.env` file. Do not commit API keys.

Run tests with:

```bash
python -m pytest -q
```

## Documentation

[Research design](docs/research-design.md) · [Architecture](docs/ARCHITECTURE.md) · [Literature and design rationale](docs/literature-and-design-rationale.md) · [Dataset card](docs/DATASET_CARD.md) · [Evaluation](docs/evaluation.md) · [Reproducibility](docs/reproducibility.md)

Historical results come from an earlier application build; see [Reproducibility](docs/reproducibility.md).
