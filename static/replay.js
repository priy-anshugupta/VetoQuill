// All figures come from the three recorded, Sentry-confirmed historical runs.
let recorded = [],
  stage = 1;
const replayNotes = [
  [
    "All three documents reached the model",
    "The general policy allows tripods. Its email mirror repeats the same rule. The evening session has its own restriction.",
  ],
  [
    "One shortcut discarded the exception",
    "Grouping by URL path removed both the email copy and the evening policy. The tool returned successfully. The remaining general rule gave the model the wrong answer.",
  ],
  [
    "Keep the exception, skip the mirror",
    "Requiring a declared alias, matching issuer, scope, revision and identical text removes only the email copy. The model can see the evening rule again.",
  ],
];
function replayPage() {
  if (!recorded.length) {
    el.innerHTML =
      '<section class="panel stack">Loading the recorded traces…</section>';
    return;
  }
  const x = recorded[stage],
    context = x.spans.find((s) => s.data["vq.phase"] === "Answer").data[
      "vq.context"
    ];
  const delta = x.input - recorded[0].input;
  const shot = [1, 2, 4][stage];
  const shotLink = (n, label) =>
    `<a class="soft" href="/api/captures/${n}" target="_blank" rel="noopener">${ic("external-link", 15)}${label}</a>`;
  el.innerHTML =
    hero(
      "The missing evening rule",
      "Recorded investigation · Agent v2 · Three Sentry-confirmed runs · No live inference",
    ) +
    `<section class="panel investigation">
    <div class="head"><h2>${ic("search")} ${esc(x.question)}</h2>${badge("Evening screening", "violet")}</div>
    <div class="chapters">${recorded
      .map((row, i) =>
        btn(
          "stage",
          `<span class="kicker">0${i + 1} &nbsp; ${esc(info.policies[row.policy])}</span>
      <span class="chapter-result"><strong>${answer(row)}</strong>${grade(row)}</span>
      <span class="chapter-cost">${row.input} input tokens · ${fmt(row.ms)}</span>`,
          "",
          "chapter",
          i,
          `aria-pressed="${i === stage}"`,
        ),
      )
      .join("")}</div>
    <div class="casebody">
      <div><span class="kicker">Evidence delivered to Qwen</span>
      ${x.docs
        .map(
          (
            d,
          ) => `<div class="receipt ${d.action}"><b>${esc(d.id)}</b><div><strong>${esc(d.title)}</strong><small>${esc(d.path)}</small><span>${esc(d.body)}</span></div>
      ${badge(d.action === "read" ? "Read" : "Skipped", d.action === "read" ? "good" : d.id === "E" ? "bad" : "")}</div>`,
        )
        .join("")}
      </div>
      <div class="finding"><span class="kicker">Trace finding · ${delta === 0 ? "Baseline" : delta + " input tokens"}</span>
      <h3>${replayNotes[stage][0]}</h3><p>${replayNotes[stage][1]}</p>
      <div class="keyline"><code>vq.context</code><b>${esc(context)}</b></div>
      <div class="keyline"><code>decide E</code><b>${esc(x.docs.find((d) => d.id === "E").reason)}</b></div>
      <div class="toolbar">${btn("recordedtrace", "Inspect trace", "activity", "soft")}
      ${stage < 2 ? btn("stage", stage ? "See repair" : "Test shortcut", "chevron-right", "primary", stage + 1) : '<a class="primary" href="#research">Try live research</a>'}</div>
      </div>
    </div></section>
    <section class="panel stack captures"><div class="head"><h2>${ic("activity")}Original Sentry evidence</h2><div class="shotlinks">${stage ? shotLink(shot + 1, "Final chat") : ""}${shotLink(shot, "Full image")}</div></div>
    <a href="/api/captures/${shot}" target="_blank" rel="noopener"><img src="/api/captures/${shot}" alt="${esc(info.policies[x.policy])} in Sentry, with ${esc(context)} as model context" /></a>
    <p>Captured on December 26, 2026. The current agent adds checks for missing and conflicting evidence. New results can differ from this recorded example.</p><div class="shotlinks">${shotLink(9,"View current evidence check")}</div></section>`;
}
