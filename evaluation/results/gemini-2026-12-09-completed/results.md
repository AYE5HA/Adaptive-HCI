# Automated scenario evaluation results

Run: `gemini-20261209T052543Z-2894e5fc`
Provider: **GEMINI**
Application version in historical manifest: `adaptivehci-5e48fd87e5a53ad2`

These are historical scenario-based system measurements. There were no human participants. This repository is a later reconstructed source package, not a byte-for-byte copy of the evaluated application build.

## Trial completion

| Hypothesis | Condition | Planned | Completed | Failed |
|---|---|---:|---:|---:|
| H1 | `WITHOUT_CLARIFICATION` | 6 | 6 | 0 |
| H1 | `WITH_CLARIFICATION` | 6 | 6 | 0 |
| H2 | `ADAPTIVE` | 12 | 12 | 0 |
| H2 | `STATIC_COMPACT` | 12 | 12 | 0 |
| H2 | `STATIC_STRUCTURED` | 12 | 12 | 0 |
| H3 | `FULL_REGENERATION` | 6 | 6 | 0 |
| H3 | `SELECTIVE_CONTINUATION` | 6 | 6 | 0 |

Completion counts refer to generated records; they do not show that every condition delivered its intended treatment.

## H1 — Clarification

The historical summary records that the clarification card appeared in **4 of 6** intended clarification cases. S4-01 and S4-03 were the two missed cards.

Historical goal-alignment means were 0.483 without clarification and 0.767 with clarification. The scores came from the same configured Gemini model used for generation and are not independent human ratings.

The current controlled H1 path uses the scenario's authored critical fields to ensure the assigned clarification treatment is delivered. It would show cards for S4-01 and S4-03. Therefore, the historical 4/6 result does not reproduce from the current source and should be understood as a result of an unrecovered earlier code path.

## H2 — View selection

The historical goal-alignment means were 0.145 (adaptive), 0.172 (static compact), and 0.172 (static structured). They are not a valid measure of view-condition effectiveness because all three views were rendered from the same scenario plan. Goal alignment should not vary by presentation condition; the small differences are judge variation or scoring artefacts.

Reported average displayed characters were 377.3 (adaptive), 303.0 (static compact), and 377.3 (static structured). These are information-quantity proxies. They do not measure user effort or perceived overload, and the aggregate values do not reveal whether adaptive selected the intended view per scenario.

The historical audit listed three complexity disagreements (S2-01, S3-01, S4-01) and two missed ambiguity cases (S4-02, S4-03). The following matrices are reconstructed from that mismatch summary, not recalculated from raw per-scenario classifier outputs:

| Complexity | Predicted simple | Predicted complex |
|---|---:|---:|
| Authored simple | 5 | 1 |
| Authored complex | 2 | 4 |

| Ambiguity | Predicted clear | Predicted ambiguous |
|---|---:|---:|
| Authored clear | 6 | 0 |
| Authored ambiguous | 2 | 4 |

The authored labels have not been independently validated. The current repository's mock H2 path is a gold-label fixture, not classifier evaluation.

## H3 — Selective continuation

The historical run recorded **0 of 6** successful selective-continuation cases. The selective condition re-executed steps from the old snapshot, while the full-regeneration baseline generated a new plan. These branches were not comparable, so the historical H3 contrast was not delivered.

The current code uses shared revision mapping. Unknown identifiers no longer invalidate a mapping when valid affected steps remain; fallback occurs only if no valid mapping remains. A closure that affects every step is labelled `DEGENERATE_SELECTIVE`. Mapping failures now use the same new-plan regeneration procedure as the full-regeneration baseline. These changes need a new run.

## Scoring and limitations

The historical scores used the same configured Gemini model for generation and judging. No participants were involved. H1 scripted choices were not user behavior; H2 character counts are not cognitive-load measurements; H3 processing time is not participant task time. One run per scenario-condition cell supports descriptive reporting only.

The condition-blinded review packet has 288 criteria rows and separate blank columns for two human raters. It contains no condition column. Two independent reviewers should score the same outputs before calculating Cohen's kappa. No human review or agreement statistic has been completed.

The earlier mixed-version Gemini run is archived separately and not pooled with this run. The mock run is synthetic and is not participant evidence.
