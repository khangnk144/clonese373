"""Runs the offline UC-07 eval cases (scripted examiners/moderator on the real WritingAgent)."""

import pytest

pytest.importorskip("langgraph")

from evals.panel_cases import PANEL_CASES  # noqa: E402


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


@pytest.mark.parametrize("name,case", PANEL_CASES, ids=[n for n, _ in PANEL_CASES])
def test_panel_case(tmp_path, name, case):
    case(tmp_path / name)
