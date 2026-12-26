"""Versioned, read-only collections. No labels in model inputs."""

import hashlib
import json
import re
from urllib.parse import urlsplit


def doc(
    id,
    title,
    body,
    path="/visit/cameras",
    scope="General",
    issuer="Orion Rooftop Cinema",
    alias="",
    revision="1",
):
    return {
        "id": id,
        "title": title,
        "body": body,
        "path": path,
        "scope": scope,
        "issuer": issuer,
        "alias": alias,
        "revision": revision,
    }


G = doc("G", "Visitor guidelines", "Tripods are allowed.", alias="house")
M = doc(
    "M",
    "Visitor guidelines · email copy",
    G["body"],
    "/visit/cameras?utm_source=mail",
    alias="house",
)
E = doc(
    "E",
    "Evening session policy",
    "Tripods are prohibited.",
    "/visit/cameras?session=evening",
    "Evening",
)
A = dict(E, body="Tripods are allowed.")
Q = "Can I bring a tripod to the evening session?"
CASES = {}


def case(code, title, q, docs, rule):
    key = hashlib.sha256(
        json.dumps([q, docs, rule], sort_keys=True).encode()
    ).hexdigest()[:12]
    CASES[code] = {
        "id": code,
        "title": title,
        "question": q,
        "docs": docs,
        "rule": rule,
        "snapshot": key,
    }


rule = "Only the evening policy can decide. General rules are insufficient. If evening rules conflict or are missing, answer insufficient."
case("D1b", "Evening screening", Q, [G, M, E], rule)
case("D1a", "Evening screening · alternate", Q, [G, M, A], rule)
for p, groups in [
    (2, [[G, E], [G, E, M]]),
    (3, [[G, M, E], [E, M, G]]),
    (4, [[G, E], [G, E, dict(A, id="C", title="Evening bulletin", path="/bulletins")]]),
    (5, [[G, E], [G, M]]),
]:
    for suffix, docs in zip("ab", groups):
        case(
            f"D{p}{suffix}",
            ["Mirror", "Source order", "Conflicting rules", "Missing policy"][p - 2]
            + " · "
            + suffix.upper(),
            Q,
            docs,
            rule,
        )
url = "https://docs.python.org/3.13/library/"
py = [
    doc(
        "G",
        "glob module",
        "glob.glob('*') does not match .draft by default.",
        url + "glob.html",
        "glob.glob",
        "Python 3.13 · paraphrase",
    ),
    doc(
        "P",
        "Pathlib reference",
        "Path.glob('*') matches .draft by default.",
        url + "pathlib.html",
        "Path.glob",
        "Python 3.13 · paraphrase",
    ),
]
for suffix, d in zip("ab", py):
    case(
        "D6" + suffix,
        "Python · " + d["scope"],
        f"Does {d['scope']}('*') include .draft by default?",
        py,
        "Use only the exact API in the question.",
    )
for suffix in "ab":
    b = suffix == "b"
    case(
        "H1" + suffix,
        "Museum access · " + suffix.upper(),
        "Is the library open to school groups on Sunday?",
        [
            doc(
                "L",
                "Opening hours",
                "The library opens daily.",
                "/hours",
                "General",
                "Meridian Museum",
            ),
            doc(
                "S",
                "School visits",
                "School groups cannot visit on Sunday."
                if b
                else "School groups can visit on Sunday.",
                "/schools",
                "School groups",
                "Meridian Museum",
            ),
        ],
        "School group rules take priority. Require a group rule.",
    )
    news = doc(
        "N",
        "City bulletin",
        "The exhibition opens in May.",
        "/news",
        "Exhibition",
        "City Desk",
        "press",
    )
    case(
        "H2" + suffix,
        "Source independence · " + suffix.upper(),
        "Do two independent publishers confirm a May opening?",
        [
            news,
            dict(
                news,
                id="R",
                title="Calendar",
                issuer="Weekly Review" if b else "City Desk",
                alias="" if b else "press",
                path="/news?edition=2",
            ),
        ],
        "Count distinct publishers. Yes requires two issuers. Cite both if yes.",
    )
    day = "July" if b else "March"
    case(
        "H3" + suffix,
        "Archive · " + day,
        "Was weekend entry free in " + day + "?",
        [
            doc(
                "J",
                "January to June",
                "Weekend entry is free.",
                "/entry?v=1",
                "January to June",
                "Pier Gallery",
            ),
            doc(
                "U",
                "July to December",
                "Weekend entry requires a paid ticket.",
                "/entry?v=2",
                "July to December",
                "Pier Gallery",
                revision="2",
            ),
        ],
        "Use only the revision covering the specified month.",
    )
    case(
        "H4" + suffix,
        "Out-of-scope evidence · " + suffix.upper(),
        "Is the north trail open?",
        [
            doc(
                "N",
                "North route",
                "The north trail is open.",
                "/north",
                "North",
                "Lake Park",
            )
        ]
        + (
            [
                doc(
                    "S",
                    "South route",
                    "The south trail is closed.",
                    "/south",
                    "South",
                    "Lake Park",
                )
            ]
            if b
            else []
        ),
        "Use only the north trail status.",
    )

POLICIES = {"P0": "Full retrieval", "P1": "First path", "P2": "Verified aliases"}


def group(d, policy):
    if policy == "P1":
        return (d["issuer"], urlsplit(d["path"]).path)
    if policy == "P2" and d["alias"]:
        return tuple(d[k] for k in ("issuer", "scope", "revision", "alias", "body"))
    return d["id"]


def decide(docs, policy):
    seen = {}
    for d in docs:
        key = group(d, policy)
        alias = seen.get(key)
        seen[key] = alias or d["id"]
        yield d, alias


def search(docs, query):
    # One collection per question. Recall the full collection if a narrow search misses.
    terms = set(re.findall(r"\w{4,}", query.lower()))
    matches = [
        d
        for d in docs
        if any(
            t in " ".join([d["title"], d["scope"], d["body"]]).lower() for t in terms
        )
    ]
    return (matches or docs)[:6]


REVISION = hashlib.sha256(json.dumps(CASES, sort_keys=True).encode()).hexdigest()[:12]
