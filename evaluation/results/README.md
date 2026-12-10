# Evaluation result archive

The folders preserve three separate evaluation outputs. They are not pooled.

- [`gemini-2026-12-09-completed/`](gemini-2026-12-09-completed/README.md): primary live Gemini run; 60/60 records; one application version.
- [`mock-2026-12-08/`](mock-2026-12-08/README.md): deterministic synthetic fixture run.
- [`archive/gemini-2026-12-09-exploratory/`](archive/gemini-2026-12-09-exploratory/README.md): exploratory live run with inconsistent manifest fields and mixed application versions.

## Evidence handling

The public repository includes run summaries, aggregate comparison data, sanitized manifests, and one condition-blinded review packet. It does not include condition keys, allocation files, condition-labelled raw trial JSONL, provider-call ledgers, or the local SQLite database. These materials can reveal the mapping between individual outputs and conditions, or expose full model prompts and responses. Keep the separate condition key private until any blinded manual scoring is complete.