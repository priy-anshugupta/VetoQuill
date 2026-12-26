# VetoQuill

**Which pages can a research agent safely skip?**

A visitor asks whether they can bring a tripod to an evening screening. The visitor guide says yes. The evening policy says no. A shortcut saved **19 input tokens** by dropping the one rule that mattered.

VetoQuill lets developers replay the failure, inspect exactly which sources reached a local model, and test a safer strategy before switching it on. It uses **Qwen 3 1.7B**, **Ollama**, **FastAPI**, **SQLite** and **Sentry Agent Tracing**.

[Watch the 2:28 demo](https://youtu.be/AO5gPgtAiC4) · [Inspect the failure](screenshots/Sentry/02-shortcut-skips-E.jpg) · [See the repair](screenshots/Sentry/05-verified-context.jpg) · [Read the study](RESULTS.md) · [Run locally](#run-locally) · [Verify the evidence](#verification)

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

## Repository guide

| Location | What to look for |
|---|---|
| [app.py](app.py) | FastAPI entry point, local storage and study worker |
| [vetoquill/](vetoquill/) | Research loop, retrieval, grounding, evaluation and Sentry tracing |
| [static/](static/) | Browser workspace, replay, fonts and icons |
| [scripts/](scripts/) | Evidence audit, Sentry check, study reports and screenshot tools |
| [tests/](tests/) | Agent and API tests plus browser checks |
| [evidence/](evidence/) | Frozen trial data and the three original runs |
| [screenshots/](screenshots/README.md) | Sentry captures and application walkthrough |
| [docs/](docs/) | [Live walkthrough and Sentry setup](docs/operations.md) · [Evaluation design](docs/evaluation.md) |

## Verification

```powershell
uv pip install -r requirements-dev.txt
.venv/Scripts/playwright.exe install chromium --only-shell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m scripts.verify_evidence
.venv/Scripts/ruff.exe check .
node --check static/app.js
node --check static/replay.js
```

The browser tests run a disposable server on loopback without credentials or a live model. The unit tests cover retrieval, replay, malformed output, transport, trace verification, retries, policy selection and rollback. With an existing default study and research result, run `.venv/Scripts/python.exe -m scripts.capture_app` to refresh local UI images. It does not create new model calls. The nine Sentry captures are original browser screenshots from the authenticated project.

See the embedded font and icon license files under `static/`. Related work includes [trace-guided pruning](https://arxiv.org/abs/2604.23853) and [counterfactual replay](https://arxiv.org/abs/2606.08275). No data or article is published by this app.

