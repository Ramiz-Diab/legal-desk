"""Rules behind the acceptance tests: ingest, versions, isolation, wording and the MCP tool."""

import asyncio
import copy
import json
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import psutil
import pytest
from conftest import part

from legal_desk import meeting_client
from legal_desk.ingest import IngestError, read_case_document
from legal_desk.meeting_client import CaseSystem, MeetingUnavailable
from legal_desk.meeting_server import next_meeting
from legal_desk.periods import seniority
from legal_desk.retrieval import IsolationError, assert_single_case, passages_for_case
from legal_desk.versions import decide

NOTICE = "מה תקופת ההודעה המוקדמת?"


def notice_clauses(index):
    wanted = ["A-101-contract#4", "A-101-old-draft#4", "A-101-addendum#2"]
    by_id = {p["id"]: p for p in index["cases"]}
    return [copy.deepcopy(by_id[i]) for i in wanted]


# Documents

def test_assignment_quotes_are_exact(index):
    texts = {p["id"]: (p["text"], p["page"], p["signature"]) for p in index["cases"]}
    assert texts["A-101-contract#4"] == ("תקופת ההודעה המוקדמת היא 30 ימים.", 2, "signed")
    assert texts["A-101-old-draft#4"] == ("תקופת ההודעה המוקדמת היא 60 ימים.", 2, "unsigned")
    assert texts["B-202-contract#4"] == ("תקופת ההודעה המוקדמת היא 90 ימים.", 1, "signed")
    assert texts["A-101-addendum#2"][1:] == (1, "signed")


def test_collections_are_separate_and_complete(index):
    assert all(p["case_id"] and p["version"] and p["clause"] for p in index["cases"])
    assert all(p["publisher"] and p["url"] and p["accessed"] for p in index["public"])
    assert not {p["id"] for p in index["cases"]} & {p["id"] for p in index["public"]}


def write_case(tmp_path, clause, folder="A-101"):
    (tmp_path / folder).mkdir()
    path = tmp_path / folder / "x.md"
    header = "case_id: A-101\ndocument_id: x\nname: x\ntype: addendum\nversion: 1\nsignature: signed"
    path.write_text(f"---\n{header}\n---\n<!-- page: 1 -->\n{clause}\n", encoding="utf-8")
    return path


def test_ingest_rejects_metadata_the_text_does_not_support(tmp_path):
    path = write_case(tmp_path, "<!-- clause: 2 | amends: c#4 | prevails: true -->\nתיקון לסעיף 4 בחוזה: 45 ימים.")
    with pytest.raises(IngestError, match="prevails"):
        read_case_document(path)


@pytest.mark.parametrize("sentence", ["אין לקבוע כי הוראה זו גוברת.", "לא נקבע שהוראה זו גוברת."])
def test_ingest_rejects_negated_precedence(tmp_path, sentence):
    clause = f"<!-- clause: 2 | amends: c#4 | prevails: true -->\nתיקון לסעיף 4 בחוזה: 45 ימים. {sentence}"
    with pytest.raises(IngestError, match="prevails"):
        read_case_document(write_case(tmp_path, clause))


def test_ingest_rejects_a_document_in_the_wrong_case_folder(tmp_path):
    with pytest.raises(IngestError, match="folder"):
        read_case_document(write_case(tmp_path, "<!-- clause: 1 -->\nטקסט", folder="B-202"))


# Versions

def test_dates_and_version_numbers_do_not_decide(index):
    clauses = notice_clauses(index)
    clauses[0]["version"], clauses[1]["version"], clauses[2]["version"] = "7.0", "9.0", "0.1"
    assert [p["id"] for p in decide(clauses).governing] == ["A-101-addendum#2"]


def test_signed_clauses_without_precedence_are_a_conflict(index):
    clauses = notice_clauses(index)
    clauses[2]["prevails"] = False
    decision = decide(clauses)
    assert decision.status == "conflict" and len(decision.governing) == 2


