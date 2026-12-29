"""Decide which clause is in force.

The decision uses the signature and what the clause itself says. Dates and
version numbers are deliberately not an input.
"""

from dataclasses import dataclass, field

from .periods import periods


@dataclass
class Decision:
    status: str  # in_force | conflict | draft_only
    governing: list[dict]
    labels: dict[str, dict] = field(default_factory=dict)


def decide(passages: list[dict]) -> Decision:
    """Compare passages about the same question, ordered from most to least relevant."""
    labels, signed = {}, []
    for passage in passages:
        if passage["signature"] == "signed":
            signed.append(passage)
        else:
            labels[passage["id"]] = {"label": "draft", "reason": "המסמך אינו חתום ולכן אינו קובע."}

    replaced_by = {p["amends"]: p for p in signed if p["amends"] and p["prevails"]}
    governing = []
    for passage in signed:
        newer = replaced_by.get(passage["id"])
        if newer:
            labels[passage["id"]] = {
                "label": "replaced",
                "reason": f"תוקן על ידי {newer['name']}, סעיף {newer['clause']}, הקובע שהוא גובר.",
            }
        else:
            governing.append(passage)

    if not governing:
        return Decision("draft_only", [], labels)

    main = governing[0]
    rivals = [p for p in governing[1:] if _contradicts(main, p)]
    if rivals:
        governing = [main, *rivals]
        for passage in governing:
            labels[passage["id"]] = {"label": "conflict", "reason": "סעיפים חתומים סותרים, ואין הוראה מי מהם גובר."}
        return Decision("conflict", governing, labels)

    reason = "המסמך חתום."
    if main["amends"] and main["prevails"]:
        target = main["amends"].partition("#")[2]
        reason = f"המסמך חתום, מתקן את סעיף {target} בחוזה וקובע שהוא גובר."
    labels[main["id"]] = {"label": "in_force", "reason": reason}
    return Decision("in_force", [main], labels)


def _contradicts(first: dict, second: dict) -> bool:
    stated = [periods(p["text"]) for p in (first, second)]
    if stated[0] and stated[1]:
        return stated[0] != stated[1]
    return first["subject"] == second["subject"] and first["text"] != second["text"]
