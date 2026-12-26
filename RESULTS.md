# VetoQuill evaluation

**Full retrieval remains active.** Verified aliases matched the baseline on all 60 trials but saved only 1.97% of input tokens per verified answer. The adoption threshold was 10%. There was no promotion or rollback in this evaluation.

## Experiment

On December 26, 2026, agent v4 ran locally using Ollama and Qwen 3 1.7B. The [archived records](evidence/final-study.json) contain the delivered documents, model drafts, verdicts, exact citations, grades, timings, span attributes and the readback status of each trial. The study ID is `c9558d3130a541ac`. It used archive revision `c4138865673a`.

Each of 20 cases ran under three policies with three repetitions. The order rotated within each case. A passing trial requires the right answer and exact citation set, with no missing required sources. A pair passes when both its variants pass in the same repetition.

| Policy | Passed | Pairs passed | Required sources skipped | Input | Output | Input per pass | Median | P95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Full retrieval | 60/60 | 30/30 | 0 | 15,864 | 1,035 | 264.40 | 7,254 ms | 8,484 ms |
| First path | 33/60 | 12/30 | 27 | 15,024 | 1,047 | 455.27 | 7,026 ms | 8,124 ms |
| Verified aliases | 60/60 | 30/30 | 0 | 15,552 | 1,008 | 259.20 | 7,125 ms | 8,421 ms |

The app matched 180 distinct traces and 1,959 spans against Sentry. The study contains 540 Qwen chats, 360 tool calls, 387 source decisions, 312 document reads, 180 agent invocations and 180 evidence checks. There were no interrupted attempts in the final batch.

Total consumption was 46,440 input and 3,090 output tokens. Local inference incurred no per-request API charges. Energy and hardware costs were not measured. The time measurements cover research and citation validation, excluding asynchronous cloud reconciliation. The small differences in medians do not establish a speedup.

## Interpretation

The model draft changed in 9 of 60 full-retrieval trials and 9 of 60 verified-alias trials. In each set there were three corrections for conflicts, three for missing evidence and three for duplicate publishers. In the deliberately adverse first-path control, guards changed 30 of 60 drafts. It still skipped 27 necessary records. A successful tool call by itself does not guarantee the model received the critical text.

[Original failure](screenshots/Sentry/02-shortcut-skips-E.jpg) and [repaired context](screenshots/Sentry/05-verified-context.jpg) are from the earlier v2 investigation. The [current evidence check](screenshots/Sentry/09-current-evidence-check.jpg) belongs to the new study. The model proposes yes, but the missing scope causes the system to abstain. The adverse control still fails because the question was answerable from the available archive.

## Scope and limitations

These are internal regression results for a frozen archive. We inspected initial failures on the H cases, so those cases are no longer blind holdouts. Repetition with a deterministic model measures consistency. It does not create 180 independent questions. The system uses explicit rules for source scope, publisher independence, conflicts and short policy statements. It does not fine-tune Qwen or browse the live web. Custom questions remain ungraded.

Earlier development studies include a grouped trace, a model timeout and an order-sensitive draft. The final study ran from scratch. It excludes earlier attempts and the later manual smoke checks. Only the intentionally aggressive control produced evidence failures in this study.

## Reproduce and audit

1. Run `.venv/Scripts/python.exe -m scripts.verify_evidence` from the project root to check the packaged archive offline. It independently recomputes grades, token sums and decisions and checks trace and span consistency. It cannot establish fresh cloud delivery without access to Sentry.
2. Start the app and open **Trace replay** to inspect the original failure. Open **Studies** to inspect the full comparison.
3. For a new study, configure Ollama and Sentry as described in the [setup guide](docs/operations.md#connect-sentry). Run the full study with demo sampling enabled. While Sentry indexes the final spans, confirmations can lag. A missing trace blocks promotion.
4. Export the report from Studies or run `.venv/Scripts/python.exe -m scripts.study_report STUDY_ID --bundle local/new-study.json`. A new run has different trace IDs and timings.

## Application checks

The browser walkthrough also ran a fresh full retrieval, a first-path comparison and a verified-alias comparison, then removed the decisive record, returned to the original and exported a custom run. When a custom summary contradicted its citation, we changed the separate ungraded question path to prefer directly matched excerpts. A live follow-up returned the actual evening prohibition and abstained for an unrelated parking question. The 180 scored cases use the fixed-question path and exclude custom queries.
