# Evaluation and results

## Status and source boundary

Three runs are preserved separately: a deterministic mock fixture run, an exploratory live Gemini run, and a completed live Gemini run. None involved human participants. The completed December 9 run is historical evidence from application version `adaptivehci-5e48fd87e5a53ad2`. The application package in this repository was reconstructed from supplied source files and is not a byte-for-byte snapshot of that evaluated build.

The current code corrections described below are not new evaluation results. The current CLI runs deterministic mock fixtures; a full live H1/H2 condition runner is not included. The H3 live helper now supports a separate judge provider.

The current repository task suite is version 1.1. The primary December 9 run used suite version 1.0, before the explicit constraint-interaction pairs, material-interpretation annotations, and branch-point criterion were added. That run is historical and does not evaluate the revised 1.1 rubric.

## Primary historical run

| Field | Value |
|---|---|
| Run ID | `gemini-20261209T052543Z-2894e5fc` |
| Provider/model | Gemini · `gemini-3.5-flash-lite` |
| Application version in manifest | `adaptivehci-5e48fd87e5a53ad2` |
| Trial records | 60 completed / 60 planned; 0 failed |
| Provider calls | 180 |
| Participants | 0 |

The 60 records cover H1 (12), H2 (36), and H3 (12). They are evaluation records, not 60 independent human sessions. See the [run-level results](../evaluation/results/gemini-2026-12-09-completed/results.md) and [manifest](../evaluation/results/gemini-2026-12-09-completed/manifest.json).

## H1 — Clarification delivery

The historical summary records that the clarification card appeared in **4 of 6** intended `WITH_CLARIFICATION` cases. It identifies S4-01 and S4-03 as the two missing-card cases.

**The current controlled H1 path does not reproduce that behavior.** In the reconstructed `create_session()`, the `WITH_CLARIFICATION` research condition constructs the card from the scenario's authored `critical_missing_fields`. S4-01 and S4-03 therefore receive cards in this path. The historical 4/6 observation came from a different or unrecovered code path; it must not be attributed to the current source.

For a controlled comparison, a forced clarification condition can be appropriate to ensure the treatment is delivered. Runtime ambiguity prediction should be recorded separately as a classifier result. The code now derives runtime ambiguity only when at least two materially different interpretations are returned. The analysis schema requires the critical fields that distinguish those interpretations so the interface can ask a focused question. The prompt includes S4-01 and S4-03 examples. This is a source change, not a measured improvement.

The historical H1 goal-alignment means were 0.483 without clarification and 0.767 with clarification. They were produced by the same configured Gemini model used for task generation, not independent human ratings. They are retained as descriptive historical numbers only.

## H2 — View selection, not goal alignment

The historical results report goal-alignment means of 0.145 (adaptive), 0.172 (static compact), and 0.172 (static structured). These are **not valid interface-condition outcome measures**: each scenario's three view conditions were rendered from a shared plan, so changing the view does not change the plan's goal-alignment score. The small differences are scoring/judge variation and should not be interpreted as a user-interface effect.

The reported average displayed-character counts were 377.3 (adaptive), 303.0 (static compact), and 377.3 (static structured). These are information-quantity proxies, not measures of interaction effort or cognitive load. The equal adaptive and structured means do not establish whether the adaptive policy switched correctly for every scenario; a per-scenario selected-view audit is required.

The historical classifier mismatch audit listed three complexity disagreements (S2-01, S3-01, S4-01) and two ambiguity misses (S4-02, S4-03). The following count tables are reconstructed from that mismatch list, not independently recomputed from raw model predictions:

| Complexity | Predicted simple | Predicted complex |
|---|---:|---:|
| Authored simple | 5 | 1 |
| Authored complex | 2 | 4 |

| Ambiguity | Predicted clear | Predicted ambiguous |
|---|---:|---:|
| Authored clear | 6 | 0 |
| Authored ambiguous | 2 | 4 |

Authored labels are reference expectations, not independently validated ground truth. They need a second annotator before these matrices can be treated as a reliable classifier evaluation.

