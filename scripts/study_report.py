"""Export a study from SQLite without starting another worker or sending telemetry."""

import argparse
import json
import re
import sqlite3
import time
from pathlib import Path

from vetoquill.archive import CASES
from vetoquill.study import gates, protocol


def snapshot(ledger, study):
    with sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("BEGIN")
        config = db.execute(
            "SELECT n,status,revision FROM studies WHERE id=?", (study,)
        ).fetchone()
        if config is None:
            raise ValueError("Unknown study")
        n, status, revision = config
        rows = [
            json.loads(data)
            for (data,) in db.execute(
                "SELECT data FROM runs WHERE study=? ORDER BY rowid", (study,)
            )
        ]
        attempts = db.execute(
            "SELECT COUNT(*) FROM runs WHERE study=?", ("attempt-" + study,)
        ).fetchone()[0]
    verified = [r for r in rows if r["telemetry"] == "confirmed"]
    return {
        "id": study,
        "status": status,
        "revision": revision,
        "planned": len(list(protocol(n))),
        "recorded": len(rows),
        "interrupted_attempts": attempts,
        "agent_versions": sorted({r["prompt_version"] for r in rows}),
        "confirmed_runs": len(verified),
        "confirmed_spans": sum(len(r["spans"]) for r in verified),
        "distinct_traces": len({r["trace"] for r in rows if r.get("trace")}),
        **gates(rows, n),
        "trials": [
            {
                k: r.get(k)
                for k in (
                    "id",
                    "case",
                    "policy",
                    "trial",
                    "model",
                    "trace",
                    "telemetry",
                    "verdict",
                    "guard",
                    "proposed",
                    "context",
                    "grade",
                    "input",
                    "output",
                    "ms",
                    "error",
                )
            }
            for r in rows
        ],
    }


def bundle(ledger, report, target):
    if (
        report["status"] not in ("complete", "adopted", "rolled back")
        or report["recorded"] != 180
    ):
        raise ValueError("A finished full study is required.")
    with sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = [
            json.loads(d)
            for (d,) in db.execute(
                "SELECT data FROM runs WHERE study=? ORDER BY rowid", (report["id"],)
            )
        ]
    if any(
        r.get("custom")
        or r.get("exclude")
        or r["question"] != CASES[r["case"]]["question"]
        for r in rows
    ):
        raise ValueError("Only the fixed archive may be packaged.")
    if [r["id"] for r in rows] != [r["id"] for r in report["trials"]]:
        raise ValueError("Run list changed during export")
    target.write_text(
        json.dumps({"report": report, "runs": rows}, separators=(",", ":")),
        encoding="utf8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument(
        "--bundle",
        type=Path,
        help="Write a separate offline evidence file after completion",
    )
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{16}", args.study):
        parser.error("Expected a 16-character study ID")
    root = Path(__file__).resolve().parents[1]
    target = root / "local" / f"study-{args.study}.json"
    target.parent.mkdir(exist_ok=True)
    while True:
        data = snapshot(root / "runs.sqlite", args.study)
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf8")
        temp.replace(target)
        if not args.watch or data["status"] != "running":
            if args.bundle:
                bundle(root / "runs.sqlite", data, args.bundle)
            print(target, data["status"], data["confirmed_runs"], "confirmed")
            return
        time.sleep(15)


if __name__ == "__main__":
    main()
