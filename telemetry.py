import json
import os
import re
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote, urlparse

import httpx
import sentry_sdk
from dotenv import dotenv_values, load_dotenv
from sentry_sdk import logger
from sentry_sdk.transport import HttpTransport
from urllib3.exceptions import HTTPError as ConnectionFailure


class StudyTransport(HttpTransport):
    """Retry transient network failures with the same SDK envelope and span IDs."""

    def _request(self, method, endpoint_type, body, headers):
        for delay in (1, 3, 0):
            try:
                return super()._request(method, endpoint_type, body, headers)
            except (ConnectionFailure, OSError):
                if not delay:
                    raise
                time.sleep(delay)


load_dotenv()
DSN = os.getenv("SENTRY_DSN", "").strip()
ORG = os.getenv("SENTRY_ORG", "").strip()
PROJECT = os.getenv("SENTRY_PROJECT", "").strip()
TOKEN = os.getenv("SENTRY_AUTH_TOKEN", "").strip()
BASE = os.getenv("SENTRY_API_BASE", "https://sentry.io").rstrip("/")


def _cli(enabled):
    if enabled != "1":
        return None
    installed = (
        Path.home() / ".local" / "bin" / ("sentry.exe" if os.name == "nt" else "sentry")
    )
    return str(installed) if installed.is_file() else shutil.which("sentry")


CLI = _cli(os.getenv("SENTRY_CLI_READBACK"))
READABLE = bool(
    DSN
    and ORG
    and PROJECT
    and (TOKEN or CLI)
    and urlparse(BASE).scheme == "https"
    and (urlparse(BASE).hostname or "").split(".")[-2:] == ["sentry", "io"]
)


def reload_settings():
    """Reload Sentry settings without altering model configuration."""
    global DSN, ORG, PROJECT, TOKEN, BASE, READABLE, CLI
    env = dotenv_values()
    dsn = (env.get("SENTRY_DSN") or "").strip()
    base = (env.get("SENTRY_API_BASE") or "https://sentry.io").rstrip("/")
    target = urlparse(base)
    if (
        target.scheme != "https"
        or (target.hostname or "").split(".")[-2:] != ["sentry", "io"]
        or target.username
    ):
        raise ValueError("Unexpected Sentry API base")
    if dsn and (urlparse(dsn).scheme != "https" or not urlparse(dsn).username):
        raise ValueError("Invalid DSN")
    setup(dsn)
    DSN, BASE = dsn, base
    ORG, PROJECT, TOKEN = [
        (env.get(k) or "").strip()
        for k in ("SENTRY_ORG", "SENTRY_PROJECT", "SENTRY_AUTH_TOKEN")
    ]
    CLI = _cli(env.get("SENTRY_CLI_READBACK"))
    READABLE = bool(DSN and ORG and PROJECT and (TOKEN or CLI))


def setup(dsn=None):
    production = os.getenv("VQ_ENV") == "production"
    sentry_sdk.init(
        dsn=DSN if dsn is None else dsn,
        transport=StudyTransport,
        environment="production" if production else "demo",
        release=os.getenv("VQ_RELEASE", "vetoquill@1.2"),
        traces_sample_rate=0.1 if production else 1.0,
        default_integrations=False,
        max_request_body_size="never",
        data_collection={
            "gen_ai": {"inputs": False, "outputs": False},
            "user_info": False,
            "http_bodies": [],
            "stack_frame_variables": False,
        },
        send_client_reports=False,
    )


def report_failure(exc):
    if not DSN:
        return
    with sentry_sdk.isolation_scope():
        logger.error("VetoQuill operation failed: {kind}", kind=type(exc).__name__)
        sentry_sdk.capture_exception(exc)


@contextmanager
def research_scope():
    # A long-lived batch thread otherwise inherits the same SDK propagation
    # context across runs, joining unrelated agent calls in one waterfall.
    with sentry_sdk.isolation_scope():
        sentry_sdk.new_trace()
        yield


@contextmanager
def span(r, name, op, **fields):
    a = {
        "sentry.op": op,
        "vq.run_id": r["id"],
        "vq.policy": r["policy"],
        "vq.snapshot": r["snapshot"],
        "vq.trial": r["trial"],
    }
    if op.startswith("gen_ai."):
        a.update(
            {
                "gen_ai.agent.name": "VetoQuill",
                "gen_ai.operation.name": op.split(".")[1],
            }
        )
        if op == "gen_ai.execute_tool":
            a["gen_ai.tool.name"] = name.split(" ", 1)[1]
    a.update(fields)
    start = time.perf_counter()
    with sentry_sdk.start_span(name=name, attributes=a) as s:
        if op == "gen_ai.invoke_agent":
            r["trace"] = s.trace_id
        row = {
            "span": s.span_id,
            "name": name,
            "op": op,
            "offset": round((start - r["_start"]) * 1000, 2),
            "data": fields.copy(),
        }
        r["spans"].append(row)

        def update(**data):
            row["data"].update(data)
            for k, v in data.items():
                s.set_attribute(k, v)

        try:
            yield update
        except Exception as e:
            s.status = "error"
            update(**{"error.type": type(e).__name__})
            raise
        finally:
            row["ms"] = round((time.perf_counter() - start) * 1000, 2)