def test_unsigned_addendum_does_not_replace_the_contract(index):
    clauses = notice_clauses(index)
    clauses[2]["signature"] = "unsigned"
    assert [p["id"] for p in decide(clauses).governing] == ["A-101-contract#4"]


def test_draft_alone_is_not_an_agreement(index):
    assert decide(notice_clauses(index)[1:2]).status == "draft_only"


@pytest.mark.parametrize(
    "text, status",
    [
        ("שלושה חודשים", "conflict"),
        ("חודשיים", "conflict"),
        ("שלושים ימים", "conflict"),
        ("שבועיים", "conflict"),
        ("45 יום", "in_force"),
        ("ארבעים וחמישה ימים", "in_force"),
    ],
)
def test_periods_are_compared_in_words_and_units(index, text, status):
    addendum = notice_clauses(index)[2]
    letter = {**addendum, "id": "A-101-letter#1", "amends": None, "prevails": False}
    letter["text"] = f"תקופת ההודעה המוקדמת היא {text}."
    assert decide([addendum, letter]).status == status


@pytest.mark.parametrize(
    "text, months",
    [
        ("לעובד בחודש השלישי לעבודתו", (3, 3)),
        ("לאחר שמונה חודשי עבודה", (9, 9)),
        ("לאחר שנתיים של עבודה", (25, 25)),
        ("לאחר שנת עבודתו הראשונה", (13, 13)),
        ("הודעה מוקדמת לעובד", None),
    ],
)
def test_seniority(text, months):
    assert seniority(text)[0] == months


# Separation

@pytest.mark.parametrize("case_id", ["A-101", "B-202"])
def test_filter_returns_one_case(index, case_id):
    assert {p["case_id"] for p in passages_for_case(index, case_id)} == {case_id}


def test_guard_stops_a_foreign_passage(index):
    with pytest.raises(IsolationError):
        assert_single_case(index["cases"], "A-101")


@pytest.mark.parametrize("question", ["תחזוקת מבנה משרדים", "מה כללי הבטיחות במבנה?", "מי הקבלן בתיק B-202?"])
def test_words_found_only_in_the_other_case_retrieve_nothing_from_it(desk, question):
    result = desk.ask(question, "A-101")
    assert all(p["case_id"] == "A-101" for p in result["retrieved"])
    assert result["parts"][0]["status"] == "not_found"


def test_unknown_case_is_rejected(desk):
    response = desk.client.post("/api/ask", json={"scope": "case", "case_id": "C-303", "question": NOTICE})
    assert response.status_code == 404


# Wording

@pytest.mark.parametrize(
    "question",
    [
        "כמה ימים מראש צריך לתת הודעה מוקדמת?",
        "מהו משך ההודעה המוקדמת בחוזה?",
        "תקופת הודעה מוקדמת",
        "לפי ההסכם, מה תקופת ההודעה המוקדמת?",
        "האם תקופת ההודעה המוקדמת היא 30 ימים?",
    ],
)
def test_reworded_notice_questions(desk, question):
    quotes = part(desk.ask(question, "A-101"), "contract")["quotes"]
    assert "45 ימים" in quotes[0]["text"]


@pytest.mark.parametrize(
    "question", ["מה הפיצוי על הפרת ההסכם?", "מה דמי ההודעה המוקדמת?", "מי ישלם את המס?", "שלום", "???"]
)
def test_unsupported_questions_are_refused(desk, question):
    result = desk.ask(question, "A-101")
    assert result["parts"][0]["status"] == "not_found" and not result["sent_to_answer"]


def test_two_subjects_are_answered_separately(desk):
    parts = desk.ask("מה מטרת ההסכם ומה תנאי התשלום?", "A-101")["parts"]
    assert [p["status"] for p in parts] == ["found", "not_found"]


