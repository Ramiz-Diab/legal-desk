import json
import shutil

import pytest
from fastapi.testclient import TestClient

from legal_desk.app import create_app
from legal_desk.ingest import build
from legal_desk.paths import MEETINGS


@pytest.fixture(scope="session")
def index():
    return build()


class Desk:
    """The running app, using temporary copies of the index and the meeting data."""

    def __init__(self, client, index_path, meetings_path):
        self.client, self.index_path, self.meetings_path = client, index_path, meetings_path

    def ask(self, question, case_id=None):
        scope = "case" if case_id else "public"
        response = self.client.post("/api/ask", json={"scope": scope, "case_id": case_id, "question": question})
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def desk(tmp_path, index, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    index_path, meetings_path = tmp_path / "index.json", tmp_path / "meetings.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    shutil.copy(MEETINGS, meetings_path)
    with TestClient(create_app(index_path, meetings_path)) as client:
        yield Desk(client, index_path, meetings_path)


def part(result, kind):
    return next(p for p in result["parts"] if p["kind"] == kind)
