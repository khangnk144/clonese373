import pytest

from agent.progress.store import ProgressStore


@pytest.fixture
def store(tmp_path):
    return ProgressStore(tmp_path / "p.sqlite3", clock=lambda: 2_000_000_000.0)


def test_find_by_attempt_skill_and_task(store):
    for skill in ("reading", "writing"):
        store.record_score(learner_id="l-a", skill=skill, uc="uc09", attempt_ref="x1",
                           task="section", ai_band=6.0)
    store.record_score(learner_id="l-a", skill="writing", uc="uc01", attempt_ref="x1", ai_band=5.0)
    assert len(store.find("uc09", "x1")) == 2
    assert [r.skill for r in store.find("uc09", "x1", skill="writing")] == ["writing"]
    assert len(store.find("uc09", "x1", task="section")) == 2
    assert store.find("uc09", "x1", task="full") == []
    assert store.find("uc09", "other") == []
    assert [r.uc for r in store.find("uc01", "x1", task=None)] == ["uc01"]
