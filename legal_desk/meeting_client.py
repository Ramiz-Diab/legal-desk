"""MCP client for the case system.

The server process stays open, because starting it takes seconds. The tool is
still called for every question, and nothing is cached.
"""

import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from mcp import Client, StdioServerParameters, stdio_client

from .paths import MEETINGS, ROOT

SERVER = ["-m", "legal_desk.meeting_server"]
TIMEOUT_SECONDS = 20
REQUEST_SECONDS = 45  # the whole wait of one question: its turn, one lost connection and the answer
ISRAEL = ZoneInfo("Asia/Jerusalem")
log = logging.getLogger(__name__)


class MeetingUnavailable(RuntimeError):
    """The case system did not give a usable answer. This is not the same as 'no meeting'."""


def _client(meetings: Path) -> Client:
    parameters = StdioServerParameters(
        command=sys.executable,
        args=SERVER,
        env={"LEGAL_DESK_MEETINGS": str(meetings), "PYTHONUTF8": "1"},
        cwd=ROOT,
    )
    return Client(stdio_client(parameters), cache=None)


class CaseSystem:
    """Owns the MCP connection. One task opens, uses and closes it; a lost connection is reopened once."""

    def __init__(self, meetings: Path = MEETINGS):
        self._meetings = meetings
        self._requests: asyncio.Queue = asyncio.Queue()
        self._task: asyncio.Task | None = None

    async def __aenter__(self):
        self._task = asyncio.create_task(self._serve())
        return self

    async def __aexit__(self, *_):
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)

    async def list_tools(self) -> list:
        return (await self._ask(lambda client: client.list_tools())).tools

    async def next_meeting(self, case_id: str) -> dict:
        result = await self._ask(lambda client: client.call_tool("get_next_meeting", {"case_id": case_id}))
        return _read_result(result, case_id)

    async def _ask(self, call):
        reply = asyncio.get_running_loop().create_future()
        await self._requests.put((call, reply))
        try:
            return await asyncio.wait_for(reply, REQUEST_SECONDS)
        except TimeoutError as error:
            raise MeetingUnavailable("the meeting tool did not answer in time") from error

    async def _serve(self) -> None:
        pending, failures = None, 0
        while True:
            if failures and pending is None:
                pending = await self._requests.get()  # after a failure, reconnect only when asked
            try:
                async with asyncio.timeout(TIMEOUT_SECONDS) as limit, _client(self._meetings) as client:
                    limit.reschedule(None)
                    while True:
                        pending = pending or await self._requests.get()
                        call, reply = pending
                        if reply.done():  # nobody is waiting for it any more
                            pending = None
                            continue
                        limit.reschedule(asyncio.get_running_loop().time() + TIMEOUT_SECONDS)
                        result = await call(client)
                        limit.reschedule(None)
                        if not reply.done():
                            reply.set_result(result)
                        pending, failures = None, 0
            except Exception as error:
                log.warning("Case system connection failed: %r", error)
                failures += 1
                if pending and failures >= 2:
                    if not pending[1].done():
                        pending[1].set_exception(MeetingUnavailable("the meeting tool could not be reached"))
                    pending = None


def _read_result(result, case_id: str) -> dict:
    data = result.structured_content
    if result.is_error or not isinstance(data, dict) or data.get("case_id") != case_id:
        log.warning("Meeting tool returned an error or an unexpected result: %r", result)
        raise MeetingUnavailable("the meeting tool returned an unusable result")
    if data.get("status") == "none":
        return {"status": "none"}
    if data.get("status") == "scheduled":
        try:
            starts_at = datetime.fromisoformat(data["starts_at"])
        except (KeyError, TypeError, ValueError) as error:
            raise MeetingUnavailable("the meeting time is not valid") from error
        if starts_at.tzinfo is None:
            raise MeetingUnavailable("the meeting time has no time zone")
        return {"status": "scheduled", "starts_at": starts_at.astimezone(ISRAEL)}
    raise MeetingUnavailable(f"unexpected status {data.get('status')!r}")
