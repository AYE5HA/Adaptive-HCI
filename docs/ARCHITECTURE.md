# Architecture

## Components

- `app/main.py`: FastAPI app, health route, participant-facing `/` page, controlled `/research` page, and static assets.
- `app/api/routes.py`: participant session creation with fixed adaptive defaults and background step progression; research-only controlled session creation; one-pass clarification, timestamped interaction-event capture, manual interface overrides, safe-boundary pause/resume, revision, scenario listing, evaluation runs, and safe exports.
- `app/models/domain.py`: typed task, complexity, plan, step, and revision models with dependency validation.
- `app/core/analysis.py`: ambiguity from at least two materially different interpretations; complexity from explicit interaction pairs, distinct subgoals, and genuine dependency branch points.
- `app/core/policy.py`: S1–S4 routing and adaptive/static initial view selection.
- `app/core/workflow.py`: provider-backed task analysis, deterministic fixture analysis/plans, simple-task direct plans, and one-pass clarification behaviour.
- `app/core/revision.py`: shared revision mapping, transitive downstream closure, fallback only when no valid direct mapping remains, degenerate-selective marking, and exact unaffected-step preservation.
- `app/services/revision_service.py`: revision interpretation, selective execution, and the shared full-regeneration path used by explicit baseline and mapping fallback.
- `app/services/llm/`: common provider protocol, deterministic mock fixtures, and optional server-only `google-genai` Gemini adapter.
- `app/persistence/store.py`: additive versioned SQLite schema for sessions, timestamped events, run/trial checkpoints, provider-call ledger, blinded-review scores, and evaluation rows.
- `app/templates/` and `app/static/`: semantic HTML, responsive CSS, and vanilla JavaScript. User/model strings are inserted with DOM text APIs; template autoescaping remains enabled. Research export routes require `RESEARCH_EXPORT_TOKEN`.
- `evaluation/metrics.py`: constraint, information-quantity, preservation, and provider-usage metrics.
- `evaluation/run_evaluation.py`: deterministic mock evaluation runner and export helpers.
- `data/task_suite.json`: 12 original synthetic scenarios; `data/scripted_clarification_responses.json`: scripted answers for automated clarification fixtures.
- `tests/`: unit and workflow tests for analysis, API, persistence, providers, and evaluation.

## Request flow

1. The participant page submits a bounded natural-language task to `POST /api/sessions`. Controlled scenario and condition choices are available through `/research` and `POST /api/research/sessions`.
2. Provider selection uses `LLM_PROVIDER`; mock is the default and is explicitly simulated. In Gemini mode, structured task facts include goals, constraints, subgoals, missing information, assumptions, and proposed steps. Ambiguity follows critical missing fields; complexity is computed in Python from the three rubric criteria. The gold label for a fixed scenario is not used to replace the runtime prediction.
3. A one-pass clarification card is returned only for ambiguous tasks in `WITH_CLARIFICATION`. Skipping keeps explicit assumptions visible. `WITHOUT_CLARIFICATION` proceeds directly with assumptions.
4. The interface policy selects compact or structured mode. Users can override the view; each override is stored as an event.
5. Ordinary assistant steps advance automatically in a background task and persist progress for browser polling. Users may pause at discrete step boundaries, then resume or revise. The research console retains manual step execution for controlled runs.
6. A revision maps valid tags and step IDs to directly affected steps, computes every transitive dependant in Python, and regenerates only that set. Unknown tags or IDs are ignored when a valid mapping remains. Only an empty valid mapping triggers fallback; if the closure covers every step, the result is marked `DEGENERATE_SELECTIVE`. A mapping failure uses the same new-plan regeneration path as the full-regeneration baseline. Preserved step objects and outputs are checked with an explicit runtime exception.

## Provider and data safety

Gemini calls occur only on the server and only when the explicit Gemini mode is configured. Blocking provider work in async routes is dispatched with `asyncio.to_thread`. SQLite is the session source of truth; the in-process background-task coordinator still assumes a single active application worker. Research exports are disabled unless a server-side `RESEARCH_EXPORT_TOKEN` is configured and supplied in the `X-Research-Export-Token` request header. The key is read from the process environment or local `.env`; it is not rendered or logged. SDK response structures are parsed and validated with Pydantic even when structured output was requested. The API-facing schema omits `maxItems` for Gemini compatibility, while local Pydantic validation enforces the original maximum lengths. One malformed response may receive one repair request; transient statuses receive at most three attempts, and provider failures are never replaced with mock content. Provider-reported tokens remain `null` when absent. Simulated mock call counts are stored separately. Gemini attempts carry call IDs and sanitized error details where applicable.

SQLite is local. Session payloads include task content for repeatable local research; provider diagnostics do not log raw prompts. Schema version 2 is stored in `schema_meta`; migration creates evaluation tables additively and preserves existing sessions and records.

## Evaluation artifact handling

The repository includes aggregate run summaries, sanitized manifests, comparison data, and a condition-blinded review packet. Condition keys, allocation files, raw condition-labelled trial JSONL, provider-call ledgers, and the local database are not included. These contain mappings needed to preserve blind review or full provider interaction traces.

The source files were assembled from the available project files. The typed domain models, evaluation metrics/runner, package initializers, stylesheet, and environment example were added or reconstructed where the supplied source set had gaps. The included tests pass, but the repository should not be described as a byte-for-byte snapshot of the application version used for the December 9 live runs.

## Validation and scope

The GitHub Actions workflow runs `python -m pytest -q` on pushes and pull requests. Plans have unique stable IDs and a validated acyclic dependency graph. No active model generation is interrupted: pause takes effect at the next step boundary. The UI shows action/result summaries and no private reasoning. No browser model key, third-party search, retrieval, or external tools are present.