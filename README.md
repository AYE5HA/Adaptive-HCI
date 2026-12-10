# Adaptive-HCI

**Adaptive mixed-initiative control for AI task steering**

Adaptive-HCI investigates how an AI interface can adjust its guidance and the user's opportunities for control as task requirements and intent change. The project brings together goal clarification, complexity-aware task presentation, and mid-task revision in a multi-step task workspace.

The work is motivated by a practical interaction problem: a system should be able to make progress without requiring approval at every step, but users should be able to correct consequential assumptions, inspect task progress, and revise intent. The design treats ambiguity and complexity as separate task properties.

## Research question

How does an adaptive mixed-initiative interface—using goal clarification, complexity-aware task presentation, and mid-task revision—affect goal alignment, steering effort, and information presentation compared with more static or fully autonomous workflows?

The proposed framework is informed by [Interactive Reasoning](https://arxiv.org/abs/2506.23678), [Steerable Chatbots](https://arxiv.org/abs/2505.04260), [AsyncVoice Agent](https://arxiv.org/abs/2510.16156), [DuetUI](https://arxiv.org/abs/2509.13444), and [DesignerlyLoop](https://arxiv.org/abs/2511.15331). Their specific influence and the limits of the novelty claim are discussed in [Literature and design rationale](docs/literature-and-design-rationale.md).

## What the prototype explores

| Mechanism | Intended role |
|---|---|
| Goal clarification | Ask about materially missing information rather than silently selecting consequential defaults. |
| Complexity-aware presentation | Use a compact view for straightforward tasks and a structured view for tasks with interacting constraints or dependencies. |
| Mid-task revision | Pause at a step boundary and map a changed instruction to affected steps. |
| Selective continuation | Preserve unaffected work when the mapping is reliable. |
| Conservative fallback | Use full-regeneration fallback when the mapping is uncertain. |

The interface presents task plans, steps, assumptions, and progress summaries. It does not expose private model chain-of-thought. The proposed interaction flow and design trade-offs are documented in [Research design](docs/research-design.md).

## Initial evaluation

The primary live Gemini run completed 60 automated trial records using one application version. It exposed delivery and implementation gaps: clarification appeared in 4/6 intended cases; runtime complexity differed from authored labels in 3/12 scenarios and ambiguity was missed in 2/12; selective continuation succeeded in 0/6 assigned cases. The H3 fallback re-executed steps from a previous snapshot and was not equivalent to the full-regeneration baseline.

These are diagnostic system findings, not participant findings. There were no human participants; the quality scores were produced by the same configured Gemini model, and information-quantity measures are not perceived cognitive load. The earlier mixed-version Gemini run and mock fixture run are preserved separately and are not pooled. See [Evaluation and results](docs/evaluation.md).

## Repository layout

```text
app/                     FastAPI application, API, models, core workflow, providers, UI
data/                    Original synthetic task suite and scripted fixture responses
docs/                    Literature, research design, architecture, dataset card, evaluation
evaluation/              Metric functions, runner, and curated public result summaries
tests/                   Application and evaluation tests
```

Evaluation outputs generated locally are written to `evaluation/outputs/` and ignored by Git. Condition keys, allocation files, condition-labelled raw trial records, provider-call logs, and the local SQLite database are intentionally not published. The public completed-run folder includes a condition-blinded manual-review packet with blank scoring fields.

## Run locally

Python 3.11 or later is recommended.

```bash
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload
```

The default provider is `mock`, which is deterministic and explicitly simulated. To use Gemini, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`. Keep `.env` private; do not commit API keys.

The task assistant is available at `http://127.0.0.1:8000/`; the controlled research console is at `http://127.0.0.1:8000/research`.

Run the test suite with:

```bash
python -m pytest -q
```

Run the deterministic fixture evaluation with:

```bash
python -m evaluation.run_evaluation --mock
```

## Reproducibility note

The source package was assembled from the project files supplied for this repository. A few missing support modules (typed domain models, evaluation metrics/runner, package initializers, stylesheet, and environment example) were reconstructed to make the submitted modules coherent and testable. The included suite passes **66 tests**, but this repository is not a byte-for-byte snapshot of the application build used for the December 9 live Gemini runs. The recorded run outputs remain attached to their stated application versions; the reconstructed runner should not be used to claim exact reproduction of those runs.

## Project status

The project is paused after the initial automated evaluation. The evidence identifies work needed on clarification delivery, runtime classification, and revision mapping before meaningful hypothesis comparisons can be made. Human-participant evaluation would be required before making claims about usability, perceived overload, or human performance.