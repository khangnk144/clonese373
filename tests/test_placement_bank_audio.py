"""Bank audio for Listening: a read-only route over data/bank/audio (mp3 only, no traversal) and
same-origin audio URLs accepted by the loader only when the file exists."""

import pytest
from placement_api_support import build

from agent.placement.bank import AUDIO_DIR, _empty_report, _scan_objective, build_content
from evals.placement_fixtures import fixture_bank

ATTEMPT = "0000000a" + "0" * 24
ROUTE = "/api/placement/audio/"
REAL_FILE = "ls-cooking-class.mp3"


@pytest.fixture
def client(tmp_path):
    client, service = build(tmp_path)
    yield client
    service.store.close()


def test_bank_audio_is_served_as_mpeg(client):
    response = client.get(ROUTE + REAL_FILE)
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.content == (AUDIO_DIR / REAL_FILE).read_bytes()


def test_range_requests_get_partial_content_for_seeking(client):
    data = (AUDIO_DIR / REAL_FILE).read_bytes()
    size = len(data)
    whole = client.get(ROUTE + REAL_FILE, headers={"Range": "bytes=0-"})
    assert whole.status_code == 206 and whole.content == data
    assert whole.headers["content-range"] == f"bytes 0-{size - 1}/{size}"
    assert whole.headers["accept-ranges"] == "bytes"
    part = client.get(ROUTE + REAL_FILE, headers={"Range": "bytes=1000-1999"})
    assert part.status_code == 206 and part.content == data[1000:2000]
    assert part.headers["content-range"] == f"bytes 1000-1999/{size}"
    assert part.headers["content-length"] == "1000"
    tail = client.get(ROUTE + REAL_FILE, headers={"Range": "bytes=-500"})
    assert tail.status_code == 206 and tail.content == data[-500:]
    beyond = client.get(ROUTE + REAL_FILE, headers={"Range": f"bytes={size}-"})
    assert beyond.status_code == 416 and beyond.headers["content-range"] == f"bytes */{size}"


@pytest.mark.parametrize("name", [
    "..%2Flistening.json", "..%2F..%2F..%2Fagent%2Fconfig.py", "%2E%2E%2Freading.json",
    "listening.json", "ls-cooking-class.wav", "LS-COOKING-CLASS.MP3", "missing.mp3",
    ".mp3", "ls-cooking-class.mp3%00.json", "sub%2Fls-cooking-class.mp3",
])
def test_anything_but_an_existing_mp3_in_the_audio_folder_is_404(client, name):
    assert client.get(ROUTE + name).status_code == 404


def test_traversal_in_the_path_never_reaches_bank_files(client):
    response = client.get(ROUTE + "../../bank/listening.json")
    assert response.status_code == 404 and "transcript" not in response.text


def listening_with(url):
    bank = fixture_bank()
    bank["listening"][0]["audio_url"] = url
    return bank


def excluded_reasons(bank):
    report, pool, stimuli = _empty_report(), {"reading": [], "listening": []}, {}
    _scan_objective("listening", bank["listening"], True, report, pool, stimuli)
    return {e["reason"] for e in report["excluded"] if e["stimulus_id"] == "fx-ls-low-1"}


def test_same_origin_url_to_an_existing_bank_file_is_accepted():
    bank = listening_with(ROUTE + REAL_FILE)
    assert excluded_reasons(bank) == set()
    content = build_content(bank, ATTEMPT, allow_drafts=True)
    assert content["stimuli"]["fx-ls-low-1"]["audio_url"] == ROUTE + REAL_FILE


def test_absolute_http_url_still_works():
    assert excluded_reasons(listening_with("https://example.invalid/fx.mp3")) == set()


@pytest.mark.parametrize("url,reason", [
    (ROUTE + "not-there.mp3", "missing_audio_file"),
    (ROUTE + "../listening.json", "missing_audio_url"),
    (ROUTE + "ls-cooking-class.wav", "missing_audio_url"),
    ("audio/" + REAL_FILE, "missing_audio_url"),
    ("ftp://example.invalid/x.mp3", "missing_audio_url"),
    (None, "missing_audio_url"),
])
def test_other_audio_urls_exclude_the_script(url, reason):
    assert excluded_reasons(listening_with(url)) == {reason}
