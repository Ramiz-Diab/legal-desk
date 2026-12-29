"""Case-filtered search. The filter runs before ranking, so other cases are never ranked."""

import math
import re
from dataclasses import dataclass

from . import hebrew
from .periods import periods

TOP_K = 5


class IsolationError(RuntimeError):
    """A passage from another case reached a step where it must not be."""


@dataclass
class Hit:
    passage: dict
    score: float
    supports: bool


def passages_for_case(index: dict, case_id: str) -> list[dict]:
    return [p for p in index["cases"] if p["case_id"] == case_id]


def assert_single_case(passages: list[dict], case_id: str) -> None:
    for passage in passages:
        if passage["case_id"] != case_id:
            raise IsolationError(f"{passage['id']} does not belong to {case_id}")


def subject_words(question: str) -> list[str]:
    return [
        w
        for w in hebrew.words(question)
        if not hebrew.in_list(w, hebrew.IGNORED) and not hebrew.in_list(w, hebrew.GENERAL)
    ]


def _states_period(text: str) -> bool:
    """The clause has a period, or applies the sections that do, as in "הוראות סעיפים 3 ו־4 יחולו"."""
    return bool(periods(text)) or bool(re.search(r"הוראות סעי(?:ף|פים) .*יחולו", text))


def _defines(passage: dict, terms: list[set[str]]) -> bool:
    """The clause introduces the party that the question names, as in "חברת אלון ייעוץ (להלן: הספק)"."""
    names = [hebrew.forms(w) for name in re.findall(r"להלן: ([^)]+)", passage["text"]) for w in hebrew.words(name)]
    return bool(terms) and all(any(term & name for name in names) for term in terms)


def search(passages: list[dict], question: str) -> list[Hit]:
    """Rank the given passages with BM25 and mark those that cover every subject word."""
    who, needs_period = hebrew.asks_who(question), hebrew.needs_period(question)
    ranking_words = [w for w in hebrew.words(question) if not hebrew.in_list(w, hebrew.IGNORED)]
    # "Who must give notice" is not answered by a clause that says nothing about who must.
    subjects = subject_words(question)
    required = [hebrew.expanded(w) for w in (ranking_words if who and subjects else subjects)]
    terms = [hebrew.expanded(w) for w in ranking_words]
    documents = [
        [hebrew.forms(w) for w in hebrew.words(f"{p.get('heading', '')} {p['text']}")] for p in passages
    ]
    if not terms or not documents:
        return []

    average = sum(map(len, documents)) / len(documents)
    frequency = [sum(any(term & word for word in doc) for doc in documents) for term in terms]
    hits = []
    for passage, doc in zip(passages, documents):
        score = 0.0
        for term, df in zip(terms, frequency):
            tf = sum(bool(term & word) for word in doc)
            idf = math.log(1 + (len(documents) - df + 0.5) / (df + 0.5))
            score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * len(doc) / average))
        if score > 0:
            supports = bool(required) and all(any(need & word for word in doc) for need in required)
            supports = supports and (not needs_period or _states_period(passage["text"]))
            hits.append(Hit(passage, score, supports))
    if who and any(hit.supports and _defines(hit.passage, required) for hit in hits):
        for hit in hits:
            hit.supports = hit.supports and _defines(hit.passage, required)
    hits.sort(key=lambda hit: -hit.score)
    # Supporting passages are always kept, so a relevant version cannot fall off the list.
    return [hit for rank, hit in enumerate(hits) if rank < TOP_K or hit.supports]


def add_linked_versions(hits: list[Hit], case_passages: list[dict]) -> list[Hit]:
    """Add the other versions of every supporting clause, such as a clause that amends it."""
    subjects = {hit.passage["subject"] for hit in hits if hit.supports}
    result = []
    for hit in hits:
        linked = hit.passage["subject"] in subjects
        result.append(Hit(hit.passage, hit.score, hit.supports or linked))
    present = {hit.passage["id"] for hit in hits}
    for passage in case_passages:
        if passage["subject"] in subjects and passage["id"] not in present:
            result.append(Hit(passage, 0.0, True))
    return result
