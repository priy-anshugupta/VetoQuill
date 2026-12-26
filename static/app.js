const $ = (s) => document.querySelector(s),
  el = $("#content"),
  modal = $("#modal");
const ic = (i, n = 17) =>
  `<svg aria-hidden="true" class="ic" width="${n}" height="${n}"><use href="/static/icons.svg#i-${i}"></use></svg>`;
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      "&" +
      { "&": "amp", "<": "lt", ">": "gt", '"': "quot", "'": "#39" }[c] +
      ";",
  );
let custom = "",
  info,
  runs = [],
  r,
  base,
  code = "D1b",
  policy = "P0",
  busy = false,
  study,
  tab = "research",
  studyTimer,
  toastTimer,
  filter = "";
const pages = {
  research: ["compass", "Research"],
  replay: ["git-compare-arrows", "Trace replay"],
  studies: ["flask-conical", "Studies"],
  history: ["history", "Run history"],
};
const btn = (a, title, icon = "", cls = "soft", v = "", more = "") =>
  `<button type="button" class="${cls}" data-a="${a}" data-v="${esc(v)}" ${more}>${icon ? ic(icon) : ""}${title}</button>`;
const badge = (title, tone = "", i = "") =>
  `<span class="badge ${tone}">${i ? ic(i, 14) : ""}${title}</span>`;
const fmt = (v) => (v / 1000).toFixed(1) + "s",
  date = (t) =>
    new Date(t).toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
const tip = (t) => `<span class="muted">${t}</span>`;
const iconBtn = (a, label, i, v) =>
  btn(a, "", i, "icon", v, `aria-label="${label}" title="${label}"`);
const options = (o, key) =>
  Object.entries(o)
    .map(
      ([k, v]) =>
        `<option value="${k}" ${k == key ? "selected" : ""}>${esc(v)}</option>`,
    )
    .join("");
