"""Helpers for the UC-11 evals and tests: real stdio/HTTP servers, a real UC-09 attempt, audit/trace readers."""

import asyncio
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import asynccontextmanager, closing
from pathlib import Path

from mcp import Client

from agent.auth.store import AuthStore
from agent.config import ROOT
from agent.mcp_client import bank_server
from agent.mock_exam import Checkpoint, ExamStore

LEARNER = "learner-a"
OTHER = "learner-b"
LISTENING_ITEM = "ls-cooking-class"
READING_ITEM = "rd-green-roofs-11"
GOOD_ITEM = {
    "item_id": "rd-proposed-01", "skill": "reading", "question_type": "mixed_reading",
    "topic": "Urban beekeeping", "target_band": [5, 7], "source": "self_written",
    "license": "CC-BY-4.0", "author": "teacher-x", "passage": "Short passage.",
}


def exam_with_listening_submitted(runtime: Path, owner: str = LEARNER) -> str:
    """A real UC-09 exam owned by `owner` whose Listening section is submitted (Reading is not)."""
    store = ExamStore(runtime / "mock.sqlite3", trace_dir=runtime / "exam-traces")
    view = store.create(1)
    AuthStore(runtime / "auth.sqlite3").set_owner("mock_exam", view["id"], owner)
    fields = {k: view[k] for k in ("revision", "skill", "answers", "cursor", "marks")}
    assert fields["skill"] == "listening"
    store.save(view["id"], Checkpoint(**fields, confirm_submit=True))
    return view["id"]


def exam_untouched(runtime: Path, owner: str = LEARNER) -> str:
    store = ExamStore(runtime / "mock.sqlite3", trace_dir=runtime / "exam-traces")
    view = store.create(1)
    AuthStore(runtime / "auth.sqlite3").set_owner("mock_exam", view["id"], owner)
    return view["id"]


@asynccontextmanager
async def stdio_client(runtime: Path, scope: str, learner: str | None = LEARNER):
    async with Client(bank_server(scope, learner, runtime)) as client:
        yield client


def run(coro):
    return asyncio.run(coro)


async def call(client, tool: str, **arguments):
    """(is_error, structured content or error text)."""
    result = await client.call_tool(tool, arguments)
    if result.is_error:
        return True, result.content[0].text
    return False, result.structured_content


def audit_rows(runtime: Path) -> list[dict]:
    with closing(sqlite3.connect(runtime / "audit.sqlite3")) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute("SELECT * FROM audit_log ORDER BY id")]


def trace_events(runtime: Path) -> list[dict]:
    return [json.loads(line) for path in (runtime / "traces" / "mcp").glob("*.jsonl")
            for line in path.read_text(encoding="utf-8").splitlines()]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class RunningBankServer:
    """The real server as a subprocess on a free loopback port, with random per-run tokens."""

    def __init__(self, runtime: Path):
        import secrets
        self.runtime, self.port = runtime, free_port()
        self.tokens = {s: secrets.token_urlsafe(24) for s in ("learner", "teacher", "agent")}
        self.url = f"http://127.0.0.1:{self.port}/mcp"

    def __enter__(self):
        env = {**os.environ, "MCP_BANK_LEARNER_ID": LEARNER,
               **{f"MCP_BANK_TOKEN_{s.upper()}": t for s, t in self.tokens.items()}}
        self.process = subprocess.Popen(
            [sys.executable, "-m", "agent.mcp_bank", "--http", "--port", str(self.port),
             "--runtime-dir", str(self.runtime)], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.5).close()
                return self
            except OSError:
                assert self.process.poll() is None, "server exited early"
                time.sleep(0.2)
        raise AssertionError("HTTP server did not start")

    def __exit__(self, *exc):
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
