# Initial evaluation report

## 1. Run overview

The first reported evaluation completed 60 trial records using live Gemini requests.

| Field | Reported value |
|---|---|
| Run ID | `gemini-20261209T052543Z-2894e5fc` |
| Application version | `adaptivehci-5e48fd87e5a53ad2` |
| Model reported by runner | `gemini-3.5-flash-lite` |
| Completed trial records | 60 / 60 |
| Gemini provider calls | 180 |
| Automated tests at that checkpoint | 64 passed |
| Fresh visual browser verification | Not completed |

The original project workspace was reported to contain a trial JSONL file and provider-call ledger for this run. They are not included in this repository, so this report summarises the records described in the project audit; it is not an independent re-analysis of the raw files.

## 2. Evaluation structure

The scenario suite contains **12 scenarios**, with three scenarios in each of the four ambiguity/complexity cells: simple-clear, simple-ambiguous, complex-clear, and complex-ambiguous.

The evaluation tests and preflight checks encode **60 planned trial records** across the three hypothesis areas:

| Hypothesis area | Planned records | Conditions represented in the test code |
|---|---:|---|
| H1 — Clarification | 12 | With-clarification and without-clarification conditions. |
| H2 — Complexity adaptation | 36 | Adaptive, static-compact, and static-structured presentation. |
| H3 — Mid-task revision | 12 | Selective-continuation and full-regeneration conditions. |
| **Total** | **60** | |

The H2 allocation corresponds to 12 scenarios across three presentation conditions. The H1 and H3 record counts are consistent with paired condition comparisons across six scenarios each. The test code verifies the planned record counts and the four-cell scenario suite; the exact live-run allocation and every condition's completion should still be confirmed against the original evaluation runner and raw trial records.

A *trial record* here refers to an evaluation entry associated with a hypothesis, scenario, and condition in the runner's planned comparisons. The 60 records are not 60 independent human participants or user sessions.

The run was automated and scenario-based, using live Gemini calls. The available report identifies automated records for runtime classification, clarification-card appearance, revision mapping, fallback reasons, and regenerated/preserved steps. The full scoring process—including which quality measures were deterministic, model-evaluated, or manually reviewed—is not sufficiently documented in the summary available for this repository.

## 3. Findings

### H1 — Clarification

The clarification card appeared in **4 of 6** intended clarification cases.

Two intended cases did not receive a card:
- `H1:S4-01:WITH_CLARIFICATION`
- `H1:S4-03:WITH_CLARIFICATION`

In these cases, Gemini treated details that the authored scenarios considered material as optional and proceeded with defaults. The application created a card only when its analysis identified critical missing fields. Since that signal was empty, the card did not appear.

**Interpretation:** The intended clarification treatment was not delivered consistently. This run does not establish whether clarification improves goal alignment or reduces correction.

### H2 — Complexity and ambiguity routing

| Scenario | Authored label | Runtime label | Reported explanation |
|---|---|---|---|
| `S2-01` | Simple + ambiguous | Complex + ambiguous | The model expanded a simple request into several dependent steps. |
| `S3-01` | Complex + clear | Simple + clear | The extracted plan was shallow and lacked dependency evidence. |
| `S4-01` | Complex + ambiguous | Simple + ambiguous | The extracted plan underrepresented dependencies and interacting constraints. |
| `S4-02` | Complex + ambiguous | Complex + clear | Material missing details were treated as optional. |
| `S4-03` | Complex + ambiguous | Complex + clear | Material missing details were treated as optional. |

Across the reported 12 scenarios, runtime complexity differed from authored labels in **3 of 12** cases, and ambiguity was missed in **2 of 12**.

**Interpretation:** These discrepancies point to weaknesses in the evidence extracted for runtime classification. Authored scenario labels are reference expectations; this report does not treat them as independently established ground truth.

### H3 — Selective continuation

**0 of 6** selective-continuation assignments completed selectively.

All six selective-condition cases used a fallback that re-executed steps from the prior snapshot. The full-regeneration baseline instead generated a new plan and executed it. These procedures are not equivalent and should not both be described simply as “full regeneration.”

The forensic review found that the revision interpreter received a flat list of tags rather than step IDs, descriptions, tags, and dependency context. Some runtime plans had also collapsed to a single `task_goal` step, leaving no distinct independent step to preserve.

**Interpretation:** The original H3 run did not deliver selective continuation and cannot support a selective-versus-full-regeneration comparison.

## 4. Overall interpretation

The initial run completed technically, but completion of trial records does not mean that the intended interaction mechanisms were delivered correctly.

The evaluation exposed implementation and treatment-fidelity gaps that must be resolved before the proposed interventions can be compared meaningfully. These results are diagnostic: they identify problems in ambiguity detection, complexity evidence extraction, and revision-to-plan mapping. They neither demonstrate that the hypotheses are true nor show that they are false.

## 5. Limitations and project status

- **No human participants:** The evaluation cannot support claims about human usability, satisfaction, trust, perceived cognitive load, or human task performance.
- **Reference labels:** Authored scenario labels are expectations, not independently verified ground truth.
- **H1 treatment fidelity:** The intended clarification card appeared in only four of six intended cases.
- **H2 routing:** Runtime complexity and ambiguity did not always match the authored scenario expectations.
- **H3 comparison invalid:** Selective continuation did not occur in the assigned cases, and its fallback differed from the full-regeneration baseline.
- **Visual verification:** No fresh browser check of the corrected completion state was completed.
- **Usage metadata:** Complete aggregate token and cost totals were unavailable.

**Project status:** Paused after the initial automated evaluation. Subsequent changes were started but were not fully verified. No repaired live evaluation is reported here.

## 6. Materials needed for reproducibility

The following materials were reported in the original project workspace but are not yet included in this repository:
- Complete application source code and dependency/environment instructions.
- The run's results report.
- The raw trial JSONL.
- The provider-call ledger.
- The complete evaluation protocol and condition-allocation table.

Before publishing these files, remove API keys, private data, and credentials. Once available, identify the exact application version associated with each artifact. Do not infer missing scoring or per-condition results from aggregate counts.

## 7. Next steps

1. Complete the source-code transfer and verify the current working-tree version.
2. Diagnose the interrupted regression work before making further live calls.
3. Improve ambiguity detection and complexity evidence extraction without feeding authored labels into runtime classification.
4. Verify genuine preservation of unaffected outputs during selective continuation.
5. Repeat affected comparisons under a new application version with equivalent baseline procedures.
6. Conduct an appropriately reviewed human-participant study before making claims about human experience or cognitive load.
