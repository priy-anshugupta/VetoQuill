# VetoQuill

**Which pages can a research agent safely skip?**

A visitor asks whether they can bring a tripod to an evening screening. The visitor guide says yes. The evening policy says no. A shortcut saved **19 input tokens** by dropping the one rule that mattered.

VetoQuill lets developers replay the failure, inspect exactly which sources reached a local model, and test a safer strategy before switching it on. It uses **Qwen 3 1.7B**, **Ollama**, **FastAPI**, **SQLite** and **Sentry Agent Tracing**.

[Inspect the failure](screenshots/Sentry/02-shortcut-skips-E.jpg) · [See the repair](screenshots/Sentry/05-verified-context.jpg) · [Read the study](RESULTS.md) · [Run locally](#run-locally) · [Verify the evidence](#verification)

![VetoQuill replay comparing three retrieval strategies and highlighting the skipped evening rule](screenshots/VetoQuill/02-failure.png)

## Follow the missing rule

Three records share the path `/visit/cameras`. Only one extra parameter changes the answer.

| Record | URL suffix | Meaning |
|---|---|---|
| G | None | General permission |
| M | `?utm_source=mail` | Email copy of G |
| E | `?session=evening` | Tripods prohibited in this session |

The original agent kept the first page per path. In Sentry, [the decision for E](screenshots/Sentry/02-shortcut-skips-E.jpg) shows `skipped`. [The final model call](screenshots/Sentry/03-shortcut-context.jpg) shows `vq.context = G`. The tool completed successfully while removing evidence the model needed.

The repair verifies the publisher, scope, revision and text of a declared duplicate. [E is delivered](screenshots/Sentry/04-verified-reads-E.jpg) and [the model sees G and E](screenshots/Sentry/05-verified-context.jpg). In the original three runs, the answer went from **No** (288 input tokens) to **Yes** (269) and back to **No** (279). Those counts cover the whole run.

Today the [evidence check](screenshots/Sentry/09-current-evidence-check.jpg) withholds a guess if the evening rule is missing. The evaluator still records a failure because the original archive could answer the question.

## What shipped

**Full retrieval stayed active.** The safer shortcut passed all 60 trials and saved 1.97% of input per verified answer. The adoption threshold was 10%.

| Strategy | Passed | Required records lost | Input tokens per pass | Median latency |
|---|---:|---:|---:|---:|
| Full retrieval | 60/60 | 0 | 264.40 | 7.254 s |
| First path | 33/60 | 27 | 455.27 | 7.026 s |
| Verified aliases | 60/60 | 0 | 259.20 | 7.125 s |

The [recorded study](evidence/final-study.json) covers 20 fixed cases × 3 strategies × 3 repeats. VetoQuill matched **180 unique traces and 1,959 spans** against Sentry. These are regression results for the combined model and evidence checks on a curated archive. They do not predict general web accuracy.

## Architecture

```mermaid
flowchart LR
  A[Question] --> B[Qwen plans a search]
  B --> C[Search archive]
  C --> D[Qwen selects records]
  D --> E[Read and filter sources]
  E --> F[Qwen drafts an answer]
  F --> G[Check citations and scope]
  G --> H[Answer or abstain]
  E -. Source decisions .-> I[Sentry]
  F -. Context and usage .-> I
  G -. Verdict .-> I
  H --> J[Independent evaluation]
  I -. Span verification .-> K[Policy gate]
  J --> K
```

## Two ways to start

**Review the evidence without installing anything.** Open the [screenshot guide](screenshots/README.md), [three original traces as JSON](evidence/sentry-confirmed.json) or [evaluation report](RESULTS.md).

**Run the interactive replay.** Start the server below and open [Trace replay](http://127.0.0.1:8173/#replay). Choose **First path**, then **See repair**. Compare the final source IDs. The bundled replay works without Ollama, a Sentry account or credentials.

## Run locally

The tested setup is Windows, Python 3.13, uv, Ollama and `qwen3:1.7b`. Static assets are bundled. There is no frontend build or external CDN.

1. Install [uv](https://docs.astral.sh/uv/). For live research, install Ollama, start it and run `ollama pull qwen3:1.7b` if it is missing from `ollama list`.
2. In PowerShell, run `./start.ps1` in this folder. It creates the environment with uv if absent. Alternatively, use the commands below.
3. Open [VetoQuill](http://127.0.0.1:8173). Only one server process should use the local ledger. Stop the server with Ctrl+C before switching credentials or running the standalone Sentry check.

```powershell
uv venv --python 3.13
uv pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.venv/Scripts/python.exe app.py
```

On a fresh default ledger the app imports the historical local pilot and the finished study from `evidence/`. Imported studies are marked recorded and cannot switch the active policy. Existing ledgers are never replaced. New model runs require Ollama. The app binds to loopback. It uses a single local operator, stores questions, answers and metadata unencrypted in `runs.sqlite`, and protects mutations with a same-origin check. Do not expose this process publicly. Share the recorded demo instead. Do not put sensitive data in the archive. Exported JSON includes the selected question and documents.

## Live walkthrough

1. Start on **Evening screening** with **Full retrieval**. Click **Run research**. The local model may need tens of seconds to warm up. The current agent is v4. The historical v2 replay reproduces the original bug using the recorded data. Read the citation and open E.
2. Click **Test shortcut**. P1 groups URLs by origin and path. The evening record E and the general policy share a path. The v4 evidence check abstains if the evening rule is missing. The evaluator flags the skipped source even when the agent abstains. Open E in the comparison and check whether it reached the final model context.
3. Click **Try verified aliases**. P2 merges a declared duplicate only when the issuer, scope, revision and text agree. Compare the verdict, token use and record IDs. An answer can be rejected even if its yes/no happens to match.
4. Click a source and **Replay without** it. Exclusions run from a fresh manifest each time. **Back to original** restores the prior result. The alternate evening case changes only the decisive word.
5. Edit the question for a custom investigation over the chosen saved collection. This is a bounded archive, without live web search. Custom questions are unreviewed and excluded from policy adoption.
6. **Run history** opens stored results. **Inspect trace** shows actual SDK IDs, span attributes and measured timings locally. **Export run** downloads the complete local evidence record.
7. **Studies** offers 12, 60 and 180-run protocols. The compact study covers the first two pairs. The full version includes all 20 cases, three retrieval policies and three repeats. The worker can pause after the current trial and resume. The UI shows pending readback and blocks mixing model or prompt versions. Allow substantial time for CPU inference and cloud ingestion. Avoid running interactive queries during a batch.

## Connect Sentry

Create a Python project in Sentry. In project settings, copy the DSN under Client Keys. Keep it in the gitignored `.env`. The local SDK runs without a DSN but cannot send events. For verification, use a signed-in Sentry CLI or a server-side read token. The tested setup uses the CLI, organization `vetoquill` and project `vetoquill-agent`. Leave the token blank when using the CLI.

| Environment setting | Value |
|---|---|
| SENTRY_DSN | Full project DSN for SDK ingestion. |
| SENTRY_ORG | Organization slug. |
| SENTRY_PROJECT | Project slug. |
| SENTRY_CLI_READBACK | Set to 1 to query the spans dataset using the signed-in `sentry` executable. Run `sentry auth status` to check the local session. This route looks back 24 hours. |
| SENTRY_AUTH_TOKEN | Server-only bearer token with project read permission. This implementation uses the [trace-item endpoint](https://docs.sentry.io/api/explore/retrieve-a-trace-item/) and needs `project:read`. Organization read is optional for external trace-tree inspection. |
| SENTRY_API_BASE | Default https://sentry.io or the matching regional Sentry API base. |
| VQ_MODEL | Installed local structured-output model. The pilot used qwen3:1.7b. |
| OLLAMA_HOST | Loopback URL of Ollama. |
| VQ_ENV | Defaults to demo with 100% sampling for matched studies. Setting production samples 10% of traces and is unsuitable for a study that requires complete coverage. |

After editing .env, choose Settings → Reload Sentry settings in the app or restart the server. With the server stopped, run `.venv/Scripts/python.exe sentry_check.py`. This performs three real, fresh D1b runs, saves them to the same ledger and prints trace IDs. When configured it reconciles individual returned Sentry span attributes and reports confirmation. The command writes a local JSON report. It exits unsuccessfully if the DSN is absent or confirmation is incomplete. Earlier local traces are never relabeled as Sentry captures.

Open the Sentry agent dashboard or Explore, find the trace IDs and inspect both the AI spans and the full waterfall. Capture original screenshots of the model tokens, the `decide E` span's `vq.action`, and the following chat's `vq.context` for P1 and P2. If confirmation fails, verify DSN, network, CLI session or token permissions, project region and quota. A stored trace ID alone proves nothing about delivery.

### Verified comparison

On December 26, 2026 we confirmed 36 individual spans from three live runs against Sentry. The [comparison export](evidence/sentry-confirmed.json) includes the local run details and the source reads matched to Sentry. The 12-run pilot is an earlier local recording. See [final study](evidence/final-study.json) for the v4 archive and [results](RESULTS.md) for the measured comparison.

At full sampling each complete research run emits seven fixed spans plus one per source decision and one per delivered document. With the bundled archive the 180-run protocol can generate at most 1,995 spans, plus up to 36 if the candidate qualifies for three smoke checks. Check your remaining Sentry quota before starting a study. This estimate excludes other activity, interrupted attempts and extra retries. No billing settings are managed by this app.

The [SDK 3.x manual span contract](https://docs.sentry.io/platforms/python/agent-tracing/manual-instrumentation/) uses sibling model and tool spans. Native AI content capture is disabled. The manual attributes omit raw questions, passages, authorization headers, model outputs and system prompts. The local trace panel renders an application ledger. It is separate from the required Sentry screenshots. Conversations is optional and is not captured in this build.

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

For a read-only export from the default ledger run `.venv/Scripts/python.exe study_report.py STUDY_ID --watch`. Substitute the full ID from Studies. The command updates `local/study-STUDY_ID.json` every 15 seconds while running. The report excludes smoke checks and other studies. Its span count includes only fully matched traces and can lag behind Sentry's organization usage. Remove `--watch` for a single snapshot.

The evaluator uses exact expected verdict and citation sets for curated cases and checks literal quote offsets against delivered records. No label is included in search results or model prompts. These are small, designed tests with fictional policies, plus a Python documentation control. We inspected the H cases while debugging. They now serve as regression cases and cannot support independent holdout claims. API cost is zero for local Ollama. Energy and hardware costs are unknown. Serving latency excludes Sentry readback. Input tokens per verified answer are the preregistered cost proxy. Unsuccessful runs stay in the denominator of the success rate.

## Verification

```powershell
uv pip install -r requirements-dev.txt
.venv/Scripts/playwright.exe install chromium --only-shell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe verify_evidence.py
.venv/Scripts/ruff.exe check .
node --check static/app.js
node --check static/replay.js
```

The browser tests run a disposable server on loopback without credentials or a live model. The unit tests cover retrieval, replay, malformed output, transport, trace verification, retries, policy selection and rollback. With an existing default study and research result, run `.venv/Scripts/python.exe capture_app.py` to refresh local UI images. It does not create new model calls. The nine Sentry captures are original browser screenshots from the authenticated project.

| Module | Responsibility |
|---|---|
| archive.py | Versioned case data and deterministic grouping |
| engine.py | Local model, bounded three-call research loop, evidence and proposal ranking |
| grounding.py | Scope matching, document selection and verdict constraints |
| study_report.py | Read-only reports and archive export |
| telemetry.py | SDK spans and Sentry readback |
| evaluator.py, study.py | Independent checks, trial ordering, metrics and adoption gates |
| app.py | Loopback API, storage, worker and policy history |
| static/ | Responsive UI, locally licensed DM Sans, Source Serif 4 and Lucide icons |

See the embedded font and icon license files under `static/`. Related work includes [trace-guided pruning](https://arxiv.org/abs/2604.23853) and [counterfactual replay](https://arxiv.org/abs/2606.08275). No data or article is published by this app.

