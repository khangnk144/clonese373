"""Every skills/*/SKILL.md is well formed and agrees with the code that loads it."""

import re

import pytest

from agent.config import ROOT
from agent.srs.coach import SKILL_PATH as VOCAB_SKILL_PATH
from agent.srs.coach import SKILL_VERSION, VocabCoach
from agent.srs.tools import SrsTools
from agent.tools import Toolset
from agent.trace import Trace
from agent.writing.tools import SKILL_PATH as WRITING_SKILL_PATH
from agent.writing.tools import WritingToolset
from agent.writing.vector_store import VectorStore
from evals.writing_fixtures import HashedBagOfWordsEmbedder

SKILLS = ROOT / "skills"
FOLDERS = sorted(p.name for p in SKILLS.iterdir() if p.is_dir())
SECTIONS = ["When to use", "Contract", "Steps", "Constraints", "Example", "Final check"]
TOOL_NAME = re.compile(r"\b(load_skill|retrieve_descriptors|compute_band|srs_[a-z_]+)\b")


def parse(folder):
    text = (SKILLS / folder / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", text, re.DOTALL)
    assert match, f"{folder}: SKILL.md must start with a --- frontmatter block"
    fields = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    return {k.strip(): v.strip() for k, v in fields.items()}, match.group(2)


def loaded_version(trace):
    return next(e["version"] for e in trace.events if e["event"] == "skill_loaded")


def test_the_three_skills_are_present():
    assert FOLDERS == ["speaking-examiner", "vocab-coach", "writing-assessment"]


@pytest.mark.parametrize("folder", FOLDERS)
def test_frontmatter_has_name_description_and_integer_version(folder):
    fields, _ = parse(folder)
    assert set(fields) == {"name", "description", "version"}
    assert fields["name"] == folder
    assert len(fields["description"]) >= 20
    assert fields["version"].isdigit() and int(fields["version"]) >= 1


@pytest.mark.parametrize("folder", FOLDERS)
def test_body_has_every_required_section_in_order(folder):
    _, body = parse(folder)
    headings = re.findall(r"^# (.+)$", body, re.MULTILINE)
    assert headings == SECTIONS


@pytest.mark.parametrize("folder, names", [
    ("speaking-examiner", set(Toolset.schemas)),
    ("writing-assessment", set(WritingToolset.schemas)),
    ("vocab-coach", set(SrsTools.names) | {"load_skill"}),
])
def test_every_tool_the_skill_names_exists_in_that_use_cases_toolset(folder, names):
    _, body = parse(folder)
    mentioned = set(TOOL_NAME.findall(body))
    assert mentioned and mentioned <= names, mentioned - names
    assert "load_skill" in mentioned
    assert names <= mentioned | {"load_skill"}


def test_code_loads_the_skill_files_that_exist():
    assert WRITING_SKILL_PATH == SKILLS / "writing-assessment" / "SKILL.md"
    assert VOCAB_SKILL_PATH == SKILLS / "vocab-coach" / "SKILL.md"
    assert VOCAB_SKILL_PATH.is_file() and WRITING_SKILL_PATH.is_file()


def test_speaking_skill_version_matches_what_load_skill_reports(tmp_path):
    trace = Trace(tmp_path)
    result = Toolset().execute("load_skill", {"name": "speaking-examiner"}, trace)
    assert result["content"] == (SKILLS / "speaking-examiner" / "SKILL.md").read_text(encoding="utf-8")
    assert str(loaded_version(trace)) == parse("speaking-examiner")[0]["version"]


def test_writing_skill_version_matches_what_load_skill_reports(tmp_path):
    embedder = HashedBagOfWordsEmbedder()
    toolset = WritingToolset("task2", VectorStore(tmp_path / "index.sqlite3"), embedder)
    trace = Trace(tmp_path)
    toolset.execute("load_skill", {"name": "writing-assessment"}, trace)
    assert str(loaded_version(trace)) == parse("writing-assessment")[0]["version"]


def test_vocab_coach_version_constant_and_event_match_frontmatter(tmp_path):
    expected = parse("vocab-coach")[0]["version"]
    assert str(SKILL_VERSION) == expected
    trace = Trace(tmp_path)
    VocabCoach(model=None, tools=None, trace=trace).load_skill()
    assert str(loaded_version(trace)) == expected
