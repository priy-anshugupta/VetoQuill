"""Matched study protocol. No evidence returned by the agent can change the answer key."""

from math import ceil
from statistics import median

from vetoquill.archive import CASES, POLICIES
from vetoquill.engine import proposal


def protocol(n):
    keys = ["D1b", "D1a", "D2b", "D2a"] if n == 0 else list(CASES)
    for i in range(max(n, 1)):
        for j, key in enumerate(keys):
            for k in range(3):
                yield key, "P" + str((i + j + k) % 3), i + 1


def summarize(rows, n):
    summary = {}
    for p in POLICIES:
        batch = [r for r in rows if r["policy"] == p]
        times = sorted(r["ms"] for r in batch)
        success = sum(r["grade"]["passed"] for r in batch)
        inputs = sum(r["input"] for r in batch)
        keys = {(r["case"], r["trial"]): r["grade"]["passed"] for r in batch}
        pairs = [
            v and keys[(k[:-1] + "b", i)]
            for (k, i), v in keys.items()
            if k.endswith("a") and (k[:-1] + "b", i) in keys
        ]
        summary[p] = {
            "count": len(times),
            "ok": success,
            "pairs": len(pairs),
            "pairs_ok": sum(pairs),
            "lost": sum(len(r["grade"]["lost"]) for r in batch),
            "inputs": inputs,
            "outputs": sum(r["output"] for r in batch),
            "per": round(inputs / success, 2) if success else None,
            "median": median(times) if times else 0,
            "p95": times[ceil(0.95 * len(times)) - 1] if len(times) >= 20 else None,
        }
    return summary


def gates(rows, n):
    summary = summarize(rows, n)
    base = summary["P0"]
    new = summary["P2"]
    plan = proposal(rows)
    denials = []
    if n != 3:
        denials.append("Only the full 180-run study permits adoption.")
    if sorted((r["case"], r["policy"], r["trial"]) for r in rows) != sorted(
        protocol(n)
    ):
        denials.append("Incomplete paired trials.")
    if any(r["telemetry"] != "confirmed" or r.get("error") for r in rows):
        denials.append("All traces must reconcile with Sentry.")
    if len({r.get("trace") for r in rows if r.get("trace")}) != len(rows):
        denials.append("Every trial must have its own trace ID.")
    if not any(g["alias"] for g in plan):
        denials.append("No repeated alias group confirmed in two baseline traces.")
    if len({(r.get("responded"), r.get("prompt_version")) for r in rows}) != 1 or any(
        not r.get("input") or not r.get("output") for r in rows
    ):
        denials.append("Model versions or usage incomplete.")
    passed = {
        (r["case"], r["trial"])
        for r in rows
        if r["policy"] == "P0" and r["grade"]["passed"]
    }
    for r in rows:
        if r["policy"] != "P2":
            continue
        g = r["grade"]
        if (
            g["invalid"]
            or g["lost"]
            or (
                not g["passed"]
                and (
                    r["case"].startswith(("H", "D1", "D2"))
                    or (r["case"], r["trial"]) in passed
                )
            )
        ):
            denials.append("Evidence regression or failed required pair: " + r["case"])
            break
    if not base["per"] or not new["per"] or new["per"] > 0.9 * base["per"]:
        denials.append("Less than 10% input savings per verified answer.")
    if new["median"] > 1.1 * base["median"]:
        denials.append("Median latency rose over 10%.")
    return {"stats": summary, "denials": denials, "proposals": plan}