def _field(key):
    if key in ("vq.bytes", "vq.requested", "vq.returned", "vq.trial"):
        return f"tags[{key},number]"
    return key


def _cloud_rows(r):
    # The authenticated CLI owns and refreshes its credentials. No token export.
    if (
        not CLI
        or not re.fullmatch(r"[a-z0-9_-]+", ORG)
        or not re.fullmatch(r"[0-9a-f]{32}", r["trace"])
    ):
        return []
    fields = {
        "span_id",
        "span.op",
        "project",
        "trace",
        "vq.policy",
        "vq.run_id",
        "vq.snapshot",
        "vq.trial",
        "gen_ai.tool.name",
        "gen_ai.agent.name",
    }
    for row in r["spans"]:
        fields.update(row["data"])
    command = [
        CLI,
        "api",
        f"organizations/{ORG}/events/",
        "--json",
        "-f",
        "dataset=spans",
        "-f",
        "query=trace:" + r["trace"],
        "-f",
        "statsPeriod=24h",
    ]
    for key in sorted(fields):
        command.extend(["-f", "field=" + _field(key)])
    result = subprocess.run(
        command,
        capture_output=True,
        timeout=18,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    payload = json.loads(result.stdout)
    if payload["status"] != 200:
        raise ValueError("Trace lookup failed")
    return [{k: x.get(_field(k)) for k in fields} for x in payload["body"]["data"]]


def _check_cloud(r, rows):
    observed = {
        x["span_id"]: x
        for x in rows
        if x["trace"] == r["trace"] and x["project"] == PROJECT
    }
    if len(observed) != len(r["spans"]):
        return False
    reads = []
    for row in r["spans"]:
        actual = observed.get(row["span"], {})
        expected = {
            "span.op": row["op"],
            "vq.run_id": r["id"],
            "vq.policy": r["policy"],
            "vq.snapshot": r["snapshot"],
            "vq.trial": r["trial"],
            **row["data"],
        }
        if row["op"].startswith("gen_ai."):
            expected["gen_ai.agent.name"] = "VetoQuill"
        if row["op"] == "gen_ai.execute_tool":
            expected["gen_ai.tool.name"] = row["name"].split(" ", 1)[1]
        if any(str(actual.get(k)) != str(v) for k, v in expected.items()):
            return False
        if row["op"] == "vq.source.read":
            reads.append(
                {
                    "span": row["span"],
                    "group": actual["vq.group"],
                    "size": int(actual["vq.bytes"]),
                    "id": actual["vq.doc"],
                }
            )
    r["confirmed_reads"] = reads
    return True


def readback(r):
    """Fail closed. Verify the policy, decision, call count and token totals on server spans."""
    if not READABLE or r.get("error"):
        return False
    if not r.get("trace") or not r.get("spans"):
        return False
    endpoint = f"{BASE}/api/0/projects/{quote(ORG, safe='')}/{quote(PROJECT, safe='')}/trace-items/"
    # Fresh AI spans sometimes appear over a minute after the SDK flushes.
    # This is background indexing time, separate from the inference latency.
    end = time.monotonic() + (135 if CLI and not TOKEN else 60)
    confirmed = []
    try:
        if CLI and DSN and not TOKEN:
            for delay in (0, 5, 12, 20, 25, 30):
                if time.monotonic() + delay >= end:
                    break
                time.sleep(delay)
                try:
                    rows = _cloud_rows(r)
                except (subprocess.SubprocessError, OSError):
                    continue
                if len(rows) >= len(r["spans"]):
                    return _check_cloud(r, rows)
            return False
        with httpx.Client(
            headers={"Authorization": "Bearer " + TOKEN}, timeout=6
        ) as api:
            for row in r["spans"]:
                delay = 1
                while time.monotonic() < end:
                    resp = api.get(
                        endpoint + row["span"] + "/",
                        params={"trace_id": r["trace"], "item_type": "spans"},
                    )
                    if resp.status_code == 200:
                        break
                    if resp.status_code not in (404, 429, 503):
                        return False
                    delay = max(delay, float(resp.headers.get("retry-after", "0")))
                    if time.monotonic() + delay >= end:
                        return False
                    time.sleep(delay)
                    delay = min(10, delay * 2)
                else:
                    return False
                data = resp.json()
                if data.get("itemId") != row["span"]:
                    return False
                attrs = data["attributes"]
                if isinstance(attrs, list):
                    attrs = {x["name"]: x["value"] for x in attrs}
                checks = {"vq.run_id": r["id"], "vq.policy": r["policy"], **row["data"]}
                attrs.update(
                    {k: attrs[_field(k)] for k in checks if _field(k) in attrs}
                )
                if any(str(attrs.get(k)) != str(v) for k, v in checks.items()):
                    return False
                if attrs.get("span.op", attrs.get("sentry.op")) != row["op"]:
                    return False
                if row["op"] == "vq.source.read":
                    confirmed.append(
                        {
                            "span": row["span"],
                            "group": attrs["vq.group"],
                            "size": int(attrs["vq.bytes"]),
                            "id": attrs["vq.doc"],
                        }
                    )
        r["confirmed_reads"] = confirmed
        return True
    except (
        httpx.HTTPError,
        TypeError,
        ValueError,
        KeyError,
        OSError,
        subprocess.SubprocessError,
    ):
        return False
