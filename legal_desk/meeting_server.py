"""MCP server for the mock case system. It has one read-only tool."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from .paths import MEETINGS

server = MCPServer("legal-desk-case-system")


def next_meeting(case_id: str, source: Path, now: datetime | None = None) -> dict[str, Any]:
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    if case_id not in data["cases"]:
        return {"status": "unknown_case", "case_id": case_id}
    zone = ZoneInfo(data["timezone"])
    now = now or datetime.now(zone)
    times = [
        datetime.strptime(f"{m['date']} {m['time']}", "%d.%m.%Y %H:%M").replace(tzinfo=zone)
        for m in data["meetings"]
        if m["case_id"] == case_id
    ]
    future = sorted(t for t in times if t >= now)
    if not future:
        return {"status": "none", "case_id": case_id}
    return {
        "status": "scheduled",
        "case_id": case_id,
        "starts_at": future[0].isoformat(),
        "timezone": data["timezone"],
    }


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def get_next_meeting(case_id: str) -> dict[str, Any]:
    """Return the next meeting of a case with its time zone, or an explicit state when there is none."""
    # The file is read on every call, so a change in the case system shows up at once.
    return next_meeting(case_id, Path(os.environ.get("LEGAL_DESK_MEETINGS", MEETINGS)))


if __name__ == "__main__":
    server.run(transport="stdio")
