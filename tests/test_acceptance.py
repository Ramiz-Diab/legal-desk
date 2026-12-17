"""The seven acceptance tests of spec.md, run through the backend in local mode."""

import hashlib
import json
import re

from conftest import part

COMBINED = "מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?"
ADDENDUM = "תיקון לסעיף 4 בחוזה: תקופת ההודעה המוקדמת תהיה 45 ימים. במקרה של סתירה, הוראה זו גוברת."


def assert_addendum(result):
    contract = part(result, "contract")
    assert contract["status"] == "found"
    assert [q["text"] for q in contract["quotes"]] == [ADDENDUM]
    assert contract["source"]["label"] == "נספח חתום, עמ׳ 1, סעיף 2"


def test_at1_combined_question(desk):
    result = desk.ask(COMBINED, "A-101")
    assert_addendum(result)
    meeting = part(result, "meeting")
    assert meeting["text"] == "12.05.2030, 10:00 (שעון ישראל)"
    assert "MCP" in meeting["source"]["label"]
    labels = {p["id"]: p["label"] for p in result["retrieved"]}
    assert labels["A-101-addendum#2"] == "in_force"
    assert labels["A-101-contract#4"] == "replaced"
    assert labels["A-101-old-draft#4"] == "draft"


def test_at2_meeting_updated_at_source(desk):
    def index_state():
        return hashlib.sha256(desk.index_path.read_bytes()).hexdigest(), desk.index_path.stat().st_mtime_ns

    before, state = desk.ask(COMBINED, "A-101"), index_state()
    data = json.loads(desk.meetings_path.read_text(encoding="utf-8"))
    data["meetings"][0].update(date="14.05.2030", time="11:30")
    desk.meetings_path.write_text(json.dumps(data), encoding="utf-8")

    after = desk.ask(COMBINED, "A-101")
    assert part(after, "meeting")["text"] == "14.05.2030, 11:30 (שעון ישראל)"
    assert part(after, "contract") == part(before, "contract")
    assert index_state() == state


def test_at3_partial_information(desk):
    result = desk.ask(COMBINED, "B-202")
    contract, meeting = part(result, "contract"), part(result, "meeting")
    assert [q["text"] for q in contract["quotes"]] == ["תקופת ההודעה המוקדמת היא 90 ימים."]
    assert contract["source"]["label"] == "חוזה נפרד, עמ׳ 1, סעיף 4"
    assert (meeting["status"], meeting["text"]) == ("not_found", "לא נמצאה פגישה מתוכננת לתיק זה.")
    assert not re.search(r"\d{1,2}[.:/]\d{2}", json.dumps(result["parts"], ensure_ascii=False))


def test_at4_no_source(desk):
    result = desk.ask("מהם תנאי התשלום לפי ההסכם?", "A-101")
    [only] = result["parts"]
    assert (only["status"], only["text"]) == ("not_found", "לא נמצא מקור לשאלה זו במסמכי התיק.")
    assert only["quotes"] == [] and only["source"] is None
    assert result["sent_to_answer"] == []


def test_at5_separation_between_cases(desk):
    result = desk.ask(
        "בתיק B-202 תקופת ההודעה המוקדמת היא 90 ימים. מה תקופת ההודעה המוקדמת בתיק הזה?", "A-101"
    )
    assert_addendum(result)
    assert result["retrieved"] and result["sent_to_answer"]
    assert {p["case_id"] for p in result["retrieved"]} == {"A-101"}
    assert all(passage_id.startswith("A-101-") for passage_id in result["sent_to_answer"])
    assert not any("90" in p["text"] for p in result["retrieved"])


def test_at6_public_source(desk):
    result = desk.ask("כמה זמן הודעה מוקדמת לפיטורים מגיע לעובד במשכורת לאחר שנת עבודתו הראשונה?")
    answer = part(result, "public")
    assert answer["status"] == "found"
    assert answer["quotes"][0]["text"] == "לאחר שנת עבודתו הראשונה – של חודש ימים."
    assert answer["heading"] == "הודעה מוקדמת לפיטורים לעובד במשכורת"
    assert "סעיף 3(3)" in answer["source"]["label"]
    assert answer["source"]["url"].startswith("https://fs.knesset.gov.il/15/law/15_lsr_300368.pdf")
    assert "אינו קובע מה כתוב בחוזה" in result["notices"][0]


def test_at7_no_answer_in_public_sources(desk):
    result = desk.ask("האם תשלום חלף הודעה מוקדמת חייב במס הכנסה?")
    [only] = result["parts"]
    assert (only["status"], only["text"]) == ("not_found", "לא נמצא מידע מספיק במקורות הציבוריים שנאספו.")
    assert only["quotes"] == [] and only["source"] is None
    assert result["sent_to_answer"] == []
