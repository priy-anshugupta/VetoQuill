"""Local-only VetoQuill server. Run as one worker."""

import json
import os
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from vetoquill import engine
from vetoquill import telemetry as tel
from vetoquill.archive import CASES, POLICIES, REVISION
from vetoquill.study import gates, protocol

ROOT = Path(__file__).parent
DB = os.getenv("VQ_DB", str(ROOT / "runs.sqlite"))
tel.setup()
app = FastAPI(docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
lock = threading.Lock()
jobs = threading.Lock()
abort = threading.Event()


@contextmanager
def db():
    con = sqlite3.connect(DB, timeout=15)
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, study TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS studies(id TEXT PRIMARY KEY, n INTEGER, status TEXT,revision TEXT);
        CREATE TABLE IF NOT EXISTS policies(revision TEXT, policy TEXT, reason TEXT, stamp REAL);
        UPDATE studies SET status='paused' WHERE status='running';
        """)
        if (
            "VQ_DB" not in os.environ
            and not c.execute("SELECT 1 FROM studies LIMIT 1").fetchone()
            and not c.execute("SELECT 1 FROM runs LIMIT 1").fetchone()
        ):
            import_recordings(c, ROOT / "evidence")


def import_recordings(c, folder):
    """Import bundled, read-only results. Never activate policies from a file."""
    for filename, n in [("pilot.json", 0), ("final-study.json", 3)]:
        path = folder / filename
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf8"))
        rows = data["runs"]
        if sorted((r["case"], r["policy"], r["trial"]) for r in rows) != sorted(
            protocol(n)
        ):
            continue
        if any(
            r["revision"] != REVISION
            or r.get("custom")
            or r.get("exclude")
            or r["question"] != CASES[r["case"]]["question"]
            for r in rows
        ):
            continue
        study_id = data["report"]["id"]
        c.execute(
            "INSERT INTO studies VALUES(?,?,'recorded',?)", (study_id, n, REVISION)
        )
        c.executemany(
            "INSERT INTO runs VALUES(?,?,?)",
            [(r["id"], study_id, json.dumps(dict(r, recorded=True))) for r in rows],
        )


init()


def get(id):
    with db() as c:
        row = c.execute("SELECT data FROM runs WHERE id=?", (id,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown run")
    return json.loads(row[0])


def save(r, study=""):
    with db() as c:
        c.execute("INSERT INTO runs VALUES(?,?,?)", (r["id"], study, json.dumps(r)))


def confirm(r):
    if r["telemetry"] not in ("pending", "unconfirmed"):
        return
    r["telemetry"] = "confirmed" if tel.readback(r) else "unconfirmed"
    with db() as c:
        # A late, failed lookup must never erase a successful concurrent check.
        changed = c.execute(
            "UPDATE runs SET data=? WHERE id=? AND json_extract(data,'$.telemetry')!='confirmed'",
            (json.dumps(r), r["id"]),
        ).rowcount
    if not changed:
        r.update(get(r["id"]))


def history():
    with db() as c:
        return [
            {"policy": p, "reason": r, "time": t}
            for p, r, t in c.execute(
                "SELECT policy,reason,stamp FROM policies WHERE revision=? ORDER BY rowid DESC",
                (REVISION,),
            )
        ]


def active():
    return (history() or [{"policy": "P0"}])[0]["policy"]


def activate(p, reason):
    with db() as c:
        c.execute(
            "INSERT INTO policies VALUES(?,?,?,?)", (REVISION, p, reason, time.time())
        )


@app.middleware("http")
async def local_only(req: Request, next):
    if req.method == "POST" and (
        req.headers.get("x-vetoquill") != "local"
        or req.headers.get("sec-fetch-site", "same-origin")
        not in ("same-origin", "none")
    ):
        return JSONResponse({"detail": "Use the local app."}, 403)
    # Keep archive queries, credentials, and request headers out of telemetry.
    try:
        res = await next(req)
    except Exception as exc:
        tel.report_failure(exc)
        raise
    res.headers["Cache-Control"] = "no-store"
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"
    )
    return res


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/replay")
def recorded_replay():
    """A read-only example. Recorded trials never enter the active ledger."""
    return FileResponse(ROOT / "evidence" / "sentry-confirmed.json")


@app.get("/api/captures/{index}")
def capture(index: int):
    files = (
        "01-baseline-agent-activity",
        "02-shortcut-skips-E",
        "03-shortcut-context",
        "04-verified-reads-E",
        "05-verified-context",
        "06-ai-agents-overview",
        "07-qwen-model",
        "08-read-sources-tool",
        "09-current-evidence-check",
    )
    if not 1 <= index <= len(files):
        raise HTTPException(404, "Unknown capture")
    return FileResponse(ROOT / "screenshots" / "Sentry" / (files[index - 1] + ".jpg"))


@app.get("/api/info")
def info():
    with db() as c:
        studies = [
            row[0]
            for row in c.execute(
                "SELECT id FROM studies WHERE revision=? ORDER BY rowid DESC",
                (REVISION,),
            )
        ]
    return {
        "model": engine.MODEL,
        "archive": REVISION,
        "version": engine.PROMPT_VERSION,
        "cases": CASES,
        "policies": POLICIES,
        "active": active(),
        "history": history(),
        "studies": studies,
        "dsn": bool(tel.DSN),
        "read": tel.READABLE,
        "busy": jobs.locked(),
        "org": tel.ORG if tel.DSN else "",
    }


@app.post("/api/settings/reload")
def reload_sentry():
    if jobs.locked() or not lock.acquire(False):
        raise HTTPException(409, "Wait for the model and study to finish first.")
    try:
        tel.reload_settings()
    except (OSError, ValueError, TypeError):
        raise HTTPException(400, "Check the DSN and Sentry API base in .env.") from None
    finally:
        lock.release()
    return info()


@app.get("/api/runs")
def listing():
    with db() as c:
        rows = c.execute(
            "SELECT data,study FROM runs ORDER BY rowid DESC LIMIT 500"
        ).fetchall()
    return [
        {
            **{
                k: v
                for k, v in r.items()
                if k not in ("docs", "spans", "confirmed_reads")
            },
            "study": s,
        }
        for data, s in rows
        if (r := json.loads(data))
    ]


@app.get("/api/runs/{id}")
def one(id: str):
    return get(id)


class Run(BaseModel):
    case: str
    question: str = Field(default="", max_length=350)
    policy: Literal["P0", "P1", "P2"] | None = None
    exclude: str = ""
    parent: str = ""
    id: str = Field(default_factory=engine.request_id, pattern="^[0-9a-f]{16}$")


@app.post("/api/runs")
def start(body: Run, bg: BackgroundTasks):
    if jobs.locked():
        raise HTTPException(409, "Pause the active study before running a new query.")
    if body.case not in CASES:
        raise HTTPException(400, "Unknown case")
    if body.parent:
        parent = get(body.parent)
        if parent.get("prompt_version") != engine.PROMPT_VERSION:
            raise HTTPException(
                409, "Run a new baseline before replaying older evidence."
            )
        if parent["snapshot"] != CASES[body.case]["snapshot"] or parent["question"] != (
            body.question or CASES[body.case]["question"]
        ):
            raise HTTPException(409, "Snapshot or question changed")
    if body.exclude and body.exclude not in [d["id"] for d in CASES[body.case]["docs"]]:
        raise HTTPException(400, "Unknown record")
    if body.exclude and len(CASES[body.case]["docs"]) < 2:
        raise HTTPException(400, "Keep at least one document in the archive.")
    if not lock.acquire(False):
        raise HTTPException(409, "Model busy. Retry when the current run finishes.")
    try:
        with db() as c:
            if c.execute("SELECT 1 FROM runs WHERE id=?", (body.id,)).fetchone():
                previous = get(body.id)
                if (
                    previous["case"],
                    previous["question"],
                    previous["policy"],
                    previous["exclude"],
                    previous["parent"],
                ) != (
                    body.case,
                    body.question or CASES[body.case]["question"],
                    body.policy or active(),
                    body.exclude,
                    body.parent,
                ):
                    raise HTTPException(
                        409, "Run ID is already assigned to a different request."
                    )
                return previous
        r = engine.run(
            body.case,
            body.policy or active(),
            body.exclude,
            body.parent,
            run_id=body.id,
            question=body.question,
        )
        save(r)
        bg.add_task(confirm, r)
        return r
    finally:
        lock.release()


@app.post("/api/runs/{id}/verify")
def verify(id: str):
    r = get(id)
    if r.get("recorded"):
        raise HTTPException(409, "Bundled recordings are read-only.")
    if not tel.READABLE or r["telemetry"] == "local":
        raise HTTPException(409, "Run with Sentry readback configured first.")
    if r["telemetry"] == "sent":
        r["telemetry"] = "pending"
    confirm(r)
    return r


def recheck(rows):
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(confirm, rows))
    finally:
        jobs.release()


@app.post("/api/studies/{id}/verify")
def verify_study(id: str, bg: BackgroundTasks):
    """Reconcile late-indexed spans. Never regenerate a run or change a policy."""
    if not tel.READABLE:
        raise HTTPException(409, "Enable Sentry readback first.")
    if not jobs.acquire(False):
        raise HTTPException(409, "Wait for the current study to finish.")
    try:
        _, state, rows = batch_rows(id)
        if state == "recorded":
            raise HTTPException(409, "Bundled recordings are read-only.")
        pending = [
            row
            for row in rows
            if not row.get("error")
            and row["telemetry"] in ("pending", "unconfirmed", "sent")
        ]
        for row in pending:
            row["telemetry"] = "pending"
        bg.add_task(recheck, pending)
        return {"count": len(pending)}
    except Exception:
        jobs.release()
        raise


def batch_rows(id):
    with db() as c:
        row = c.execute(
            "SELECT n,status FROM studies WHERE id=? AND revision=?", (id, REVISION)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown study")
        rows = [
            json.loads(x[0])
            for x in c.execute(
                "SELECT data FROM runs WHERE study=? ORDER BY rowid", (id,)
            )
        ]
    return (*row, rows)


def status(id, state):
    with db() as c:
        c.execute("UPDATE studies SET status=? WHERE id=?", (state, id))


@app.get("/api/studies/{id}")
def report(id: str):
    n, state, rows = batch_rows(id)
    details = gates(rows, n)
    with db() as c:
        attempts = c.execute(
            "SELECT data FROM runs WHERE study=? ORDER BY rowid", ("attempt-" + id,)
        ).fetchall()
    return dict(
        id=id,
        n=n,
        status=state,
        total=len(list(protocol(n))),
        version=rows[0].get("prompt_version") if rows else engine.PROMPT_VERSION,
        compatible=all(
            r.get("prompt_version") == engine.PROMPT_VERSION
            and r["model"] == engine.MODEL
            for r in rows
        ),
        confirmed_spans=sum(
            len(r["spans"]) for r in rows if r["telemetry"] == "confirmed"
        ),
        attempts=[
            {
                "id": a["id"],
                "case": a["case"],
                "policy": a["policy"],
                "error": a["error"],
            }
            for (data,) in attempts
            if (a := json.loads(data))
        ],
        runs=[
            {
                "id": r["id"],
                "case": r["case"],
                "trial": r["trial"],
                "policy": r["policy"],
                "passed": r["grade"]["passed"],
                "telemetry": r["telemetry"],
                "trace": r["trace"],
                "input": r["input"],
                "output": r["output"],
                "ms": r["ms"],
                "verdict": r["verdict"],
                "reasons": r["grade"]["reasons"],
            }
            for r in rows
        ],
        **details,
    )


def work(id):
    # Wait for indexing off the inference path. Only one model call runs at once.
    checks = ThreadPoolExecutor(max_workers=2)
    queued = []
    try:
        n, _, rows = batch_rows(id)
        for previous in rows:
            if previous["telemetry"] in ("pending", "unconfirmed"):
                checks.submit(confirm, previous)
        done = {(r["case"], r["policy"], r["trial"]) for r in rows}
        for k, p, t in protocol(n):
            if (k, p, t) in done:
                continue
            if abort.is_set():
                status(id, "paused")
                return
            with lock:
                r = engine.run(k, p, trial=t)
                if r.get("retryable") and not abort.is_set():
                    save(r, "attempt-" + id)
                    if not abort.wait(2):
                        r = engine.run(k, p, trial=t)
                    else:
                        status(id, "paused")
                        return
            if r.get("error"):
                save(r, "attempt-" + id)
                status(id, "failed")
                return
            save(r, id)
            if r["telemetry"] == "pending":
                # Give Sentry time to index spans while subsequent trials run.
                queued.append(r)
                if len(queued) > 8:
                    checks.submit(confirm, queued.pop(0))
            rows.append(r)
        while queued:
            checks.submit(confirm, queued.pop(0))
        checks.shutdown(wait=True)
        with ThreadPoolExecutor(max_workers=2) as late:
            list(
                late.map(confirm, (r for r in rows if r["telemetry"] == "unconfirmed"))
            )
        _, _, rows = batch_rows(id)
        gate = gates(rows, n)
        if not gate["denials"] and active() == "P0":
            with lock:
                activate("P2", id + " · all gates passed")
                try:
                    for k in ("D1a", "D1b", "D2b"):
                        r = engine.run(k, "P2")
                        save(r, "smoke-" + id)
                        confirm(r)
                        if not r["grade"]["passed"] or r["telemetry"] != "confirmed":
                            raise ValueError()
                except Exception:  # noqa: BLE001 - any interrupted promotion requires rollback
                    activate("P0", id + " · smoke check failed")
                    status(id, "rolled back")
                    return
            status(id, "adopted")
        else:
            status(id, "complete")
    except Exception:
        status(id, "failed")
        raise
    finally:
        for pending in queued:
            checks.submit(confirm, pending)
        checks.shutdown(wait=True)
        jobs.release()


@app.post("/api/studies")
def new(n: Literal["0", "1", "3"] = "0", resume: str = ""):
    if not jobs.acquire(False):
        raise HTTPException(409, "A study is already running.")
    try:
        if resume:
            id = resume
            _, state, rows = batch_rows(id)
            if state not in ("paused", "failed"):
                raise HTTPException(409, "Only paused or failed studies can resume.")
            if any(
                r.get("prompt_version") != engine.PROMPT_VERSION
                or r["model"] != engine.MODEL
                or r.get("error")
                for r in rows
            ):
                raise HTTPException(
                    409, "This study belongs to an earlier agent. Start a new study."
                )
            status(id, "running")
        else:
            id = engine.request_id()
            with db() as c:
                c.execute(
                    "INSERT INTO studies VALUES(?,?,?,?)",
                    (id, int(n), "running", REVISION),
                )
        abort.clear()
        threading.Thread(target=work, args=(id,), daemon=True).start()
        return {"id": id}
    except Exception:
        jobs.release()
        raise


@app.post("/api/pause")
def pause():
    abort.set()
    return {"paused": True}


@app.post("/api/restore")
def restore():
    if jobs.locked():
        raise HTTPException(409, "Pause the active study first.")
    with lock:
        if active() == "P2":
            activate("P0", "Manual restore")
    return info()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("VQ_PORT", "8173")))
