"""Audit the offline evidence without a local database, Sentry credentials or Ollama."""

import json
from collections import Counter
from pathlib import Path

from vetoquill.archive import CASES, REVISION
from vetoquill.evaluator import evaluate
from vetoquill.study import gates, protocol


def verify_run(r):
    case = CASES[r["case"]]
    assert r["revision"] == REVISION and r["snapshot"] == case["snapshot"]
    assert not r.get("error") and r["question"] == case["question"] and not r["custom"]
    assert r["telemetry"] == "confirmed"
    assert len({s["span"] for s in r["spans"]}) == len(r["spans"])
    assert r["grade"] == evaluate(r)
    assert all(
        all(s[k] == v for k, v in d.items())
        for s, d in zip(r["docs"], case["docs"], strict=True)
    )
    chats = [s["data"] for s in r["spans"] if s["op"] == "gen_ai.chat"]
    assert [s["vq.phase"] for s in chats] == ["Plan", "Select", "Answer"]
    assert [s["name"] for s in r["spans"] if s["op"] == "gen_ai.execute_tool"] == [
        "execute_tool search_archive",
        "execute_tool read_sources",
    ]
    assert sum(s["gen_ai.usage.input_tokens"] for s in chats) == r["input"]
    assert sum(s["gen_ai.usage.output_tokens"] for s in chats) == r["output"]
    reads = {d["id"] for d in r["docs"] if d["action"] == "read"}
    assert (
        reads
        == {s["id"] for s in r["confirmed_reads"]}
        == set(chats[-1]["vq.context"].split(","))
    )
    assert {s["span"] for s in r["confirmed_reads"]} == {
        s["span"] for s in r["spans"] if s["op"] == "vq.source.read"
    }
    if "context" in r:
        assert ",".join(r["context"]) == chats[-1]["vq.context"]
        check = r["spans"][-1]["data"]
        assert check["vq.verdict"] == r["verdict"]
        assert check["vq.proposed"] == r["proposed"]
        assert check["vq.result"] == ("pass" if r["grade"]["passed"] else "fail")


def audit(root):
    if not __debug__:
        raise RuntimeError("Run without Python optimization flags.")
    original = json.loads((root / "sentry-confirmed.json").read_text(encoding="utf8"))
    assert [(r["policy"], r["input"], r["verdict"]) for r in original] == [
        ("P0", 288, "no"),
        ("P1", 269, "yes"),
        ("P2", 279, "no"),
    ]
    data = json.loads((root / "final-study.json").read_text(encoding="utf8"))
    rows = data["runs"]
    report = data["report"]
    assert report["recorded"] == report["planned"] == report["confirmed_runs"] == 180
    assert [(r["case"], r["policy"], r["trial"]) for r in rows] == list(protocol(3))
    assert len({r["trace"] for r in rows + original}) == 183
    assert sum(len(r["spans"]) for r in rows) == report["confirmed_spans"]
    for r in original + rows:
        verify_run(r)
    for k, v in gates(rows, 3).items():
        assert v == report[k], k
    for trial, r in zip(report["trials"], rows, strict=True):
        assert all(value == r.get(k) for k, value in trial.items())
    print(
        "Verified 3 historical runs and 180 matched trials against the packaged records."
    )
    print(
        "Draft changes by policy",
        dict(Counter(r["policy"] for r in rows if r["verdict"] != r["proposed"])),
    )
    print("Decision", report["status"], report["denials"])


if __name__ == "__main__":
    audit(Path(__file__).resolve().parents[1] / "evidence")
