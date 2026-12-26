"""Run a fresh, public-safe three-policy comparison against the configured project."""

import json
from pathlib import Path

from vetoquill import engine
from vetoquill import telemetry as tel


def main():
    if not tel.DSN:
        raise SystemExit("SENTRY_DSN missing. Edit .env and rerun this command.")
    tel.setup()
    import app

    parent = ""
    results = []
    for policy in ("P0", "P1", "P2"):
        r = engine.run("D1b", policy, parent=parent)
        if r.get("error"):
            raise SystemExit(r["error"])
        app.save(r)
        if tel.READABLE:
            app.confirm(r)
        parent = r["id"]
        print(
            policy,
            r["trace"],
            r["verdict"],
            r["input"],
            "input tokens",
            r["ms"],
            "ms",
            r["telemetry"],
            flush=True,
        )
        results.append(r)
    folder = Path("local")
    folder.mkdir(exist_ok=True)
    with (folder / "sentry-check.json").open("w", encoding="utf8") as file:
        json.dump(results, file, indent=2)
    if not tel.READABLE:
        raise SystemExit(
            "Delivery attempted. Confirm in Sentry manually. API credentials are incomplete."
        )
    if not all(x["telemetry"] == "confirmed" for x in results):
        raise SystemExit(
            "Some spans were not confirmed. Check project, region, permissions and ingestion delay. No promotion allowed."
        )
    print("Sentry confirmed all three runs. Capture screenshots in the Sentry UI.")


if __name__ == "__main__":
    main()
