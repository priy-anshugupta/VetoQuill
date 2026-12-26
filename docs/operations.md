# Running VetoQuill

[Local setup](../README.md#run-locally) · [Evaluation design](evaluation.md) · [Results](../RESULTS.md)

Run all commands from the repository root.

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

After editing .env, choose Settings → Reload Sentry settings in the app or restart the server. With the server stopped, run `.venv/Scripts/python.exe -m scripts.sentry_check`. This performs three real, fresh D1b runs, saves them to the same ledger and prints trace IDs. When configured it reconciles individual returned Sentry span attributes and reports confirmation. The command writes a local JSON report. It exits unsuccessfully if the DSN is absent or confirmation is incomplete. Earlier local traces are never relabeled as Sentry captures.

Open the Sentry agent dashboard or Explore, find the trace IDs and inspect both the AI spans and the full waterfall. Capture original screenshots of the model tokens, the `decide E` span's `vq.action`, and the following chat's `vq.context` for P1 and P2. If confirmation fails, verify DSN, network, CLI session or token permissions, project region and quota. A stored trace ID alone proves nothing about delivery.

### Verified comparison

On December 26, 2026 we confirmed 36 individual spans from three live runs against Sentry. The [comparison export](../evidence/sentry-confirmed.json) includes the local run details and the source reads matched to Sentry. The 12-run pilot is an earlier local recording. See [final study](../evidence/final-study.json) for the v4 archive and [results](../RESULTS.md) for the measured comparison.

At full sampling each complete research run emits seven fixed spans plus one per source decision and one per delivered document. With the bundled archive the 180-run protocol can generate at most 1,995 spans, plus up to 36 if the candidate qualifies for three smoke checks. Check your remaining Sentry quota before starting a study. This estimate excludes other activity, interrupted attempts and extra retries. No billing settings are managed by this app.

The [SDK 3.x manual span contract](https://docs.sentry.io/platforms/python/agent-tracing/manual-instrumentation/) uses sibling model and tool spans. Native AI content capture is disabled. The manual attributes omit raw questions, passages, authorization headers, model outputs and system prompts. The local trace panel renders an application ledger. It is separate from the required Sentry screenshots. Conversations is optional and is not captured in this build.
