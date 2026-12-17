"""Web backend. Start it with:  python -m legal_desk"""

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .answer import answer
from .claude_mode import ClaudeWriter, from_environment
from .meeting_client import CaseSystem
from .paths import INDEX, MEETINGS

STATIC = Path(__file__).parent / "static"


class Question(BaseModel):
    scope: Literal["case", "public"] = "case"
    case_id: str | None = None
    question: str = Field(min_length=1, max_length=500)


def create_app(index_path: Path = INDEX, meetings: Path = MEETINGS, writer: ClaudeWriter | None = None) -> FastAPI:
    if not index_path.exists():
        raise SystemExit("The index does not exist yet. Run: python -m legal_desk.ingest")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    default_writer = from_environment()
    case_ids = sorted({p["case_id"] for p in index["cases"]})

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with CaseSystem(meetings) as case_system:
            app.state.case_system = case_system
            yield

    app = FastAPI(title="Legal Desk", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith(("/docs", "/openapi")):
            response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/cases")
    def cases() -> list[str]:
        return case_ids

    @app.post("/api/ask")
    async def ask(body: Question) -> dict:
        question = body.question.strip()
        if not question:
            raise HTTPException(422, "The question is empty")
        if body.scope == "case" and body.case_id not in case_ids:
            raise HTTPException(404, "Unknown case")
        case_id = body.case_id if body.scope == "case" else None
        return await answer(index, body.scope, case_id, question, app.state.case_system, writer or default_writer)

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
