"""Build an answer in which every part has a source, or says that none was found."""

from . import hebrew
from .claude_mode import ClaudeWriter
from .meeting_client import CaseSystem, MeetingUnavailable
from .retrieval import add_linked_versions, assert_single_case, passages_for_case, search, subject_words
from .versions import decide

NO_CASE_SOURCE = "לא נמצא מקור לשאלה זו במסמכי התיק."
NO_PUBLIC_SOURCE = "לא נמצא מידע מספיק במקורות הציבוריים שנאספו."
NO_MEETING = "לא נמצאה פגישה מתוכננת לתיק זה."
MEETING_FAILED = "מערכת התיקים אינה זמינה כרגע, ולכן לא ידוע אם קבועה פגישה."
DRAFT_ONLY = "נמצאה רק טיוטה לא חתומה, ולכן אין מקור להסכם התקף."
CONFLICT = "נמצאו סעיפים חתומים סותרים, ואין הוראה מי מהם גובר. יש לבדוק את המסמכים."
PUBLIC_NOTICE = "מידע ציבורי כללי. הוא אינו קובע מה כתוב בחוזה של התיק."
CLAUDE_FAILED = "לא ניתן היה להשתמש בניסוח של Claude, ולכן מוצגת התשובה המקומית."
CASE_SYSTEM = "מערכת התיקים המדומה"


def case_source(passage: dict) -> dict:
    return {
        "kind": "document",
        "passage_id": passage["id"],
        "label": f"{passage['name']}, עמ׳ {passage['page']}, סעיף {passage['clause']}",
    }


def public_source(passage: dict) -> dict:
    page = f", עמ׳ {passage['page']}" if passage["page"] else ""
    return {
        "kind": "public",
        "passage_id": passage["id"],
        "label": f"{passage['name']} ({passage['publisher']}), {passage['section']}{page}",
        "url": passage["url"],
    }


def _part(kind: str, status: str, text: str, quotes: list | None = None, source: dict | None = None) -> dict:
    """quotes: [{"text", "source"}]. A part without a source never has a quote."""
    return {"kind": kind, "status": status, "text": text, "quotes": quotes or [], "source": source}


def _found(passage: dict, source: dict, lead: str) -> dict:
    return _part("contract", "found", lead, [{"text": passage["text"], "source": source}], source)


class Phrasing:
    """Uses Claude for the wording when it is available. The quote and source never change."""

    def __init__(self, writer: ClaudeWriter | None):
        self._writer = writer
        self.used = self.failed = False

    async def apply(self, part: dict, question: str, governing: dict, passages: list[dict]) -> dict:
        if not self._writer:
            return part
        sentence = await self._writer.phrase(question, governing, passages)
        if sentence is None:
            self.failed = True
            return part
        self.used = True
        return {**part, "text": sentence}


class Retrieved:
    """Collects every passage that was retrieved, for display next to the answer."""

    def __init__(self):
        self.items: dict[str, dict] = {}

    def add(self, passage: dict, score: float, label: dict | None, sent: bool) -> None:
        item = self.items.setdefault(
            passage["id"],
            {
                **passage,
                "score": 0.0,
                "label": "not_used",
                "reason": "נשלף, אך לא נבחר לתשובה.",
                "sent_to_answer": False,
            },
        )
        item["score"] = max(item["score"], round(score, 3))
        item["sent_to_answer"] = item["sent_to_answer"] or sent
        if label:
            item.update(label)

    def listed(self) -> list[dict]:
        first = ("in_force", "conflict", "used", "replaced", "draft", "related", "not_used")
        return sorted(self.items.values(), key=lambda p: (first.index(p["label"]), -p["score"]))


