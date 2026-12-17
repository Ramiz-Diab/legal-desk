"""Small Hebrew text helpers: word forms, words to ignore, and question splitting."""

import re

WORD = re.compile(r"[א-ת]+(?:[\"'״׳][א-ת]+)*|[A-Za-z]+")
CASE_ID = re.compile(r"\b[A-Z]-\d+\b")
FINAL_LETTERS = str.maketrans("ךםןףץ", "כמנפצ")
PREFIX = re.compile(r"^ו?(?:כש|ש)?[הבלמכ]?ה?")
SUFFIXES = ("ים", "ות", "תו", "תי", "תך", "ה", "ת", "י", "ו", "ך")

QUESTION_WORDS = "מה מהו מהי מהם מהן מתי האם כמה איזה איזו אילו איפה היכן מי למי איך כיצד למה מדוע".split()

# Words that say nothing about the subject of the question.
IGNORED = set(
    QUESTION_WORDS
    + """של את על עם לפי פי או גם אני אנחנו לי לו לנו זה זו זאת הזה הזו הזאת היא הוא הם הן יש אין כל אם כי
    בין רק לא כן עד אל כדי אנא בבקשה תגיד ספר רוצה לדעת צריך לגבי בנוגע אודות תיק חוזה הסכם מסמך מסמכים מסמכי
    כתוב נאמר מופיע קבוע נקבע תקף קיים מגיע ניתן קורה בלי ללא זמן סיום לסיים""".split()
)

# Words that help ranking but are too general to prove or disprove support.
GENERAL = set(
    """לאחר אחרי לפני מראש במהלך תוך יום ימים חודש חודשים שבוע שבועות אורך ארוך ארוכה חייב חייבת חייבים חובה חובת
    נדרש נדרשת רשאי מותר אסור לתת למסור להינתן עובד""".split()
)

SYNONYMS = [{"מעסיק", "מעביד"}, {"תקופה", "משך"}, {"פיטורים", "לפטר", "פיטר"}, {"התפטרות", "להתפטר"}]

MEETING = {"פגישה", "להיפגש", "נפגש", "נפגשים"}
MEETING_DETAILS = set("הבאה הקרובה לקוח לקוחה לקוחות מועד תאריך שעה נקבעה קבועה מתוכננת מתוכנן".split())


def words(text: str) -> list[str]:
    """Words of a text. Case IDs and numbers are not subject words."""
    return WORD.findall(CASE_ID.sub(" ", text).replace("־", " "))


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
    """Forms of the word and of its synonyms."""
    result = forms(word)
    for group in SYNONYMS:
        if any(result & forms(entry) for entry in group):
            for entry in group:
                result |= forms(entry)
    return result


_QW = "|".join(QUESTION_WORDS)
_SPLIT = re.compile(rf"[?!;\n]+|\.(?=\s|$)|,?\s+(?=ו(?:{_QW})\b)|,\s*(?=(?:{_QW})\b)")
_ASKS = re.compile(rf"(?:^|\s)ו?(?:{_QW})\b")


def split_question(question: str) -> list[str]:
    """Split a combined question. Background statements are dropped when a real question is present."""
    clauses = [c.strip() for c in _SPLIT.split(question) if c and c.strip()]
    asking = [c for c in clauses if _ASKS.search(c)]
    return asking or clauses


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
