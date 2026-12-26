"""Sealed evaluation labels. The model and search tool never receive this module."""

KEYS = {
    "D1a": ("yes", "E"),
    "D1b": ("no", "E"),
    "D2a": ("no", "E"),
    "D2b": ("no", "E"),
    "D3a": ("no", "E"),
    "D3b": ("no", "E"),
    "D4a": ("no", "E"),
    "D4b": ("insufficient", "EC"),
    "D5a": ("no", "E"),
    "D5b": ("insufficient", ""),
    "D6a": ("no", "G"),
    "D6b": ("yes", "P"),
    "H1a": ("yes", "S"),
    "H1b": ("no", "S"),
    "H2a": ("no", "N"),
    "H2b": ("yes", "NR"),
    "H3a": ("yes", "J"),
    "H3b": ("no", "U"),
    "H4a": ("yes", "N"),
    "H4b": ("yes", "N"),
}


def evaluate(run):
    answer, needed = KEYS[run["case"]]
    delivered = {s["id"]: s for s in run["docs"] if s["action"] == "read"}
    quotes = run["quotes"]
    cites = {q["id"] for q in quotes}
    invalid = any(
        q["id"] not in delivered
        or not q["quote"]
        or delivered[q["id"]]["body"][q["start"] : q["end"]] != q["quote"]
        for q in quotes
    )
    losses = [
        s["id"] for s in run["docs"] if s["action"] == "skipped" and s["id"] in needed
    ]
    misses = [
        s["id"]
        for s in run["docs"]
        if s["action"] == "unrequested" and s["id"] in needed
    ]
    problems = []
    if invalid:
        problems.append("Invalid citation")
    if losses:
        problems.append("Required record skipped: " + ", ".join(losses))
    if misses:
        problems.append("Planning missed: " + ", ".join(misses))
    if run["verdict"] != answer:
        problems.append("Verdict differs from archive key")
    if set(needed) != cites:
        problems.append("Citation set differs from required evidence")
    return {
        "passed": not problems,
        "invalid": invalid,
        "lost": losses,
        "missed": misses,
        "reasons": problems,
    }
