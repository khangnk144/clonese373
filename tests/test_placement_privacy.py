"""What an open attempt must not reveal, and what DELETE must remove."""

import re

import pytest
from placement_api_support import build, forbidden_keys

from agent.placement.bank import build_content, load_placement_bank
from agent.placement.views import client_title
from evals.placement_simulator import rid

BASE = "/api/placement/attempts"


@pytest.fixture
def api(tmp_path):
    client, service = build(tmp_path)
    yield client, service
    service.store.close()


@pytest.mark.parametrize("title,shown", [
    ("Section 4 — Lecture on urban heat islands", "Lecture on urban heat islands"),
    ("Section 1 - Booking a cooking class in Hội An", "Booking a cooking class in Hội An"),
    ("SECTION 3: Students planning a survey", "Students planning a survey"),
    ("Part 2 – Welcome talk", "Welcome talk"),
    ("section2—Talk", "Talk"),
    ("Section 1 Booking a cooking class", "Booking a cooking class"),
    ("Part One — Welcome talk", "Welcome talk"),
    ("Part two: Lecture", "Lecture"),
    ("IELTS Section 2: River volunteers", "River volunteers"),
    ("IELTS Part 3 - Discussion", "Discussion"),
    ("Partly cloudy lecture", "Partly cloudy lecture"),
    ("Part of the plan", "Part of the plan"),
    ("How teenagers learn English outside the classroom",
     "How teenagers learn English outside the classroom"),
    ("Sections of a city", "Sections of a city"),
])
def test_listening_titles_never_carry_a_section_number(title, shown):
    assert client_title("listening", title) == shown


SECTION_HINT = re.compile(r"(?i)\b(section|part)[\s_-]*\w+|\bs[1-4]-")


def test_no_served_listening_title_id_or_audio_name_reveals_a_section_number():
    """Walks every listening script of the real bank, as a learner's client would see it."""
    content = build_content(load_placement_bank(), "0" * 32, allow_drafts=True)
    served = []
    for stim in content["stimuli"].values():
        if stim["kind"] != "audio":
            continue
        served += [client_title("listening", stim["title"]), stim["stimulus_id"],
                   stim["audio_url"]]
    served += [i["item_id"] for i in content["pool"]["listening"]]
    served += [i["stimulus_id"] for i in content["pool"]["listening"]]
    assert len(served) > 20
    assert [s for s in served if s and SECTION_HINT.search(s)] == []


def test_a_title_that_is_only_a_section_label_becomes_neutral():
    assert client_title("listening", "Section 4") == "Bài nghe"
    assert client_title("listening", None) == "Bài nghe"


def test_reading_titles_are_unchanged():
    assert client_title("reading", "Part 1 — Ancient Egypt") == "Part 1 — Ancient Egypt"


def test_result_of_an_open_attempt_has_no_adaptive_trace_key(api):
    client, _ = api
    aid = client.post(BASE, json={"request_id": rid()}).json()["attempt_id"]
    envelope = client.get(f"{BASE}/{aid}/result").json()
    assert envelope["status"] == "processing" and "adaptive_trace" not in envelope
    assert not forbidden_keys(envelope)


def test_delete_also_removes_the_attempt_trace_file(api):
    client, service = api
    view = client.post(BASE, json={"request_id": rid()}).json()
    path = service.trace_dir / f"{view['run_id']}.jsonl"
    assert path.exists()
    assert client.delete(f"{BASE}/{view['attempt_id']}").status_code == 204
    assert not path.exists()
    assert client.get(f"{BASE}/{view['attempt_id']}").status_code == 404


def test_delete_keeps_other_attempts_traces(api):
    client, service = api
    first = client.post(BASE, json={"request_id": rid()}).json()
    client.post(f"{BASE}/{first['attempt_id']}/cancel", json={"request_id": rid(),
                                                             "confirmed": True})
    second = client.post(BASE, json={"request_id": rid()}).json()
    assert client.delete(f"{BASE}/{second['attempt_id']}").status_code == 204
    assert (service.trace_dir / f"{first['run_id']}.jsonl").exists()
    assert not (service.trace_dir / f"{second['run_id']}.jsonl").exists()
