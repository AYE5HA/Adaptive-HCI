# Initial evaluation report

## 1. Run overview

The first reported evaluation completed 60 trial cells using live Gemini requests.

| Field | Reported value |
|---|---|
| Run ID | `gemini-20261209T052543Z-2894e5fc` |
| Application version | `adaptivehci-5e48fd87e5a53ad2` |
| Model reported by runner | `gemini-3.5-flash-lite` |
| Completed trial cells | 60 / 60 |
| Gemini provider calls | 180 |
| Automated tests at that checkpoint | 64 passed |
| Fresh visual browser verification | Not completed |

The original project workspace was reported to contain a trial JSONL file and provider-call ledger for this run. They are not included in this repository, so this report summarises the records described in the project audit; it is not an independent re-analysis of the raw files.

## 2. What the available evaluation summary establishes

The run was described as an automated, scenario-based evaluation using an authored scenario suite and live Gemini calls. The forensic review identified:
- 6 intended H1 clarification cases;
- 12 H2 scenario classifications; and
- 6 H3 selective-continuation assignments.

The available summary does **not** establish how these subsets relate to all 60 trial cells. It also does not fully document the operational definition of a trial cell, all condition assignments and repetitions, or the complete scoring procedure. Those details should be recovered from the original protocol and raw run files rather than reconstructed from aggregate counts.

The audit identified automated records for runtime classification, clarification-card appearance, revision mapping, fallback reasons, and regenerated/preserved steps. The full scoring process—including which quality measures were deterministic, model-evaluated, or manually reviewed—is not sufficiently documented in the summary available for this repository.

## 3. Findings

### H1 — Clarification

The clarification card appeared in **4 of 6** authored-ambiguous clarification cases.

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

**Interpretation:** These discrepancies point to weaknesses in the evidence extracted for runtime classification. Authored labels are reference expectations; this report does not treat them as independently established ground truth.

### H3 — Selective continuation

**0 of 6** selective-continuation assignments completed selectively. All six fell back to full regeneration because the system could not confidently map changed constraints to affected plan steps.

The forensic review found that the revision interpreter received a flat list of tags rather than step IDs, descriptions, tags, and dependency context. Some runtime plans had also collapsed to a single `task_goal` step, leaving no distinct independent step to preserve.

A further comparison issue was identified: the selective fallback re-executed steps from the previous snapshot, while the full-regeneration condition generated a new plan and executed it. These procedures are not equivalent.

**Interpretation:** The original H3 run did not deliver selective continuation and cannot support a selective-versus-full-regeneration comparison.

## 4. Overall interpretation

The initial run completed technically, but completion of trial cells does not mean that the intended interaction mechanisms were delivered correctly.

The evaluation exposed implementation and treatment-fidelity gaps that must be resolved before the proposed interventions can be compared meaningfully. These results are diagnostic: they identify problems in ambiguity detection, complexity evidence extraction, and revision-to-plan mapping. They neither demonstrate that the hypotheses are true nor show that they are false.

## 5. Limitations and project status

- **No human participants:** The evaluation cannot support claims about human usability, satisfaction, trust, perceived cognitive load, or human task performance.
- **Incomplete methodological record:** Trial-cell definition, full allocation across conditions, and the complete scoring protocol are not established in the available summary.
- **Reference labels:** Authored scenario labels are expectations, not independently verified ground truth.
- **H1/H2 treatment fidelity:** The intended clarification and routing behaviours were not delivered consistently.
- **H3 comparison invalid:** Selective continuation did not occur, and its fallback differed from the full-regeneration baseline.
- **Visual verification:** No fresh browser check of the corrected completion state was completed.
- **Usage metadata:** Complete aggregate token and cost totals were unavailable.

**Project status:** Paused after the initial automated evaluation. Subsequent changes were started but were not fully verified. No repaired live evaluation is reported here.

## 6. Materials needed for reproducibility

The following materials were reported in the original project workspace but are not included in this repository:
- Application source code and dependency/environment instructions.
- The run's results report.
- The raw trial JSONL.
- The provider-call ledger.
- The complete evaluation protocol and condition-allocation table.

Before publishing these files, remove API keys, private data, and credentials. Once available, identify the exact application version associated with each artifact. Do not infer missing allocation or scoring details from aggregate counts.

## 7. Next steps

1. Verify the interrupted code changes and resolve the failed regression.
2. Improve ambiguity detection and complexity evidence extraction without feeding authored labels into runtime classification.
3. Provide the revision mapper with plan-step context and validate genuine preservation of unaffected outputs.
4. Make fallback behaviour comparable to the full-regeneration baseline.
5. Repeat affected comparisons under a new application version.
6. Conduct an appropriately reviewed human-participant study before making claims about human experience or cognitive load.
