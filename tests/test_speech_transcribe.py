"""POST /api/speech/transcribe: real app and real Transcriber; only the outbound HTTP call to the
ASR gateway is replaced (httpx.MockTransport), so request building, limits and error mapping run
for real. Needs fastapi."""

import logging
import shutil
import tempfile

import pytest

pytest.importorskip("fastapi")  # the route tests run where the full dependencies are installed

import httpx  # noqa: E402
from auth_api_support import PASSWORD, seeded_auth_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from agent.audit import AuditLog  # noqa: E402
from agent.auth import AuthStore  # noqa: E402
from agent.config import AsrSettings  # noqa: E402
from agent.progress.store import ProgressStore  # noqa: E402
from agent.speech_transcribe import Transcriber  # noqa: E402
from agent.srs.store import SrsStore  # noqa: E402
from agent.storage import Store  # noqa: E402
from api.server import create_app  # noqa: E402

AUDIO = b"\x1a\x45\xdf\xa3 fake-opus-frames " * 40
SPOKEN = "my favourite hobby is playing the guitar"
SETTINGS = AsrSettings(api_key="test-key", base_url="https://llm.anlanh.space", max_bytes=10_000)


class Gateway:
    """Records what the app sent to the ASR gateway and answers as scripted."""

    def __init__(self, reply=None):
        self.requests = []
        self.reply = reply or (lambda request: httpx.Response(200, json={"text": f"  {SPOKEN} "}))

    def __call__(self, request):
        self.requests.append(request)
        return self.reply(request)


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return seeded_auth_db(tmp_path_factory.mktemp("auth-template"))


def build(tmp_path, template, gateway, settings=SETTINGS, use_default_factory=False):
    shutil.copy(template, tmp_path / "auth.sqlite3")
    transcriber = Transcriber(settings, transport=httpx.MockTransport(gateway))
    app = create_app(
        lambda: None, Store(tmp_path / "speaking.sqlite3"), tmp_path / "traces",
        allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
        auth_store=AuthStore(tmp_path / "auth.sqlite3"),
        audit_log=AuditLog(tmp_path / "audit.sqlite3"),
        progress_store=ProgressStore(tmp_path / "progress.sqlite3"), auth_required=True,
        speech_transcriber_factory=None if use_default_factory else (lambda: transcriber))
    return TestClient(app, raise_server_exceptions=False)


def login(client, username="minhanh"):
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return client


def send(client, body=AUDIO, content_type="audio/webm;codecs=opus"):
    return client.post("/api/speech/transcribe", content=body,
                       headers={"Content-Type": content_type})


def test_transcribes_and_forwards_audio_with_the_server_side_key(tmp_path, template):
    gateway = Gateway()
    client = login(build(tmp_path, template, gateway))
    response = send(client)
    assert response.status_code == 200 and response.json() == {"text": SPOKEN}
    (sent,) = gateway.requests
    assert str(sent.url) == "https://llm.anlanh.space/asr/v1/audio/transcriptions"
    assert sent.headers["authorization"] == "Bearer test-key"
    assert sent.headers["content-type"].startswith("multipart/form-data")
    assert AUDIO in sent.content and b'name="model"' in sent.content
    assert b"whisper-1" in sent.content and b'filename="answer.webm"' in sent.content
    assert "test-key" not in response.text


@pytest.mark.parametrize("content_type", ["audio/mp4", "audio/ogg", "audio/wav", "audio/mpeg"])
def test_accepts_the_formats_browsers_record(tmp_path, template, content_type):
    client = login(build(tmp_path, template, Gateway()))
    assert send(client, content_type=content_type).status_code == 200


def test_rejects_oversize_by_declared_and_by_streamed_length(tmp_path, template):
    gateway = Gateway()
    client = login(build(tmp_path, template, gateway))
    big = b"x" * (SETTINGS.max_bytes + 1)
    assert send(client, big).status_code == 413
    streamed = client.post("/api/speech/transcribe", content=(big[i:i + 1000] for i in range(0, len(big), 1000)),
                           headers={"Content-Type": "audio/webm"})
    assert streamed.status_code == 413
    assert "quá dài" in streamed.json()["detail"] and gateway.requests == []


@pytest.mark.parametrize("content_type", ["text/plain", "application/json", "video/mp4", ""])
def test_rejects_non_audio_content_types(tmp_path, template, content_type):
    gateway = Gateway()
    client = login(build(tmp_path, template, gateway))
    assert send(client, content_type=content_type).status_code == 415
    assert gateway.requests == []


def test_rejects_an_empty_recording(tmp_path, template):
    gateway = Gateway()
    client = login(build(tmp_path, template, gateway))
    assert send(client, b"").status_code == 400 and gateway.requests == []


def test_requires_a_learner_login(tmp_path, template):
    gateway = Gateway()
    app_client = build(tmp_path, template, gateway)
    assert send(app_client).status_code == 401
    login(app_client, "co.ha")  # teachers do not practise
    assert send(app_client).status_code == 403
    assert gateway.requests == []


@pytest.mark.parametrize("reply, status", [
    (lambda r: httpx.Response(500, text="boom"), 502),
    (lambda r: httpx.Response(401, json={"error": "Invalid or missing API key"}), 502),
    (lambda r: httpx.Response(200, text="<html>not json</html>"), 502),
    (lambda r: httpx.Response(200, json={"unexpected": 1}), 502),
    (lambda r: httpx.Response(400, json={"detail": "cannot decode audio"}), 422),
    (lambda r: httpx.Response(200, json={"text": "  "}), 422),
])
def test_provider_failures_become_clean_errors(tmp_path, template, reply, status):
    client = login(build(tmp_path, template, Gateway(reply)))
    response = send(client)
    assert response.status_code == status
    assert response.json()["detail"] and "test-key" not in response.text


def test_unreachable_gateway_is_a_502(tmp_path, template):
    def down(request):
        raise httpx.ConnectError("refused", request=request)

    response = send(login(build(tmp_path, template, Gateway(down))))
    assert response.status_code == 502 and "gõ câu trả lời" in response.json()["detail"]


def test_audio_and_transcript_are_never_written_to_disk_or_logs(tmp_path, template, monkeypatch,
                                                                caplog):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    client = login(build(tmp_path, template, Gateway()))
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    with caplog.at_level(logging.DEBUG):
        assert send(client).status_code == 200
    assert list(scratch.iterdir()) == []
    created = {p for p in tmp_path.rglob("*") if p.is_file()} - before
    assert all(AUDIO not in p.read_bytes() and SPOKEN.encode() not in p.read_bytes()
               for p in created)
    assert SPOKEN not in caplog.text and "fake-opus" not in caplog.text


@pytest.mark.parametrize("name, value", [("ASR_ENABLED", "0"),
                                         ("ASR_BASE_URL", "https://asr.example.com"),
                                         ("ASR_BASE_URL", "http://llm.uit.edu.vn")])
def test_disabled_or_non_allowlisted_provider_is_503_before_any_call(
        tmp_path, template, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    app_client = build(tmp_path, template, Gateway(), use_default_factory=True)
    response = send(login(app_client))
    assert response.status_code == 503 and response.json()["detail"]


def test_asr_host_defaults_to_the_llm_gateway_host(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://llm.uit.edu.vn/gemma/v1")
    monkeypatch.setenv("ASR_BASE_URL", "")
    monkeypatch.setenv("ASR_ENABLED", "1")
    settings = AsrSettings.load()
    assert settings.base_url == "https://llm.uit.edu.vn" and settings.model
