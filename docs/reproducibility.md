# Reproducibility and build identity

## Repository source provenance

The repository is a coherent research code package assembled from the available project files. Where the supplied source set lacked supporting components, typed domain models, evaluation metrics and runner modules, package initializers, the stylesheet, and the environment example were reconstructed so the application modules could be run and tested together. The current repository is therefore not a byte-for-byte reproduction of the application build used for the December 9 live evaluation. Historical results must be interpreted against the build and task-suite versions recorded in their manifests.

## Pin the source

Set `APP_VERSION` to the exact Git commit before launching the application or starting a run. The setting is written into evaluation metadata.

Bash:

```bash
export APP_VERSION="$(git rev-parse HEAD)"
```

PowerShell:

```powershell
$env:APP_VERSION = (git rev-parse HEAD).Trim()
```

The historical identifier `adaptivehci-5e48fd87e5a53ad2` appears in the December 9 manifest, but its hash algorithm and input payload were not preserved. This repository does not claim to reproduce that identifier. Future evaluations should store the exact Git commit SHA in `APP_VERSION`.

To create a release tag after choosing a version:

```bash
git tag -a v0.2.0 -m "Adaptive-HCI source revision"
git push origin v0.2.0
```

## Task provider and separate judge

Mock mode is the default. For live Gemini H3 work, configure these values privately in the process environment or local `.env`:

- `LLM_PROVIDER=gemini`
- `GEMINI_API_KEY=...`
- `GEMINI_MODEL=...` for task generation
- `GEMINI_JUDGE_MODEL=...` for independent rubric scoring; it must be a different model name
- `APP_VERSION=...` for the checked-out commit
- `RESEARCH_EXPORT_TOKEN=...` to enable authorised research exports

The H3 helper requires a separate judge provider. Each output is scored by three separate judge calls at temperature zero. Criterion-level scores use majority voting; ties or unverified evidence are unscorable. These remain model judgements, not human review.

The historical December 9 results used the same configured model for generation and scoring. They must not be relabelled as independent-judge results.

## Current runner coverage

The CLI currently supports deterministic mock fixture runs. It does not implement a complete live H1/H2 condition runner. The mock H2 path selects a view from an authored label and is explicitly marked as a synthetic gold-label fixture; it is not classifier evaluation.

The live H3 helper supports paired revision trials with a separate judge. Check the task provider, judge model, APP_VERSION, suite version, and call budget before running it.

## Test and run protocol

1. Check out the exact commit SHA or annotated tag.
2. Create an isolated Python 3.11 environment.
3. Install `requirements.txt`.
4. Run `python -m pytest -q`.
5. Set `APP_VERSION` to the checked-out Git commit SHA before starting the process.
6. For fixture checks, run `python -m evaluation.run_evaluation --mock`.
7. For live H3, use the separate-judge helper and keep condition keys, allocation tables, raw condition-labelled records, full prompts, and provider-call traces private until blinded review is complete.

## Follow-up evaluation

The current suite 1.1 contains twelve authored scenarios. Its interaction-pair, material-interpretation, and branch-point annotations are single-author and require independent review. A stronger follow-up should target 30–40 scenarios, around ten per ambiguity/complexity cell, at least five paired repetitions per condition, independent second-annotator labels, and paired bootstrap confidence intervals. Human participants are required before making claims about steering effort, perceived overload, usability, comprehension, or human task performance.