async def _answer_from_case(
    question: str, passages: list[dict], case_id: str, retrieved: Retrieved, phrasing: Phrasing
) -> dict:
    hits = add_linked_versions(search(passages, question), passages)
    selected = [hit.passage for hit in hits if hit.supports]
    assert_single_case([hit.passage for hit in hits], case_id)

    decision = decide(selected) if selected else None
    for hit in hits:
        label = None
        if hit.supports:
            label = decision.labels.get(
                hit.passage["id"], {"label": "related", "reason": "סעיף חתום נוסף באותו נושא."}
            )
        retrieved.add(hit.passage, hit.score, label, hit.supports)

    if decision is None:
        return _part("contract", "not_found", NO_CASE_SOURCE)
    if decision.status == "draft_only":
        return _part("contract", "not_found", DRAFT_ONLY)
    if decision.status == "conflict":
        quotes = [{"text": p["text"], "source": case_source(p)} for p in decision.governing]
        return _part("contract", "conflict", CONFLICT, quotes)
    main = decision.governing[0]
    part = _found(main, case_source(main), "לפי ההסכם התקף בתיק:")
    return await phrasing.apply(part, question, main, selected)


async def _answer_from_public(
    question: str, passages: list[dict], retrieved: Retrieved, phrasing: Phrasing
) -> dict:
    hits = search(passages, question)
    best = next((hit for hit in hits if hit.supports), None)
    for hit in hits:
        used = hit is best
        label = {"label": "used", "reason": "הקטע המתאים ביותר לשאלה."} if used else None
        retrieved.add(hit.passage, hit.score, label, used)
    if best is None:
        return _part("public", "not_found", NO_PUBLIC_SOURCE)
    part = _found(best.passage, public_source(best.passage), "לפי המקור הציבורי:")
    part = {**part, "kind": "public", "heading": best.passage["heading"], "note": best.passage["note"]}
    return await phrasing.apply(part, question, best.passage, [best.passage])


async def _answer_meeting(case_id: str, case_system: CaseSystem) -> dict:
    source = {"kind": "case_system", "label": f"{CASE_SYSTEM}, כלי MCP get_next_meeting"}
    try:
        meeting = await case_system.next_meeting(case_id)
    except MeetingUnavailable:
        return _part("meeting", "error", MEETING_FAILED)
    if meeting["status"] == "none":
        return _part("meeting", "not_found", NO_MEETING, source=source)
    text = f"{meeting['starts_at']:%d.%m.%Y, %H:%M} (שעון ישראל)"
    return _part("meeting", "found", text, source=source)


def _unique(parts: list[dict]) -> list[dict]:
    seen, result = set(), []
    for part in parts:
        key = (part["status"], part["text"], tuple(q["text"] for q in part["quotes"]))
        if key not in seen:
            seen.add(key)
            result.append(part)
    return result


async def answer(
    index: dict,
    scope: str,
    case_id: str | None,
    question: str,
    case_system: CaseSystem,
    writer: ClaudeWriter | None = None,
) -> dict:
    retrieved, phrasing = Retrieved(), Phrasing(writer)
    clauses = hebrew.split_question(question)
    parts, notices = [], []

    if scope == "public":
        for clause in clauses:
            if subject_words(clause):
                parts.append(await _answer_from_public(clause, index["public"], retrieved, phrasing))
        parts = _unique(parts) or [_part("public", "not_found", NO_PUBLIC_SOURCE)]
        notices.append(PUBLIC_NOTICE)
    else:
        # Everything below works on this filtered list only.
        passages = passages_for_case(index, case_id)
        wants_meeting = False
        for clause in clauses:
            if hebrew.asks_about_meeting(clause):
                wants_meeting = True
                clause = hebrew.without_meeting_words(clause)
            if subject_words(clause):
                parts.append(await _answer_from_case(clause, passages, case_id, retrieved, phrasing))
        parts = _unique(parts)
        if wants_meeting:
            parts.append(await _answer_meeting(case_id, case_system))
        parts = parts or [_part("contract", "not_found", NO_CASE_SOURCE)]
        if any(mentioned != case_id for mentioned in hebrew.CASE_ID.findall(question)):
            notices.append(f"השאלה מזכירה תיק אחר. החיפוש נעשה רק במסמכי תיק {case_id}.")

    if phrasing.failed:
        notices.append(CLAUDE_FAILED)
    items = retrieved.listed()
    return {
        "scope": scope,
        "case_id": case_id,
        "question": question,
        "mode": "claude" if phrasing.used else "local",
        "parts": parts,
        "notices": notices,
        "retrieved": items,
        "sent_to_answer": [p["id"] for p in items if p["sent_to_answer"]],
    }
