"""Claude mode with a simulated HTTP reply. No request leaves the computer."""

import json

import anthropic
import httpx2
import pytest
from conftest import part
from fastapi.testclient import TestClient

from legal_desk.app import create_app
from legal_desk.claude_mode import ClaudeWriter

QUESTION = "מה תקופת ההודעה המוקדמת?"
GOOD = {
    "answerable": True,
    "answer": "תקופת ההודעה המוקדמת היא 45 ימים.",
    "passage_id": "A-101-addendum#2",
    "quote": "תקופת ההודעה המוקדמת תהיה 45 ימים.",
}


def ask(desk, reply, question=QUESTION, status=200, stop_reason="end_turn"):
    requests = []

    def respond(request):
        requests.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "api_error", "message": "x"}})
        body = {
            "id": "msg_1", "type": "message", "role": "assistant", "model": "simulated",
            "content": [{"type": "text", "text": json.dumps(reply, ensure_ascii=False)}],
            "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
        return httpx2.Response(200, json=body)

    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(respond))
    writer = ClaudeWriter(anthropic.AsyncAnthropic(api_key="test", http_client=http, max_retries=0))
    with TestClient(create_app(desk.index_path, desk.meetings_path, writer)) as client:
        result = client.post("/api/ask", json={"case_id": "A-101", "question": question}).json()
    return result, requests


def test_checked_wording_is_used_and_source_is_unchanged(desk):
    result, requests = ask(desk, GOOD)
    contract = part(result, "contract")
    assert result["mode"] == "claude" and contract["text"] == GOOD["answer"]
    assert contract["source"]["label"] == "נספח חתום, עמ׳ 1, סעיף 2"
    sent = json.loads(requests[0]["messages"][0]["content"])
    assert {p["id"] for p in sent["passages"]} == set(result["sent_to_answer"])
    assert "B-202" not in json.dumps(requests[0])


@pytest.mark.parametrize(
    "change",
    [
        {"quote": "תקופת ההודעה המוקדמת תהיה 50 ימים."},
        {"answer": "תקופת ההודעה המוקדמת היא 90 ימים."},
        {"answer": "תקופת ההודעה המוקדמת היא 4 ימים."},  # the number of the amended clause
        {"answer": "תקופת ההודעה המוקדמת היא ארבעה ימים."},
        {"answer": "תקופת ההודעה המוקדמת היא 45 חודשים."},
        {"passage_id": "A-101-contract#4", "quote": "תקופת ההודעה המוקדמת היא 30 ימים."},
        {"answerable": False},
    ],
)
def test_unsupported_wording_falls_back_to_local(desk, change):
    result, _ = ask(desk, GOOD | change)
    assert result["mode"] == "local"
    assert "45 ימים" in part(result, "contract")["quotes"][0]["text"]
    assert any("Claude" in notice for notice in result["notices"])


@pytest.mark.parametrize("failure", [{"status": 500}, {"status": 401}, {"stop_reason": "refusal"}])
def test_failed_call_falls_back_to_local(desk, failure):
    result, _ = ask(desk, GOOD, **failure)
    assert result["mode"] == "local" and part(result, "contract")["status"] == "found"


def test_claude_is_not_called_without_a_source(desk):
    result, requests = ask(desk, GOOD, question="מהם תנאי התשלום לפי ההסכם?")
    assert requests == [] and result["parts"][0]["status"] == "not_found"