def test_subject_next_to_a_meeting_is_not_lost(desk):
    result = desk.ask("אני צריך לדעת את מועד הפגישה ותקופת ההודעה המוקדמת", "A-101")
    assert part(result, "meeting")["status"] == part(result, "contract")["status"] == "found"


@pytest.mark.parametrize(
    "question",
    [
        "תקופת ההודעה המוקדמת, ומתי הפגישה הבאה?",
        "תקופת ההודעה המוקדמת? מתי הפגישה הבאה?",
        "מתי הישיבה הבאה ומה תקופת ההודעה?",
    ],
)
def test_no_part_of_a_question_is_lost(desk, question):
    result = desk.ask(question, "A-101")
    assert part(result, "meeting")["status"] == "found"
    assert part(result, "contract")["quotes"][0]["source"]["passage_id"] == "A-101-addendum#2"


def test_missing_subject_beside_a_meeting_is_named(desk):
    result = desk.ask("תנאי התשלום, ומתי הפגישה הבאה?", "A-101")
    assert part(result, "meeting")["status"] == "found"
    assert part(result, "contract")["status"] == "not_found"


def test_missing_subject_beside_another_subject_is_named(desk):
    result = desk.ask("תנאי התשלום, מה מטרת ההסכם?", "A-101")
    assert [p["status"] for p in result["parts"]] == ["found"]
    assert any("תנאי התשלום" in notice for notice in result["notices"])


@pytest.mark.parametrize("question", ["איפה הפגישה?", "עם מי הישיבה הבאה?"])
def test_meeting_details_that_are_not_recorded_are_named(desk, question):
    meeting = part(desk.ask(question, "A-101"), "meeting")
    assert "12.05.2030" in meeting["text"] and "אינם רשומים" in meeting["note"]


@pytest.mark.parametrize(
    "question, clause",
    [
        ("איך משנים את ההסכם?", "A-101-contract#5"),
        ("האם אפשר לשנות את ההסכם בעל פה?", "A-101-contract#5"),
        ("מי הספק?", "A-101-contract#1"),
        ("מיהו המזמין?", "A-101-contract#1"),
        ("האם יש התחייבות לסודיות?", "A-101-contract#3"),
    ],
)
def test_reworded_contract_questions(desk, question, clause):
    [quote] = part(desk.ask(question, "A-101"), "contract")["quotes"]
    assert quote["source"]["passage_id"] == clause


@pytest.mark.parametrize(
    "question", ["מי חייב לתת הודעה מוקדמת?", "האם הודעה מוקדמת צריכה להיות בכתב?", "מה תקופת הסודיות?"]
)
def test_a_clause_on_the_same_topic_is_not_an_answer(desk, question):
    assert part(desk.ask(question, "A-101"), "contract")["status"] == "not_found"


@pytest.mark.parametrize(
    "question, section",
    [
        ("האם הודעה מוקדמת צריכה להיות בכתב?", "סעיף 2(ג)"),
        ("מה תקופת ההודעה המוקדמת בהתפטרות?", "סעיף 5"),
        ("כמה ימי הודעה מוקדמת מגיעים לעובד בחודש השלישי לעבודתו?", "סעיף 3(1)"),
        ("כמה הודעה מוקדמת מגיעה לעובד לאחר שמונה חודשי עבודה?", "סעיף 3(2)"),
    ],
)
def test_reworded_public_questions(desk, index, question, section):
    [quote] = part(desk.ask(question), "public")["quotes"]
    assert quote["source"]["passage_id"] == next(p["id"] for p in index["public"] if p["section"] == section)


def test_public_answer_that_depends_on_seniority_shows_every_option(desk):
    assert len(part(desk.ask("כמה הודעה מוקדמת מגיעה לעובד?"), "public")["quotes"]) > 1


def test_period_of_another_case_in_the_question_is_not_used(desk):
    result = desk.ask("האם תקופת ההודעה היא 90 ימים כמו בתיק B-202?", "A-101")
    assert "45 ימים" in part(result, "contract")["quotes"][0]["text"]
    assert {p["case_id"] for p in result["retrieved"]} == {"A-101"}


