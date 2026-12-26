# VetoQuill submission images

All nine JPEGs in [Sentry](Sentry/) came from the authenticated VetoQuill project on December 26, 2026. They are original screen captures. The PNGs in [VetoQuill](VetoQuill/) show our local application. The DEV draft uses relative image paths for review. Upload the images to DEV and use the generated image URLs in the published article.

## Essential sequence

| File | What to point out |
|---|---|
| [01 · Baseline](Sentry/01-baseline-agent-activity.jpg) | Agent Activity shows three Qwen chats, search_archive and read_sources. The first chat is selected. |
| [02 · Failure](Sentry/02-shortcut-skips-E.jpg) | The tool considered E, then skipped it because of the shared URL path. |
| [03 · Failure context](Sentry/03-shortcut-context.jpg) | The Answer chat received G alone. It used 102 input and 19 output tokens. |
| [04 · Repair](Sentry/04-verified-reads-E.jpg) | The tool read E, and the waterfall has a separate read E span. |
| [05 · Repair context](Sentry/05-verified-context.jpg) | The Answer chat received G and E. It used 112 input and 19 output tokens. |

The first five images belong to the original three v2 runs. The figures in the draft cover all three model calls per run. Do not compare the final chat alone to a whole-run total. In v4, the agent abstains if no applicable evening record reaches the model.

## Current guard

[09 · Agent v4 evidence check](Sentry/09-current-evidence-check.jpg) shows the model draft of yes and the final insufficient verdict after the source was skipped. The evaluator still marks the trial failed because the required evidence was lost. The guard prevented an unsupported answer. It could not recover a dropped source.

## Supporting views

- [06 · AI Agents overview](Sentry/06-ai-agents-overview.jpg) shows call volumes and tool names.
- [07 · Model detail](Sentry/07-qwen-model.jpg) shows Qwen token types and response times. Model cost is empty for local inference.
- [08 · Tool detail](Sentry/08-read-sources-tool.jpg) shows zero reported tool errors in the selected window. A technically successful tool call can still discard vital evidence.

The dashboard screenshots show moving one-hour windows, including development runs. Their totals differ from one another and from the final 180-run study. Use the study export for the matched comparison.

## Local app

Use the [failure](VetoQuill/02-failure.png) and [repair](VetoQuill/03-repair.png) for an introduction. The [live workspace](VetoQuill/04-research.png) and [study](VetoQuill/06-study.png) show the current version. Private trace links are optional supporting material. Judges can see the evidence in the images without project access.
