import pytest

from agent.mock_exam import Checkpoint, ExamStore
from tests.mock_paper_fixtures import three_paper_bank


@pytest.mark.parametrize("number", [1, 2, 3])
def test_paper_clock_and_durable_pause(tmp_path, number):
    now = [100.0]
    path = tmp_path / "mock.sqlite3"
    bank = three_paper_bank(tmp_path / "bank")
    store = ExamStore(path, lambda: now[0], bank_dir=bank)
    view = store.create(number)

    def save(**kwargs):
        nonlocal view
        fields = {k: view[k] for k in ("revision", "skill", "cursor", "answers", "marks")}
        view = store.save(view["id"], Checkpoint(**(fields | kwargs)))

    for skill, minutes, groups in [
        ("listening", 40, 4),
        ("reading", 60, 3),
        ("writing", 60, 2),
        ("speaking", 15, 3),
    ]:
        assert view["skill"] == skill and view["remaining"] == minutes * 60
        assert len({q["group"] for q in view["questions"]}) == groups
        now[0] += 17
        save(timer_action="pause", answers={"1": "draft"}, cursor=1)
        assert view["paused"] and view["remaining"] == minutes * 60 - 17
        now[0] += 86400
        store = ExamStore(path, lambda: now[0], bank_dir=bank)
        assert store.reopen(view["id"]) == view
        with pytest.raises(ValueError):
            save(confirm_submit=True)
        save(timer_action="resume")
        assert not view["paused"] and view["answers"]["1"] == "draft" and view["cursor"] == 1
        if skill == "listening":
            now[0] += 1800 - 17
            save()
            assert view["remaining"] == 600
            now[0] += 600
            save()
            assert view["remaining"] == 0
        save(confirm_submit=True)
    assert view["skill"] == "done"