function waves() {
  let html = "";
  for (let i = 0; i < 68; i++) {
    let k = i / 67;
    html += `<path d="M0 ${80 + k * 140} C260 ${280 - k * 140},300 ${-120 + 380 * k},560 ${92 + 40 * k} S790 ${240 - 360 * k},1030 ${20 + k * 180}" stroke="hsl(${252 + 57 * k},63%,${67 + 6 * k}%)" fill="none" opacity=".44" stroke-width=".95"/>`;
  }
  $("#waves").innerHTML = html;
}
async function api(url, body) {
  let response = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          headers: {
            "content-type": "application/json",
            "X-VetoQuill": "local",
          },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!response.ok) {
    let d = await response.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string"
        ? d.detail
        : "Request failed. Check the local server.",
    );
  }
  return response.json();
}
function toast(t) {
  clearTimeout(toastTimer);
  $("#notice").textContent = t;
  $("#notice").classList.add("on");
  toastTimer = setTimeout(() => $("#notice").classList.remove("on"), 4800);
}
function dialog(title, body) {
  modal.innerHTML = `<div class="head"><h2>${title}</h2>${iconBtn("close", "Close", "x")}</div>${body}`;
  if (!modal.open) modal.showModal();
}
const hero = (t, s) => `<div class="hero"><h1>${t}</h1><p>${s}</p></div>`;
function render() {
  $("nav").innerHTML = Object.entries(pages)
    .map(
      ([k, [i, title]]) =>
        `<a href="#${k}" class="${tab === k ? "active" : ""}">${ic(i)}${title}</a>`,
    )
    .join("");
  $("#status").innerHTML =
    btn(
      "config",
      `<span class="dot ${info.dsn ? "green" : ""}"></span>${info.dsn ? "Sentry configured" : "Local mode"}`,
      "",
      "plain",
    ) + iconBtn("config", "Settings and integration", "settings");
  if (tab === "research") workspace();
  if (tab === "history") historyPage();
  if (tab === "replay") replayPage();
  if (tab === "studies") studies();
}
function workspace() {
  const c = info.cases[code];
  el.innerHTML =
    hero(
      "Research workspace",
      "Inspect the evidence behind an answer and test which sources actually matter.",
    ) +
    `<section class="panel question">
 <div class="qrow">${ic("search", 22)}<textarea rows="1" id="ask" placeholder="Ask about this collection…" autocomplete="off" aria-label="Ask about the selected archive" maxlength="350" class="questionText">${esc(custom || c.question)}</textarea>${iconBtn("choose", "Choose a question", "chevron-down")}</div>
 <div class="toolbar"><div class="selectors">
 ${btn("choose", esc(c.title) + ic("chevron-down", 14), "archive", "selector")}
 <label class="selector">${ic("layers")}${info.policies[policy]}${ic("chevron-down", 14)}<select aria-label="Retrieval policy" id="policy">${options(info.policies, policy)}</select></label>
 </div>${btn("run", busy ? "Researching…" : "Run research", busy ? "loader-circle" : "play", "primary " + (busy ? "spin" : ""), "", busy ? "disabled" : "")}</div></section>`;
  resizeQuestion();
  if (busy) {
    el.innerHTML += `<section class="panel blank"><span class="spin">${ic("loader-circle", 30)}</span><h2>Checking the archive</h2><p>The local model is selecting sources, comparing passages and checking citations.</p></section>`;
    return;
  }
  if (!r) {
    el.innerHTML += `<section class="panel blank">${ic("book-open", 35)}<h2>Ready to investigate</h2><p>${c.docs.length} saved records · ${info.model} · ${info.policies[policy]}</p>${btn("run", "Start research", "play", "primary")}</section>`;
    return;
  }
  el.innerHTML += `<div class="meta"><span>${ic("history", 15)} ${r.recorded ? "Bundled recording" : "Stored run"} · Agent v${esc(r.prompt_version)} · ${date(r.created)}</span> <span>${esc(r.model)} · ${info.policies[r.policy]}${r.exclude ? " · Excluding " + r.exclude : ""}</span></div>`;
  if (r.error) {
    el.innerHTML += `<div class="panel blank"><h2>Research interrupted</h2><p>${esc(r.error)}</p>${btn("run", "Retry", "refresh-cw")}</div>`;
    return;
  }
  if (base) el.innerHTML += comparison();
  el.innerHTML += `<div class="grid"><section class="panel brief">
 <div class="head"><h2>${ic("sparkles", 20)}Research brief</h2>${grade(r)}</div>
 <div class="answer"><h3>${answer(r)}${r.verdict === "insufficient" ? "" : "."}</h3>
 ${explanation(r)}
 <div class="quoteList">${r.quotes.map((q) => `<button data-a="source" data-v="${q.id}" class="quote"><b>${q.id}</b><span>“${esc(q.quote)}”</span>${ic("arrow-up-right", 15)}</button>`).join("")}</div></div>
 ${metrics(r)}
 <div class="actions">${info.version && r.prompt_version !== info.version ? btn("run", "Run current agent", "play", "tinted") : btn("shortcut", r.policy === "P0" ? "Test shortcut" : r.policy === "P1" ? "Try verified aliases" : "Compare baseline", "git-branch", "tinted")}${btn("export", "Export run", "download", "plain small")}</div></section>
 <section class="panel evidence"><div class="head"><h2>${ic("files", 20)}Source evidence</h2>${badge(r.docs.length + " records")}</div>
 ${r.docs.map(sourceRow).join("")}
 <div class="hint">${ic("info", 16)}<span>${code.startsWith("D6") ? "Python documentation · Saved extracts" : "Simulated collection · Frozen archive"}<br>Open a source to replay without it.</span></div>
 </section></div>${tracePanel(r)}`;
}
function grade(x) {
  return x.grade.passed === null
    ? badge("Unreviewed", "violet", "info")
    : x.grade.passed
      ? badge("Verified", "good", "circle-check")
      : badge(x.error ? "Failed" : "Check failed", "bad", "triangle-alert");
}
function answer(x) {
  return (
    { yes: "Yes", no: "No", quoted: "Source evidence", insufficient: "Insufficient evidence" }[
      x.verdict
    ] || "Unavailable"
  );
}
function explanation(x) {
  if (x.custom)
    return `<p>${esc(x.summary)}</p><p class="small">Custom question · Check the cited passages before relying on this answer.</p>`;
  let cite = x.docs.filter((d) => x.quotes.some((q) => q.id == d.id));
  let scope = cite.map((d) => d.title).join(" and ");
  let msg =
    x.verdict == "insufficient"
      ? "The available records are missing the applicable rule or disagree."
      : scope
        ? "Based on " + esc(scope) + "."
        : "The answer has no supporting citation.";
  if (
    x.question.startsWith("Can I bring") &&
    x.grade.passed &&
    x.verdict !== "insufficient"
  ) {
    msg = `Tripods are <strong>${x.verdict == "yes" ? "allowed" : "prohibited"}</strong> at the evening session. The session policy takes precedence over the general visitor guidelines.`;
  }
  return (
    `<p>${msg}</p>` +
    (x.guard && (x.proposed !== x.verdict || x.verdict === "insufficient")
      ? `<p class="trial-meta">${esc(x.guard)}${x.proposed !== x.verdict ? " · Model draft changed from " + esc(x.proposed) + " to " + esc(x.verdict) : ""}</p>`
      : "") +
    (!x.grade.passed
      ? `<div class="warning">${esc(x.grade.reasons.join(" · "))}</div>`
      : "")
  );
}
function sourceRow(d) {
  const cited = r.quotes.some((q) => q.id === d.id),
    mirror =
      d.alias &&
      r.docs.some(
        (x) =>
          x.alias === d.alias &&
          x.id !== d.id &&
          x.title.length < d.title.length,
      );
  return `<button class="source ${cited ? "cited" : ""}" data-a="source" data-v="${d.id}"><b>${d.id}</b><span class="sinfo"><strong>${esc(d.title)}</strong><small>${esc(d.scope)} · ${esc(d.issuer)}</small></span>
 ${d.action !== "read" ? badge(d.action, "bad") : cited ? badge("Cited", "violet") : mirror ? badge("Mirror") : badge("Read")}${ic("chevron-right", 16)}</button>`;
}
function metrics(x) {
  return `<div class="metrics">${[
    ["clock-3", "Latency", fmt(x.ms)],
    ["coins", "Tokens", (x.input + x.output).toLocaleString()],
    [
      "workflow",
      "Tool calls",
      x.spans.filter((s) => s.op === "gen_ai.execute_tool").length,
    ],
    ["cpu", "API cost", "$0.00"],
  ]
    .map(
      ([i, k, v]) =>
        `<div><small>${ic(i, 14)}${k}</small><strong>${v}</strong></div>`,
    )
    .join("")}</div>`;
}
function comparison() {
  const ids = (x) => x.docs.filter((d) => d.action === "read").map((d) => d.id);
  const change = r.input - base.input;
  const retained = (x) => ids(x).join(", ") || "None";
  const lost = ids(base).filter((i) => !ids(r).includes(i));
  const gained = ids(r).filter((i) => !ids(base).includes(i));
  return `<section class="panel compare"><div class="head"><h2>${ic("git-compare-arrows")}Replay comparison</h2>${iconBtn("dismiss", "Hide comparison", "x")}</div><div class="pair">${[base, r].map((x, i) => `<article>${tip((i ? "Replay · " : "Original · ") + info.policies[x.policy])} <h2>${answer(x)} ${grade(x)}</h2>Read ${retained(x)} · ${x.input} input tokens · ${fmt(x.ms)} ${btn("showtrace", "Trace", "activity", "plain small", x.id)}</article>`).join("")}</div><div class="reason">${r.custom ? badge("Unreviewed") : !r.grade.passed ? badge("Vetoed", "bad", "shield-alert") : badge("Checked", "good", "check")} ${lost.length ? "Removed " + lost.join(", ") + ". " : ""}${gained.length ? "Restored " + gained.join(", ") + ". " : ""}${change > 0 ? "+" : ""}${change} input tokens. ${esc(r.grade.reasons.join(" · "))} ${btn("revert", "Back to original", "rotate-ccw", "plain small")}</div></section>`;
}
const signal = (x) =>
  ({
    local: "Local spans",
    pending: "Awaiting Sentry",
    sent: "Submission attempted",
    confirmed: "Sentry confirmed",
    unconfirmed: "Unconfirmed",
    failed: "Incomplete trace",
  })[x.telemetry];
