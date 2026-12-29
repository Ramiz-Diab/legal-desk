"""Periods written in Hebrew, in digits or in words: "45 ימים", "שלושה חודשים", "שנתיים"."""

import re

_ONES = {
    1: "אחד אחת", 2: "שניים שתיים שני שתי", 3: "שלושה שלוש שלושת", 4: "ארבעה ארבע ארבעת", 5: "חמישה חמש חמשת",
    6: "שישה שש ששת", 7: "שבעה שבע שבעת", 8: "שמונה שמונת", 9: "תשעה תשע תשעת", 10: "עשרה עשר עשרת",
    20: "עשרים", 30: "שלושים", 40: "ארבעים", 50: "חמישים", 60: "שישים", 70: "שבעים", 80: "שמונים", 90: "תשעים",
    100: "מאה",
}  # fmt: skip
NUMBERS = {word: value for value, words in _ONES.items() for word in words.split()}
# Every unit is counted in days or in months. A month is not a fixed number of days, so the two are never equal.
UNITS = {
    "יום": (1, "day"), "ימים": (1, "day"), "שבוע": (7, "day"), "שבועות": (7, "day"),
    "חודש": (1, "month"), "חודשים": (1, "month"), "חודשי": (1, "month"),
    "שנה": (12, "month"), "שנים": (12, "month"), "שנות": (12, "month"),
}  # fmt: skip
DOUBLES = {"יומיים": (2, "day"), "שבועיים": (14, "day"), "חודשיים": (2, "month"), "שנתיים": (24, "month")}


def _value(word: str) -> int | None:
    if word.isdigit():
        return int(word)
    return NUMBERS.get(word) or (NUMBERS.get(word[1:]) if word.startswith("ו") else None)


def periods(text: str) -> set[tuple[int, str]]:
    """Every period in the text, as (amount, "day" or "month")."""
    tokens = re.findall(r"[א-ת]+|\d+", text)
    found = set()
    for i, token in enumerate(tokens):
        if token in DOUBLES:
            found.add(DOUBLES[token])
        if token not in UNITS:
            continue
        size, unit = UNITS[token]
        amount, back = 0, i - 1
        while back >= 0 and i - back <= 3 and (value := _value(tokens[back])):
            amount, back = amount + value, back - 1
        if amount == 10 and back >= 0 and tokens[back] in ("שנים", "שתים"):  # שנים עשר
            amount = 12
        if not amount and i + 1 < len(tokens) and tokens[i + 1] in ("אחד", "אחת", "ימים", "מראש"):
            amount = 1  # יום אחד, חודש ימים
        if amount:
            found.add((amount * size, unit))
    return found


_NUMBER = r"(?:\d+|(?:%s)(?:\s+ו?(?:%s))?)" % (("|".join(sorted(NUMBERS, key=len, reverse=True)),) * 2)
_AMOUNT = rf"(?:{_NUMBER}\s+(?:חודשים|חודשי|חודש|שנים|שנות|שנה)|חודשיים|שנתיים|חודש|שנה)\b"
_WORK = r"(?:\s+(?:של\s+)?[לב]?ה?עבוד[א-ת]*)"
_FIRST = r"(?P<first>\s+הראשונ(?:ים|ות))?"
_ORDINALS = ["ראשו", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שביעי", "שמיני", "תשיעי", "עשירי"]
_ORDINAL = re.compile(
    rf"(?P<after>\b(?:לאחר|אחרי|בתום)\s+)?\b[בל]?ה?(?P<unit>חודש|שנה|שנת){_WORK}?"
    rf"\s+ה(?P<nth>{'|'.join(_ORDINALS)})(?:ן|נה|ית|יה|ה|ת)?\b{_WORK}?"
)
_WORKED = re.compile(
    rf"\b(?:לאחר|אחרי|בתום|עבדתי|[לה]?עובד(?:ת)?|עבד|עבדה|מזה|ותק\s+של)\s+(?:מזה\s+)?(?P<amount>{_AMOUNT}){_WORK}?{_FIRST}"
    rf"|(?P<amount2>{_AMOUNT}){_WORK}(?P<first2>\s+הראשונ(?:ים|ות))?"
)


def seniority(text: str) -> tuple[tuple[int, int] | None, str]:
    """How long the employee has worked, as a range of employment months, and the text without it."""
    if match := _ORDINAL.search(text):
        nth = _ORDINALS.index(match["nth"]) + 1
        size = 1 if match["unit"] == "חודש" else 12
        months = (nth * size + 1,) * 2 if match["after"] else ((nth - 1) * size + 1, nth * size)
    elif match := _WORKED.search(text):
        amount = match["amount"] or match["amount2"]
        known = periods(amount) or periods(f"{amount} אחד")
        total = max(n for n, _ in known)
        months = (1, total) if match["first"] or match["first2"] else (total + 1, total + 1)
    else:
        return None, text
    return months, f"{text[: match.start()]} {text[match.end() :]}"
