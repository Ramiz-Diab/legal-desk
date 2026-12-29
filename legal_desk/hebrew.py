"""Small Hebrew text helpers: word forms, words to ignore, and question splitting."""

import re
from typing import NamedTuple

WORD = re.compile(r"[א-ת]+(?:[\"'״׳][א-ת]+)*|[A-Za-z]+")
CASE_ID = re.compile(r"\b[A-Z]-\d+\b")
FINAL_LETTERS = str.maketrans("ךםןףץ", "כמנפצ")
PREFIX = re.compile(r"^ו?(?:כש|ש)?[הבלמכ]?ה?")
SUFFIXES = ("ים", "ות", "תו", "תי", "תך", "ה", "ת", "י", "ו", "ך")

QUESTION_WORDS = "מיהו מיהי מה מהו מהי מהם מהן מתי האם כמה איזה איזו אילו איפה היכן מי למי איך כיצד למה מדוע".split()

# Words that say nothing about the subject of the question.
IGNORED = set(
    QUESTION_WORDS
    + """של את על עם לפי פי או גם אני אנחנו לי לו לנו זה זו זאת הזה הזו הזאת היא הוא הם הן יש אין כל אם כי
    בין רק לא כן עד אל כדי אנא בבקשה תגיד ספר רוצה לדעת לגבי בנוגע אודות תיק חוזה הסכם מסמך מסמכים מסמכי
    כתוב נאמר מופיע קבוע נקבע תקף קיים מגיע מגיעה מגיעים מגיעות ניתן קורה בלי ללא זמן סיום לסיים כמו טיוטה""".split()
)

# Words that help ranking but are too general to prove or disprove support.
GENERAL = set(
    """לאחר אחרי לפני מראש במהלך תוך יום ימים חודש חודשים שבוע שבועות אורך ארוך ארוכה חייב חייבת חייבים חובה חובת
    נדרש נדרשת רשאי מותר אסור אפשר צריך צריכה צריכים להיות לתת למסור להינתן עובד מעסיק מעביד עבודה עבודתו עבודתי ימי
    תקופה תקופת משך התחייבות נמשכת""".split()
)

SYNONYMS = [
    {"מעסיק", "מעביד"},
    {"פיטורים", "לפטר", "פיטר", "פוטר"},
    {"התפטרות", "להתפטר"},
    {"הודעה", "להודיע", "מודיעים"},
    {"שינוי", "לשנות", "משנים", "לתקן"},
]
# "The notice period" is the notice itself, and "orally" asks about the same thing as "in writing".
PHRASES = [(re.compile(r"\b[בלמ]?ה?(?:תקופת|משך)\s+(?=ה?הודעה\b)"), ""), (re.compile(r"\bבעל[ -]פה\b"), "בכתב")]

MEETING = {"פגישה", "ישיבה", "להיפגש", "נפגש", "ניפגש", "נפגשים", "פוגש"}
MEETING_DETAILS = set(
    "הבאה הקרובה לקוח לקוחה לקוחות מועד תאריך שעה נקבעה קבועה מתוכננת מתוכנן מקום כתובת משתתפים".split()
)
MEETING_EXTRA = re.compile(r"\b(?:איפה|היכן|ב?איזה מקום|מקום|כתובת|עם מי|משתתפים)\b")


def words(text: str) -> list[str]:
    """Words of a text. Case IDs and numbers are not subject words."""
    text = CASE_ID.sub(" ", text).replace("־", " ")
    for phrase, meaning in PHRASES:
        text = phrase.sub(meaning, text)
    return WORD.findall(text)


def forms(word: str) -> set[str]:
    """The word with and without common prefixes and suffixes."""
    word = re.sub(r"[\"'״׳]", "", word)
    longest = len(PREFIX.match(word)[0])
    starts = {word[i:] for i in range(longest + 1) if PREFIX.fullmatch(word[:i]) and len(word) - i >= 2}
    result = set()
    for start in starts | {word}:
        result.add(start.translate(FINAL_LETTERS))
        for suffix in SUFFIXES:
            if start.endswith(suffix) and len(start) - len(suffix) >= 3:
                result.add(start[: -len(suffix)].translate(FINAL_LETTERS))
        if start.endswith("ת"):  # שנת / שנה
            result.add(start[:-1] + "ה")
    return result


def _bare_forms(word: str) -> set[str]:
    """Prefixes removed, ending kept. Used for word lists, where a loose match would hide real words."""
    longest = len(PREFIX.match(word)[0])
    return {word} | {word[i:] for i in range(longest + 1) if PREFIX.fullmatch(word[:i])}


def in_list(word: str, entries: set[str]) -> bool:
    return bool(_bare_forms(word) & entries)


def expanded(word: str) -> set[str]:
    """Forms of the word, or its synonyms when it has any."""
    result = forms(word)
    for group in SYNONYMS:
        entries = {entry.translate(FINAL_LETTERS) for entry in group}
        if result & entries:
            return entries
    return result


_QW = "|".join(QUESTION_WORDS)
_SPLIT = re.compile(rf"[?!;\n]+|\.(?=\s|$)|,?\s+(?=ו(?:{_QW})\b)|,\s*(?=(?:{_QW})\b)")
_ASKS = re.compile(rf"(?:^|\s)ו?(?:{_QW})\b")


_STATES = re.compile(r"\b(?:היא|הוא|הם|הן|היה|היתה|הייתה|היו)\b")


class Clause(NamedTuple):
    text: str
    asks: bool  # False for a subject without a question word, such as "תקופת ההודעה המוקדמת"


def split_question(question: str) -> list[Clause]:
    """Split a combined question. Only a full statement next to a real question is background."""
    clauses = [Clause(c.strip(), bool(_ASKS.search(c))) for c in _SPLIT.split(question) if c and c.strip()]
    if not any(c.asks for c in clauses):
        return clauses
    return [c for c in clauses if c.asks or not _STATES.search(c.text)]


def asks_who(clause: str) -> bool:
    return bool(re.match(r"\s*ו?(?:מי|מיהו|מיהי)\b", clause))


def asks_about_draft(question: str) -> bool:
    return any(in_list(w, {"טיוטה"}) for w in WORD.findall(question))


def needs_period(clause: str) -> bool:
    """A question about "how many" or "the period of" can only be answered by a clause that states one."""
    if {"כמה", "וכמה"} & set(WORD.findall(clause)):
        return True
    # "בתקופת" means "during the period", which does not ask how long it is.
    return bool(re.search(r"\bו?ה?(?:תקופה|תקופת|משך)\b", clause))


def asks_about_meeting(clause: str) -> bool:
    return any(forms(w) & forms(m) for w in words(clause) for m in MEETING)


def without_meeting_words(clause: str) -> str:
    """What is left of a meeting question, so that another subject in it is not lost."""
    keep = [
        w
        for w in words(clause)
        if not any(forms(w) & forms(m) for m in MEETING) and not in_list(w, MEETING_DETAILS)
    ]
    return " ".join(keep)
