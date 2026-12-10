# Evaluation and results

## Evaluation status

Three scenario-based runs are preserved separately: a deterministic mock fixture run, an earlier exploratory live Gemini run, and a later completed live Gemini run. The later run is the primary reported run. None involved human participants. The evaluation is diagnostic system testing, not an HCI user study or evidence of improved human performance.

## Primary run: completed live Gemini evaluation

| Field | Value |
|---|---|
| Run ID | `gemini-20261209T052543Z-2894e5fc` |
| Provider/model | Gemini · `gemini-3.5-flash-lite` |
| Application version | `adaptivehci-5e48fd87e5a53ad2` |
| Trial records | 60 completed / 60 planned; 0 failed |
| Provider calls | 180 |
| Participants | 0 |

The manifest marks the run completed and all 60 trial records carry the same application version. The 60 records were distributed across H1 (12), H2 (36), and H3 (12). They are not 60 participants or independent user sessions. The complete condition-level summary is in [the run results](../evaluation/results/gemini-2026-12-09-completed/results.md); aggregate values are also in [comparisons.csv](../evaluation/results/gemini-2026-12-09-completed/comparisons.csv).

### H1 — Clarification

The clarification card appeared in **4 of 6** assigned `WITH_CLARIFICATION` cases. It was absent for `S4-01` and `S4-03`, where runtime analysis treated the authored critical details as optional. The automated goal-alignment means were 0.483 without clarification and 0.767 with clarification (n=6 per condition). These are outputs from a separate call to the same configured Gemini model, not independent human ratings. Since the intended clarification treatment was absent in two cases, the comparison has a treatment-fidelity problem and should not be interpreted as evidence that clarification improves user outcomes.

![H1 model-scored goal-alignment means](../evaluation/results/gemini-2026-12-09-completed/h1-goal-alignment.svg)

### H2 — Complexity-aware presentation

The runtime complexity label differed from the authored scenario label in **3 of 12** scenarios (`S2-01`, `S3-01`, and `S4-01`). Runtime ambiguity was missed in **2 of 12** (`S4-02` and `S4-03`). These are reference-label disagreements, not independently validated classification errors, because the authored labels were not independently annotated.

The three interface conditions were rendered from one shared plan for each scenario. The model-scored goal-alignment means were 0.145 for adaptive, 0.172 for static compact, and 0.172 for static structured (n=12 each). The displayed-character means were 377.3, 303.0, and 377.3 respectively. Character count is an information-quantity proxy only. These records do not measure user effort, perceived overload, comprehension, or usability.

![H2 model-scored goal-alignment means](../evaluation/results/gemini-2026-12-09-completed/h2-goal-alignment.svg)

![H2 displayed-character means](../evaluation/results/gemini-2026-12-09-completed/h2-information-quantity.svg)

### H3 — Mid-task revision

**0 of 6** assigned selective-continuation cases completed selectively. All six used `FULL_REGENERATION_FALLBACK` because the changed constraints could not be mapped with sufficient confidence. The fallback re-executed steps from the prior snapshot. The `FULL_REGENERATION` baseline generated a new plan and executed it. Those procedures are not equivalent; the assigned H3 contrast was therefore not delivered.

The measured preservation ratio was 0.0 for all six selective cases. Model-scored goal-alignment means were 0.512 for the assigned selective condition and 0.652 for the full-regeneration baseline, but these figures do not constitute a valid selective-versus-full comparison. The mean system processing times (19.21s and 28.05s) are local system timings, not human task-completion times.

## Earlier exploratory live run

The earlier Gemini run (`gemini-20261209T050106Z-f350a96b`) is archived, not pooled with the primary run. Its manifest marks the run `incomplete` and lists a failed-trial ID while also reporting 60 completed records and zero failed trials. Its records span four application versions. The summary file reports completed conditions, but the metadata conflict and changing application versions make it unsuitable as a directly comparable replicate. See the [archived run notes](../evaluation/results/archive/gemini-2026-12-09-exploratory/README.md).

## Mock fixture run

The mock run (`mock-20261208T115924Z-dfd7126c`) contains 60 synthetic records using deterministic fixtures. Scripted clarification choices and correction counts are simulated; they are not participant behaviour. The run is useful for checking the expected evaluation data structure and application flow, not for assessing task quality or model behaviour. See the [mock run summary](../evaluation/results/mock-2026-12-08/README.md).

## Scoring, review, and evidence handling

The live evaluation's goal-alignment and constraint assessments were generated by a separate call to the same configured Gemini model. They are model-based rubric outputs, not independent human review. The public [blind-review packet](../evaluation/results/gemini-2026-12-09-completed/blind-review-packet.csv) contains 288 output/criterion rows; its `score` and `reviewer_notes` columns are blank. The packet includes output text and criteria, but no condition column.

The condition key, allocation table, raw condition-labelled trial JSONL, provider-call ledger, and local SQLite database are intentionally excluded from this public repository. They reveal the output-to-condition mapping or full provider interaction traces. Preserve the condition key separately until blinded review is complete.

Aggregate Gemini provider metadata reports 180 calls but does not provide complete run-wide input/output/total token totals; consequently, aggregate provider cost is unavailable. Per-condition token means in the result table have smaller n values than the trial count and should not be mistaken for complete usage.

## Limitations

- **No human participants.** No claims about usability, trust, satisfaction, perceived cognitive load, perceived information overload, or human task performance are supported.
- **Synthetic authored scenarios.** The 12 English-language planning scenarios are an original task suite, not an externally validated benchmark.
- **Reference labels.** Authored ambiguity and complexity labels are author expectations, not independently validated ground truth.
- **H1 treatment fidelity.** The clarification card appeared in only four of six intended cases.
- **H2 shared plans.** Three interface conditions use one shared plan per scenario; only rendered information is compared, not participant interaction.
- **H3 comparison failure.** Selective continuation did not occur in any assigned selective case.
- **Model-based scoring.** The same configured model generated task outputs and separate rubric judgements; scores are not independent ratings.
- **Single run.** The primary run has one record per scenario-condition cell and supports descriptive reporting only.
- **Information proxies.** Counts of displayed characters, steps, or controls do not measure perceived information overload. That requires a human-participant measure.

## Project interpretation

The completed run shows that the prototype could execute its planned automated batch, but batch completion is not equivalent to delivering the intended treatment. It exposes concrete gaps in clarification delivery, ambiguity/complexity classification, and step-level revision mapping. It does not establish that H1, H2, or H3 is supported or disproved. The next evaluation should follow implementation repair, treatment-fidelity checks, matched comparison procedures, and—before making human-experience claims—an appropriately reviewed participant study.