The current mock H2 path uses authored labels to create a synthetic view-selection demonstration and explicitly marks the record as a gold-label fixture. It is not classifier evaluation. A future live H2 result should report policy view-selection accuracy against independently checked labels and show the selected view per scenario. Goal alignment should not be used as an H2 outcome for views rendered from the same plan.

## H3 — Selective continuation

The historical run recorded **0 of 6** successful selective-continuation cases. Each selective-condition case used a fallback that re-executed steps from the prior snapshot, while the full-regeneration baseline generated a new plan. Those procedures were not equivalent, so the original H3 comparison was not delivered.

The current source now centralizes revision mapping in `plan_revision()`, used by `apply_revision()`, the application revision service, and the H3 runner. Unknown tags and IDs are ignored when at least one valid direct mapping remains. Fallback occurs only when no valid mapping remains. If the downstream closure covers every step, the result is recorded as `DEGENERATE_SELECTIVE`, not a selective-continuation success. A mapping failure uses the same new-plan regeneration procedure as the full-regeneration baseline.

These changes are not a rerun. H3 must be evaluated again against the revised source before making any effectiveness claim.

## Scoring and inter-rater reliability

The December 9 historical scores used the same configured Gemini model for generation and rubric scoring. They are not independent model judgements.

The live H3 helper now requires a separately configured `GEMINI_JUDGE_MODEL`, rejects a model name matching the generation model, sets judge temperature to zero, and takes three independent judgements per output. Criterion scores use majority voting; ties or unsupported evidence become unscorable. The old historical results remain same-model scores and are not recalculated.

The public [blind-review packet](../evaluation/results/gemini-2026-12-09-completed/blind-review-packet.csv) contains 288 output/criterion rows with two independent rater columns and no condition column. Both human rating fields are still blank. Two reviewers should score the same rows independently; Cohen's kappa can then be calculated with `evaluation.metrics.cohen_kappa()`. No inter-rater statistic exists yet.

## Earlier runs

- The earlier live Gemini run `gemini-20261209T050106Z-f350a96b` is archived. Its manifest is internally inconsistent (status incomplete, a failed-trial ID, but aggregate fields showing 60 completed records and zero failures) and its trial records span four application versions. It is not pooled with the primary run.
- The mock run `mock-20261208T115924Z-dfd7126c` is a deterministic fixture run. Scripted answers and simulated correction counts are not participant behavior or model performance evidence.

## Evidence handling

The public repository contains summaries, aggregate comparisons, sanitized manifests, and the condition-blinded review packet. It intentionally excludes condition keys, allocation tables, condition-labelled raw trial JSONL, provider-call ledgers, and the local SQLite database. These files can reveal output-to-condition mappings or contain full prompts and responses. Keep the condition key separate until blinded review is complete.

## Reproducibility

See [Reproducibility and build identity](reproducibility.md) for the version-pinning convention, the separate live H3 judge setup, and current runner coverage.

## Limitations and follow-up

- No human participants were involved. The runs do not support claims about usability, trust, satisfaction, perceived cognitive load, information overload, or human task performance.
- The twelve English-language planning scenarios are authored synthetic cases, not an externally validated benchmark.
- Ambiguity and complexity labels have not been independently checked by a second annotator.
- One run per scenario-condition cell supports descriptive reporting only; it does not support inferential claims.
- The historical H1 controlled path is not reproducible from the current source.
- The historical H2 goal-alignment differences are not an appropriate view-condition outcome.
- The historical H3 selective condition did not deliver selective continuation.
- The historical judge was the same configured model used for generation.

A stronger follow-up should use 30–40 scenarios (around ten per ambiguity/complexity cell), at least five paired repetitions per cell, independently checked scenario labels, and paired bootstrap confidence intervals. Human-participant studies are still necessary for claims about interaction effort or perceived overload.

See [Reproducibility and build identity](reproducibility.md) for version pinning and the current independent-judge procedure.
