# How VetoQuill evaluates retrieval changes

[Study results](../RESULTS.md) · [Connect Sentry](operations.md#connect-sentry)

## Agent v4

1. Qwen picks a search term by index. The archive executes a local search. No arbitrary network or file instructions are accepted.
2. Qwen selects a source or the full set. The tool includes other editions on the chosen paths, exact scope matches and other publishers for corroboration questions. Exact API names can disambiguate overlapping symbols.
3. Apply the selected policy before sorting the delivered records. Put applicable scopes last and break ties by ID. The chat span lists the actual final order in `vq.context`.
4. Qwen drafts a verdict. The host binds source IDs using only applicable delivered records. For the fixed archive, explicit permission, prohibition, conflict, publisher independence, a mandatory fee and literal matching can constrain the draft. The check span exposes `vq.proposed`, `vq.guard` and `vq.verdict`. A separate evaluator checks the final result. A correct system answer may include a model correction.
5. Custom questions use the same bounded tools. If a named scope and topic match, the app quotes the relevant records directly. A missing scope or no topic overlap triggers abstention. Other answers use a model-written summary and source IDs. They are unreviewed. This is a small curated research environment. It cannot establish accuracy on general web research.

The operational timeout changed after a model interruption. Each local request has a five-second connection timeout and a 120-second read timeout. Three calls run sequentially per successful trial. A transient network timeout or disconnection in a study allows one fresh attempt with its own trace. The ledger retains interrupted attempts separately. Persistent errors stop the study. Resume uses the missing trial slot. The app does not configure paid providers or adjust billing limits.

## Experiment design

The study intentionally compares two fixed candidate strategies with a baseline. This is bounded policy selection. Model weights stay fixed. The controller groups confirmed development read spans by origin/path, counts repeated bytes and requires repeated alias evidence from at least two baseline runs. It never automatically deploys first-path grouping. The three strategies run as controls even without cloud confirmation.

P2 can become active only in a complete 180-run trial with matching versions, a distinct confirmed trace per trial, no lost required evidence, passing holdout and critical pairs, no matched baseline regressions, at least 10% less input per verified answer and at most 10% higher median latency. Three smoke checks run after switching. Failure restores P0. An operator can restore P0 in settings. A failed candidate stays inactive. Never report a rejected policy as a rollback.

The worker allows eight trials to queue before reading spans back so Sentry can index them. Pending confirmations are normal during a study. Allow the final checks to finish before reporting results. Recheck missing traces performs read-only cloud lookups without running Qwen or promoting a candidate. The model runs locally. Closing the browser leaves the process active. If interrupted, restart the app and resume the paused study under Studies.

For a read-only export from the default ledger run `.venv/Scripts/python.exe -m scripts.study_report STUDY_ID --watch`. Substitute the full ID from Studies. The command updates `local/study-STUDY_ID.json` every 15 seconds while running. The report excludes smoke checks and other studies. Its span count includes only fully matched traces and can lag behind Sentry's organization usage. Remove `--watch` for a single snapshot.

The evaluator uses exact expected verdict and citation sets for curated cases and checks literal quote offsets against delivered records. No label is included in search results or model prompts. These are small, designed tests with fictional policies, plus a Python documentation control. We inspected the H cases while debugging. They now serve as regression cases and cannot support independent holdout claims. API cost is zero for local Ollama. Energy and hardware costs are unknown. Serving latency excludes Sentry readback. Input tokens per verified answer are the preregistered cost proxy. Unsuccessful runs stay in the denominator of the success rate.