function tracePanel(x) {
  return `<section class="panel trace"><div class="head"><h2>${ic("activity", 20)}Execution trace</h2><div class="end">${badge(signal(x), x.telemetry === "confirmed" ? "good" : "")}${btn("trace", "Inspect trace", "arrow-up-right", "plain small")}</div></div>
 <div class="timeline">${x.spans
   .filter((s) => s.op === "gen_ai.chat" || s.op === "gen_ai.execute_tool")
   .map(
     (s, i) =>
       `<button data-a="trace" class="step"><span>${ic(s.op === "gen_ai.chat" ? "sparkles" : "workflow", 16)}${esc(s.data["vq.phase"] || s.name.split(" ")[1])}</span><div class="bar"><div style="width:${Math.min(100, Math.max(4, (100 * s.ms) / x.ms))}%"></div></div><small>${s.ms < 1000 ? s.ms + "ms" : fmt(s.ms)}</small></button>`,
   )
   .join("")}</div></section>`;
}
function traceDialog(x) {
  dialog(
    "Execution trace",
    `<p>${badge(signal(x))} ${x.input} input · ${x.output} output tokens · ${fmt(x.ms)}</p>
 <code>${x.trace || ""}</code><p>Local inference has no API charge. Hardware and power costs are unmeasured.</p>
 ${info.org && x.trace && x.telemetry !== "local" && (!(x.recorded || recorded.includes(x)) || info.org === "vetoquill") ? `<a class="soft" href="https://${encodeURIComponent(info.org)}.sentry.io/explore/traces/trace/${x.trace}/" target="_blank" rel="noopener">Open Sentry ${ic("external-link")}</a>` : ""}
 ${info.read && !x.recorded && ["sent", "unconfirmed", "pending"].includes(x.telemetry) ? btn("verify", "Check Sentry", "refresh-cw", "soft", x.id) : ""}
 ${x.spans.map((s) => `<details><summary>${esc(s.name)} <small>${s.ms} ms</small></summary><code>${s.op} · ${s.span}</code><pre>${esc(JSON.stringify(s.data, null, 2))}</pre></details>`).join("")}`,
  );
}
function choose() {
  dialog(
    "Choose an investigation",
    `<p>20 saved cases · Change a single detail to test the answer.</p>` +
      Object.values(info.cases)
        .map((c) =>
          btn(
            "case",
            `<span>${esc(c.title)}<small>${esc(c.question)}</small></span>${badge(c.id, c.id === code ? "violet" : "")}`,
            "",
            "row",
            c.id,
          ),
        )
        .join(""),
  );
}
function detail(id) {
  let d = r.docs.find((x) => x.id == id);
  const decision = r.spans.find((s) => s.name === "decide " + id);
  const context = r.spans.find((s) => s.data["vq.phase"] === "Answer")?.data[
    "vq.context"
  ];
  dialog(
    esc(d.title),
    `<p>${badge(id, "violet")} ${esc(d.issuer)} · ${esc(d.scope)}</p><blockquote>“${esc(d.body)}”</blockquote>
 <p>${esc(d.reason || d.action)}${d.alias_of ? " · grouped with " + d.alias_of : ""}</p><code>${esc(d.path)}</code>
 <div class="provenance">
 <strong>Evidence path</strong><p>${decision ? "Requested → " + (d.action === "read" ? "Read → Delivered" : "Skipped") : d.action === "excluded" ? "Removed before search" : "Outside the requested batch"}</p>
 ${decision ? `<code>Decision span · ${decision.span}</code>` : ""}
 <p>Final model context · ${esc(context || "No records")}</p>
 </div>
 <p>Snapshot ${r.snapshot} · Revision ${d.revision}</p>
 <p>${esc(info.cases[code].rule)}</p>
 <div class="toolbar">${btn("trace", "Inspect trace", "activity")}${r.docs.length > 1 ? btn("exclude", d.action === "excluded" ? "Restore source" : "Replay without " + id, "git-branch", "primary", d.action === "excluded" ? "" : id) : ""}</div>
 <p>Each replay starts from the original archive, with at most one record removed.</p>`,
  );
}
function config() {
  dialog(
    "Model and tracing",
    `<h3>${esc(info.model)}</h3><p>Inference runs locally with Ollama. The question and archive stay on this machine. Sentry receives span metadata when enabled.</p>
 <h2>${ic("activity")}Sentry ${badge(info.dsn ? "Configured" : "Local only", info.dsn ? "good" : "")}</h2>
 <p>${info.read ? "Trace readback configured. Check each run for confirmation." : "Set SENTRY_DSN for ingestion. For readback add the organization and project slugs, then use the signed-in CLI or a project:read token."}</p>
 <p>Edit the private .env file and reload the Sentry settings. Earlier local runs remain local.</p>
 <p>${btn("reload", "Reload Sentry settings", "refresh-cw")}</p>
 <h2>${ic("shield-check")}Active policy</h2><p>${info.policies[info.active]} · Archive ${info.archive}</p>
 ${info.active === "P2" ? btn("restore", "Restore previous policy", "rotate-ccw") : ""}
 ${info.history.map((h) => `<p>${date(h.time * 1000)} · ${esc(h.policy)} · ${esc(h.reason)}</p>`).join("")}`,
  );
}
async function execute(p = policy, exclude = "", replay = false) {
  if (busy) return;
  if (replay && info.version && r?.prompt_version !== info.version) {
    toast(
      "Run research with the current agent before comparing older results.",
    );
    return;
  }
  modal.close();
  const old = r;
  if (!replay) {
    const q = $("#ask")?.value.trim();
    if (!q) {
      toast("Enter a question first.");
      return;
    }
    custom = q && q !== info.cases[code].question ? q : "";
  }
  busy = true;
  render();
  try {
    let next = await api("runs", {
      case: code,
      question: custom,
      policy: p,
      exclude,
      parent: replay && old ? old.id : "",
    });
    r = next;
    base = replay ? old : null;
    policy = p;
    runs = await api("runs");
    if (r.telemetry === "pending") pollRun(r.id).catch((e) => toast(e.message));
  } finally {
    busy = false;
    render();
  }
}
async function pollRun(id) {
  for (let i = 0; i < 36; i++) {
    await new Promise((s) => setTimeout(s, 4500));
    if (r?.id !== id || tab !== "research") return;
    const x = await api("runs/" + id);
    if (x.telemetry !== "pending" && r?.id === id) {
      r = x;
      if (tab === "research" && $("#ask")?.value.trim() === x.question) {
        const panel = el.querySelector(".panel.trace");
        if (panel) panel.outerHTML = tracePanel(x);
      }
      return;
    }
  }
}
function historyPage() {
  el.innerHTML =
    hero(
      "Run history",
      "Revisit saved answers, source decisions and model traces.",
    ) +
    `<div class="panel listing"><div class="head"><h2>${ic("history")}${runs.length === 500 ? "500 most recent" : runs.length + " saved"} runs</h2><label class="selector">${ic("filter")}${info.policies[filter] || "All policies"} ${ic("chevron-down", 14)}<select aria-label="Filter policies" id="filter">${options({ "": "All policies", ...info.policies }, filter)}</select></label></div>${
      runs
        .filter((x) => !filter || x.policy === filter)
        .map(
          (x) =>
            `<button class="row" data-a="open" data-v="${x.id}"><div>${esc(x.custom ? x.question : x.title)} ${x.exclude ? " · without " + x.exclude : ""}<small>${date(x.created)} · ${info.policies[x.policy]} · ${x.input + x.output} tokens · ${fmt(x.ms)} · ${signal(x)}</small></div>${grade(x)}${ic("chevron-right")}</button>`,
        )
        .join("") || "<p>No matching runs.</p>"
    }</div>`;
}
// Maximum for the bundled archive, including the conditional adoption checks.
const spanBudget = { 0: 140, 1: 665, 3: 2031 };
function studyCost(n) {
  const spans = spanBudget[n];
  return `Up to ${spans.toLocaleString("en-US")} spans · ${(spans / 50000).toFixed(4)}% of the free monthly allowance`;
}
function studies() {
  let s = study,
    doing = s?.status === "running",
    done = s?.runs.length,
    confirmed = s?.runs.filter((x) => x.telemetry === "confirmed").length,
    local = s?.runs.filter((x) => x.telemetry === "local").length;
  const trialOpen = el.querySelector("details.trials")?.open;
  const decisionOpen = el.querySelector("details.decision")?.open ?? true;
  el.innerHTML =
    hero(
      "Policy studies",
      "Test retrieval shortcuts on matched questions before changing the active policy.",
    ) +
    `<div class="panel"><div class="head"><h2>${ic("flask-conical")}Experiment lab</h2>${badge("Active · " + info.policies[info.active], "violet")}</div>
 <p>Compare full retrieval, first path and verified aliases using ${esc(info.model)}. The study measures input tokens per verified answer, with a 10% savings target.</p>
 <div class="toolbar">${btn("newstudy", "New study", "plus", "primary", "", info.busy ? "disabled" : "")}${info.studies.length ? `<label class="selector">${ic("history")}Study ${s?.id.slice(0, 7)} ${ic("chevron-down")}<select id="study" aria-label="Study">${options(Object.fromEntries(info.studies.map((k) => [k, k])), s?.id)}</select></label>` : ""}</div></div>`;
  if (!s) return;
  const recheckable =
    !doing &&
    s.status !== "recorded" &&
    info.read &&
    s.runs.some((x) =>
      ["pending", "unconfirmed", "sent"].includes(x.telemetry),
    );
  const canResume =
    ["paused", "failed"].includes(s.status) && s.compatible !== false;
  el.innerHTML += `<section class="panel stack"><div class="head"><h2>${done} / ${s.total} runs ${badge(s.status)}</h2>${doing ? btn("pause", "Pause", "circle-pause") : canResume ? btn("resume", s.status === "failed" ? "Retry & resume" : "Resume", "play", "soft", "", info.busy ? "disabled" : "") : btn("report", "Export study", "download")}</div>
 <progress aria-label="Trials completed" value="${done}" max="${s.total}"></progress>
 <div class="report-heading"><span>Agent v${esc(s.version || "2")} · ${s.confirmed_spans || 0} confirmed spans · ${s.status === "recorded" ? "Bundled evidence" : s.compatible === false ? "Archived version" : doing && done === s.total ? "Waiting for Sentry" : "Matched trials"}</span>
 ${!doing && s.n === 3 && ["complete", "recorded"].includes(s.status) ? badge(s.denials.length ? "Candidate held back" : "Checks complete", "violet") : ""}</div>
 <div class="toolbar">${local === done && done ? badge("Local recording") : badge(`${confirmed} / ${done} traces confirmed`, confirmed && confirmed === done ? "good" : "violet")}${local ? tip(`${local} local runs`) : info.dsn && doing ? tip(studyCost(s.n)) : ""}</div>
 ${recheckable ? btn("checkstudy", info.busy ? "Waiting for checks…" : "Recheck missing traces", "refresh-cw", "soft", "", info.busy ? "disabled" : "") : ""}
 ${s.attempts?.length ? `<details><summary>${s.attempts.length} interrupted attempts outside the results</summary>${s.attempts.map((x) => btn("open", esc(x.case + " · " + x.policy + " · " + x.error), "", "row", x.id)).join("")}</details>` : ""}
 ${["complete", "recorded"].includes(s.status) && s.n === 3 && s.denials.length ? `<div class="reason decision-note">${badge("Decision", "violet")} ${esc(s.denials.join(" "))}</div>` : ""}
 <div class="overflow"><table><thead><tr><th>Policy</th><th>Verified</th><th>Pairs</th><th>Lost</th><th>Input / pass</th><th>Median</th><th>P95</th></tr></thead><tbody>${Object.entries(
   s.stats,
 )
   .map(
     ([p, x]) =>
       `<tr><td>${info.policies[p]}</td><td><span class="ratio"><i style="width:${(100 * x.ok) / Math.max(1, x.count)}%"></i></span> ${x.ok}/${x.count}</td><td>${x.pairs_ok}/${x.pairs}</td><td>${x.lost}</td><td>${x.per ?? "—"}</td><td>${fmt(x.median)}</td><td>${x.p95 ? fmt(x.p95) : "—"}</td></tr>`,
   )
   .join("")}</tbody></table></div>
 <details class="decision" ${decisionOpen ? "open" : ""}><summary>${doing ? "Evaluation in progress" : s.status === "adopted" ? "Adoption approved" : "Trace review"} · ${s.proposals.length} source group${s.proposals.length === 1 ? "" : "s"}</summary>${(doing ? ["Results are provisional until all traces are checked."] : ["complete", "recorded"].includes(s.status) && s.n === 3 ? [] : s.denials).map((d) => `<p>${esc(d)}</p>`).join("")}${s.proposals.map((p) => `<p>${p.bytes} repeated bytes across ${p.runs.length} runs · ${p.alias ? "Test scoped grouping" : "Review path grouping"}</p><details><summary>Inspect ${p.spans.length} matching spans</summary><code>${p.spans.join(", ")}</code></details>`).join("")}</details>
 <details class="trials" ${trialOpen ? "open" : ""}><summary>All trial records</summary>${s.runs.map((x) => btn("open", `${x.case} · ${x.policy} · Trial ${x.trial} · ${signal(x)} ${badge(x.passed ? "Passed" : "Failed", x.passed ? "good" : "bad")}`, "", "row", x.id)).join("")}</details></section>`;
}
async function refreshStudy(id) {
  clearTimeout(studyTimer);
  if (tab !== "studies") return;
  info = await api("info");
  study =
    id || info.studies.length
      ? await api("studies/" + (id || info.studies[0]))
      : null;
  if (tab !== "studies") return;
  render();
  if (info.busy)
    studyTimer = setTimeout(
      () => refreshStudy(study?.id).catch((e) => toast(e.message)),
      5000,
    );
}
function exportData(obj) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" }),
  );
  a.download = "vetoquill-" + obj.id + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
