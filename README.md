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

The primary live Gemini run completed 60 automated trial records, but its historical results are not reproducible from this later reconstructed source package. The report recorded clarification in 4/6 intended cases and selective continuation in 0/6; the H3 fallback differed from the full-regeneration baseline.

The H2 goal-alignment averages came from one shared plan rendered in three views, so they are not a valid measure of view effectiveness. H2 is reframed here as view-selection accuracy against reference labels, alongside information-quantity proxies. The repository's mock H2 runner is explicitly a gold-label fixture, not a classifier evaluation.

These remain diagnostic system findings, not participant findings. The historical score generator used the same configured Gemini model for generation and judging. See [Evaluation and results](docs/evaluation.md) and [Reproducibility](docs/reproducibility.md).

## Repository layout

```text
app/                     FastAPI application, API, models, core workflow, providers, UI
data/                    Original synthetic task suite and scripted fixture responses
docs/                    Literature, research design, architecture, dataset card, evaluation
evaluation/              Metric functions, runner, and curated public result summaries
tests/                   Application and evaluation tests
```

Evaluation outputs generated locally are written to `evaluation/outputs/` and ignored by Git. Condition keys, allocation files, condition-labelled raw trial records, provider-call logs, and the local SQLite database are intentionally not published. The public completed-run folder includes a condition-blinded manual-review packet with blank scoring fields.

## Interface preview

![Task assistant prototype UI, captured 8 December 2026](docs/images/task-assistant.jpg)

This is an illustrative capture of the prototype interface, not a screenshot of the December 9 evaluated build.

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

The source package was assembled from the project files supplied for this repository. A few missing support modules (typed domain models, evaluation metrics/runner, package initializers, stylesheet, and environment example) were reconstructed to make the submitted modules coherent and testable. The December 9 source build cannot be reconstructed byte-for-byte from the supplied material. The historical identifier `adaptivehci-5e48fd87e5a53ad2` is retained from its manifest; the hash algorithm that produced it was not recorded. Future runs write an explicit `APP_VERSION` supplied as a Git commit SHA. See [Reproducibility](docs/reproducibility.md). The task suite has since advanced to version 1.1; the old evaluation used version 1.0 and is kept separate.

## Project status

The project is paused after the initial automated evaluation. Current code changes address revision mapping, the complexity rubric, clarification interpretation, blocking provider calls, and export access. They have not yet been evaluated in a new live run. Human-participant evaluation remains necessary for claims about usability, perceived overload, or human performance.

**Licensing:** No license file is included. The repository owner should choose a license before granting reuse rights.