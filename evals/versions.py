"""Per-use-case model, prompt and data versions stamped on every offline eval report.

Prompt versions are read from the constants the code itself uses. A data version is the
content hash of the data files the use case's offline cases read, so a changed bank shows up
as a changed version even when nobody bumped a label."""

import hashlib
import subprocess

from agent.config import PROMPT_VERSION, ROOT
from agent.mock_grading import MOCK_SPEAKING_PROMPT_VERSION
from agent.panel.roles import EXAMINER_PROMPT_VERSIONS, MODERATOR_PROMPT_VERSION
from agent.placement.bank import bank_version as placement_bank_version
from agent.placement.estimator import PLACEMENT_PROMPT_VERSION
from agent.reports.assistant import PROMPT_VERSION as REPORT_ASSISTANT_PROMPT
from agent.reports.compose import PROMPT_VERSION as REPORT_SUGGEST_PROMPT
from agent.srs.coach import SKILL_VERSION as VOCAB_COACH_SKILL_VERSION
from agent.writing.graph import WRITING_PROMPT_VERSION
from evals.placement_fixtures import fixture_bank

OFFLINE_MODEL = "SCRIPTED_OFFLINE_ONLY"
NO_MODEL = "NONE"
# use case -> (model, prompt version, data files read by its offline cases)
SOURCES = {
    "UC-02": (OFFLINE_MODEL, WRITING_PROMPT_VERSION,
              ("data/bank/writing.json", "data/corpus/self_written_samples.json")),
    "UC-03": (OFFLINE_MODEL, PROMPT_VERSION, ("data/bank/speaking.json",)),
    "UC-06": (OFFLINE_MODEL, f"vocab-coach-skill-v{VOCAB_COACH_SKILL_VERSION}",
              ("data/srs/grading_labelled.json",)),
    "UC-07": (OFFLINE_MODEL, "+".join([*EXAMINER_PROMPT_VERSIONS.values(), MODERATOR_PROMPT_VERSION]),
              ("data/bank/writing.json",)),
    "UC-09": (OFFLINE_MODEL, f"{MOCK_SPEAKING_PROMPT_VERSION}+{WRITING_PROMPT_VERSION}",
              ("data/bank/mock_papers.json", "data/bank/reading.json", "data/bank/listening.json")),
    "UC-10": (OFFLINE_MODEL, f"{REPORT_ASSISTANT_PROMPT}+{REPORT_SUGGEST_PROMPT}",
              ("data/demo/accounts.json", "data/demo/history.json")),
    "UC-11": (NO_MODEL, None, ("data/mcp/approved_tools.json", "data/bank/speaking.json")),
}


def file_version(paths) -> str:
    digest = hashlib.sha256()
    for relative in paths:
        path = ROOT / relative
        digest.update(relative.encode() + (path.read_bytes() if path.is_file() else b"<missing>"))
    return digest.hexdigest()[:12]


def _git(*args) -> str | None:
    try:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              timeout=30, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip()


def git_commit() -> str | None:
    """HEAD of the working tree the eval ran in; None when git or the repository is missing."""
    return _git("rev-parse", "HEAD") or None


def git_dirty() -> bool | None:
    """True when tracked files differ from HEAD, so the commit alone does not describe the code."""
    status = _git("status", "--porcelain", "--untracked-files=no")
    return None if status is None else bool(status)


def use_case_versions() -> dict:
    versions = {"UC-01": {"model": OFFLINE_MODEL, "prompt_version": PLACEMENT_PROMPT_VERSION,
                          "data_version": placement_bank_version(fixture_bank())}}
    for use_case, (model, prompt, files) in SOURCES.items():
        versions[use_case] = {"model": model, "prompt_version": prompt,
                              "data_version": file_version(files)}
    return dict(sorted(versions.items()))
