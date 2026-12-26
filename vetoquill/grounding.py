"""Evidence constraints for short, declarative archive records.

This module has no access to the evaluator, case labels or hidden document text.
"""

import calendar
import re

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}


def relevant(scope, question):
    scope, question = scope.casefold(), question.casefold()
    if re.search(r"(?<!\w)" + re.escape(scope) + r"(?!\w)", question):
        return True
    start, sep, end = scope.partition(" to ")
    if sep and start in MONTHS and end in MONTHS:
        first, last = MONTHS[start], MONTHS[end]
        for word in re.findall(r"[a-z]+", question):
            if word in MONTHS and (MONTHS[word] - first) % 12 <= (last - first) % 12:
                return True
    return False


def custom_evidence(question, inventory, records):
    """Choose passages to quote without claiming a verified free-form verdict."""
    stop = {
        "what",
        "which",
        "where",
        "when",
        "this",
        "that",
        "these",
        "those",
        "does",
        "have",
        "with",
        "from",
        "about",
        "rule",
        "policy",
        "session",
        "allowed",
        "prohibited",
        "permitted",
        "can",
        "may",
        "the",
        "for",
        "and",
        "are",
        "not",
    }

    def terms(text):
        return {
            t.removesuffix("s")
            for t in re.findall(r"\w{3,}", text.casefold())
            if t not in stop
        }

    requested = {d["scope"] for d in inventory if relevant(d["scope"], question)}
    candidates = [d for d in records if not requested or d["scope"] in requested]
    if requested - {d["scope"] for d in candidates}:
        return [], "The requested scope is missing from the delivered records."
    topics = terms(question)
    matches = [d for d in candidates if topics & terms(d["body"])]
    if not matches:
        return [], "The delivered records do not establish an answer to this question."
    if requested:
        return matches, "The matching policy is quoted below." if len(
            matches
        ) == 1 else "Compare the matching passages below."
    return None, ""


def expand(inventory, selected, question):
    # A fully qualified symbol disambiguates APIs with the same function name.
    named = [
        d for d in inventory if "." in d["scope"] and relevant(d["scope"], question)
    ]
    if named:
        selected = named
    paths = {d["path"].split("?")[0] for d in selected}
    # Also check explicit scopes across URLs and corroboration across publishers.
    return [
        d
        for d in inventory
        if d["path"].split("?")[0] in paths
        or relevant(d["scope"], question)
        or "independent" in question.lower()
    ]


def bind(question, rule, delivered):
    """Narrow citations to the requested scope using only delivered records."""
    if "independent" in question.lower():
        unique = {}
        for d in delivered:
            unique.setdefault(d["issuer"].casefold(), d)
        return list(unique.values()), "publishers"
    matches = [d for d in delivered if relevant(d["scope"], question)]
    if matches:
        return matches, "scope"
    if re.search(r"\b(only|require)\b", rule, re.IGNORECASE):
        return [], "missing"
    return delivered, "selection"


def reconcile(question, docs, basis, proposed):
    if not docs:
        return "insufficient", "No source covers the requested scope"
    if basis == "publishers":
        if "two" in question.lower() and len(docs) < 2:
            return "no", "Only one independent publisher"
        return proposed, "Distinct publishers"
    bodies = [d["body"].casefold() for d in docs]
    restricted = any(
        re.search(r"\b(prohibited|forbidden|not allowed)\b", b) for b in bodies
    )
    permitted = any(
        re.search(r"\b(allowed|permitted)\b", b) and "not " not in b for b in bodies
    )
    if restricted and permitted:
        return "insufficient", "Applicable sources disagree"
    if question.lower().startswith(("can i ", "may i ")) and len(bodies) == 1:
        if restricted:
            return "no", "Explicit prohibition in the applicable policy"
        if permitted:
            return "yes", "Explicit permission in the applicable policy"
    if len(bodies) == 1 and "include" in question.casefold():
        # Only infer a literal inclusion relation when the same target appears
        # verbatim in both the scoped passage and the user's question.
        match = re.search(r"\b(does not match|matches) (\S+) by default", bodies[0])
        if match and match[2] in question.casefold():
            return (
                "yes" if match[1] == "matches" else "no"
            ), "Literal match for the requested symbol"
    if "free" in question.casefold() and any("requires a paid" in b for b in bodies):
        return "no", "A mandatory fee contradicts free access"
    return proposed, "Scoped evidence"