def test_question_about_the_draft_says_what_is_in_force(desk):
    result = desk.ask("מה כתוב בטיוטה על תקופת ההודעה המוקדמת?", "A-101")
    assert "45 ימים" in part(result, "contract")["quotes"][0]["text"]
    assert any("הטיוטה" in notice for notice in result["notices"])


def test_public_question_about_a_case_points_to_the_case_documents(desk):
    result = desk.ask("מה תקופת ההודעה המוקדמת בחוזה של תיק A-101?")
    assert any("מסמכי התיק" in notice for notice in result["notices"])
    assert len(part(result, "public")["quotes"]) > 1


def test_second_public_source(desk):
    result = desk.ask("האם מעסיק רשאי להוציא עובד לחופשה שנתית בתקופת ההודעה המוקדמת?")
    assert "משרד העבודה" in part(result, "public")["source"]["label"]


# Meeting tool

def in_system(meetings, action):
    async def run():
        async with CaseSystem(meetings) as system:
            return await action(system)

    return asyncio.run(run())


def test_server_has_one_read_only_tool(desk):
    [tool] = in_system(desk.meetings_path, lambda system: system.list_tools())
    assert tool.name == "get_next_meeting" and tool.annotations.read_only_hint


def test_meeting_states(desk):
    now = datetime(2030, 1, 1, tzinfo=ZoneInfo("Asia/Jerusalem"))
    found = next_meeting("A-101", desk.meetings_path, now)
    assert (found["starts_at"], found["timezone"]) == ("2030-05-12T10:00:00+03:00", "Asia/Jerusalem")
    assert next_meeting("B-202", desk.meetings_path, now)["status"] == "none"
    assert next_meeting("C-303", desk.meetings_path, now)["status"] == "unknown_case"
    assert next_meeting("A-101", desk.meetings_path, now.replace(year=2031))["status"] == "none"


def test_meeting_time_is_shown_in_israel_time(desk):
    data = json.loads(desk.meetings_path.read_text(encoding="utf-8"))
    desk.meetings_path.write_text(json.dumps({**data, "timezone": "UTC"}), encoding="utf-8")
    assert "13:00" in part(desk.ask("מתי הפגישה הבאה?", "A-101"), "meeting")["text"]


def test_meeting_time_without_a_zone_is_rejected():
    data = {"case_id": "A-101", "status": "scheduled", "starts_at": "2030-05-12T10:00:00"}
    with pytest.raises(MeetingUnavailable, match="time zone"):
        meeting_client._read_result(SimpleNamespace(is_error=False, structured_content=data), "A-101")


def test_broken_case_system_is_not_reported_as_no_meeting(desk):
    desk.meetings_path.write_text("{", encoding="utf-8")
    result = desk.ask("מה תקופת ההודעה המוקדמת, ומתי הפגישה הבאה?", "A-101")
    assert part(result, "meeting")["status"] == "error"
    assert part(result, "contract")["status"] == "found"


def test_reconnects_after_the_server_process_stops(desk):
    async def action(system):
        await system.next_meeting("A-101")
        servers = [
            p for p in psutil.Process().children(recursive=True) if "legal_desk.meeting_server" in p.cmdline()
        ]
        assert servers
        for process in servers:
            process.kill()
        psutil.wait_procs(servers, timeout=5)
        return await system.next_meeting("A-101")

    assert in_system(desk.meetings_path, action)["status"] == "scheduled"


def test_server_that_cannot_start(desk, monkeypatch):
    monkeypatch.setattr(meeting_client, "SERVER", ["-m", "legal_desk.no_such_server"])
    with pytest.raises(MeetingUnavailable):
        in_system(desk.meetings_path, lambda system: system.next_meeting("A-101"))


def test_meetings_are_not_in_the_index(index):
    assert "2030" not in json.dumps(index)