async function route() {
  modal.close();
  const key = location.hash.slice(1);
  tab = Object.hasOwn(pages, key) ? key : "research";
  if (tab === "studies") return refreshStudy();
  if (tab === "replay" && !recorded.length) {
    render();
    try {
      recorded = await api("replay");
    } catch (error) {
      el.innerHTML =
        '<section class="panel stack">Recorded traces unavailable. Restart the updated app with the evidence folder installed.</section>';
      toast(error.message);
      return;
    }
  }
  if (tab === "history") runs = await api("runs");
  render();
}
async function show(x) {
  custom = x.custom ? x.question : "";
  r = x;
  policy = x.policy;
  code = x.case;
  base = x.parent ? await api("runs/" + x.parent) : null;
  location.hash = "research";
  tab = "research";
  render();
  window.scrollTo(0, 0);
}
const actions = {
  reload: async () => {
    modal.close();
    info = await api("settings/reload", {});
    render();
    toast(
      info.dsn
        ? "Sentry configured. Start a new run to verify ingestion."
        : "No DSN found. Still in local mode.",
    );
  },
  stage: (i) => {
    stage = Number(i);
    replayPage();
    document
      .querySelector('.chapter[aria-pressed="true"]')
      .focus({ preventScroll: true });
  },
  recordedtrace: () => traceDialog(recorded[stage]),
  close: () => modal.close(),
  config,
  choose,
  source: detail,
  run: () => execute(),
  case: async (v) => {
    modal.close();
    custom = "";
    code = v;
    policy = info.active;
    base = null;
    const old = runs.find(
      (x) =>
        !x.custom &&
        x.case === v &&
        x.policy === policy &&
        !x.exclude &&
        !x.error,
    );
    r = old ? await api("runs/" + old.id) : null;
    render();
  },
  shortcut: () => execute({ P0: "P1", P1: "P2", P2: "P0" }[r.policy], "", true),
  exclude: (v) => execute(r.policy, v, true),
  trace: () => traceDialog(r),
  showtrace: async (v) => traceDialog(await api("runs/" + v)),
  dismiss: () => {
    base = null;
    render();
  },
  revert: () => show(base),
  export: () => exportData(r),
  report: () => exportData(study),
  open: async (v) => show(await api("runs/" + v)),
  verify: async (v) => {
    toast("Checking Sentry…");
    const x = await api("runs/" + v + "/verify", {});
    if (r?.id === v) r = x;
    traceDialog(x);
    render();
  },
  newstudy: () =>
    dialog(
      "Start a policy study",
      `<p>Runs execute one at a time on this computer. Only a full study with confirmed Sentry traces can activate verified aliases.</p>
       ${[
         "Quick check · 4 cases × 3 policies",
         "Reduced · 20 cases × 3 policies",
         "Full · 20 cases × 3 policies × 3 repeats",
       ]
         .map((t, i) => {
           const n = [0, 1, 3][i];
           const cost = info.dsn
             ? `<br><small class="muted">${studyCost(n)}</small>`
             : "";
           return btn("batch", `<span>${t}${cost}</span>`, "play", "row", n);
         })
         .join("")}
       <p>${info.dsn ? "Estimates assume 5 million spans per month and include possible follow-up checks. Other project usage is excluded." : "Sentry is disconnected. These runs will stay local."}</p>`,
    ),
  batch: async (v) => {
    modal.close();
    const x = await api("studies?n=" + v, {});
    await refreshStudy(x.id);
  },
  pause: async () => {
    await api("pause", {});
    toast("Pausing after this run.");
  },
  checkstudy: async () => {
    const x = await api("studies/" + study.id + "/verify", {});
    toast("Checking " + x.count + " existing traces in Sentry.");
    await refreshStudy(study.id);
  },
  resume: async () => {
    await api("studies?resume=" + study.id, {});
    await refreshStudy(study.id);
  },
  restore: async () => {
    info = await api("restore", {});
    modal.close();
    render();
    toast("Full retrieval restored.");
  },
};
document.addEventListener("keydown", (e) => {
  if (e.target.id === "ask" && e.key === "Enter" && !busy) {
    e.preventDefault();
    execute().catch((err) => toast(err.message));
  }
});
function resizeQuestion() {
  const a = $("#ask");
  if (!a) return;
  a.style.height = "auto";
  a.style.height = a.scrollHeight + "px";
}
window.addEventListener("resize", resizeQuestion);
document.addEventListener("input", (e) => {
  if (e.target.id === "ask") {
    resizeQuestion();
    let dirty =
      e.target.value.trim() !== (r?.question || info.cases[code].question);
    document
      .querySelectorAll(".meta,.grid,.trace,.compare")
      .forEach((node) => (node.hidden = dirty));
  }
});
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-a]");
  if (!b) return;
  try {
    if (busy && !["config", "close"].includes(b.dataset.a)) {
      toast("Wait for this run to finish.");
      return;
    }
    await actions[b.dataset.a](b.dataset.v);
  } catch (err) {
    toast(err.message);
  }
});
document.addEventListener("change", async (e) => {
  const id = e.target.id,
    v = e.target.value;
  if (id === "policy") {
    if (busy) return;
    custom =
      $("#ask").value.trim() === info.cases[code].question
        ? ""
        : $("#ask").value.trim();
    policy = v;
    base = null;
    let prev = runs.find(
      (x) =>
        !custom &&
        !x.custom &&
        x.policy === v &&
        x.case === code &&
        !x.error &&
        !x.exclude,
    );
    r = prev ? await api("runs/" + prev.id) : null;
    render();
  }
  if (id === "filter") {
    filter = v;
    historyPage();
  }
  if (id === "study") await refreshStudy(v);
});
modal.addEventListener("click", (e) => {
  if (e.target === modal && e.clientX < modal.getBoundingClientRect().left)
    modal.close();
});
window.addEventListener("hashchange", route);
async function init() {
  waves();
  [info, runs] = await Promise.all([api("info"), api("runs")]);
  policy = info.active;
  let latest = runs.find(
    (x) =>
      !x.custom &&
      x.case === code &&
      x.policy === policy &&
      !x.exclude &&
      !x.error,
  );
  if (latest) r = await api("runs/" + latest.id);
  await route();
  if (r?.telemetry === "pending" && !info.busy)
    pollRun(r.id).catch((e) => toast(e.message));
}
init().catch((e) => toast(e.message));
