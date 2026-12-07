"""Rule checks for the four question banks in data/bank (stdlib only).

Usage:
    python3 scripts/validate_bank.py              # per-item report, exit 1 on violations
    python3 scripts/validate_bank.py --markdown   # Markdown, for docs/bank/validation-report.md

Word-counting rule (documented in docs/data_sources.md):
  * Reading: body words of the passage = whitespace-separated tokens that contain a letter or a
    digit, excluding the first non-empty line (the title) and lines that are a single capital
    letter (paragraph labels A, B, ...). "seasons—Akhet" without spaces counts as one word.
  * Listening: the transcript with speaker labels ("RECEPTIONIST:" at line start) removed,
    counted the same way.
Violations make the exit code non-zero. Warnings (draft status, ...) do not.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the diagram rules are shared with the loader (stdlib-only module)
from agent.mock_manifest import (  # noqa: E402
    load_banks,
    load_manifest,
    manifest_report,
)
from agent.question_groups import group_problems  # noqa: E402
from agent.writing.diagram_validation import DIAGRAM_TYPES, validate_diagram_charts  # noqa: E402

BANK = ROOT / "data" / "bank"

SOURCES = {"self_written", "llm_generated_verified", "open_license", "llm_generated"}
LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "Public-Domain"}
META = ("item_id", "skill", "question_type", "topic", "target_band", "source", "license", "author",
        "created_at")
CHOICE = {"multiple_choice", "true_false_not_given", "yes_no_not_given"}
LABELLED = {"matching", "multiple_select"}  # answer_key is an option label of the group
NOT_GIVEN_TYPES = {"true_false_not_given", "yes_no_not_given"}
TFNG = ["True", "False", "Not Given"]
TASK2_TYPES = {"opinion", "discussion", "problem_solution", "advantages_disadvantages",
               "two_part_question"}
LABEL_LINE = re.compile(r"^[A-Z]$")
SPEAKER = re.compile(r"^[A-Z][A-Z .'’-]{1,30}:\s*", re.M)
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + (f"-{ONES[n % 10]}" if n % 10 else "")
    if n < 1000 and n % 100 == 0:
        return f"{ONES[n // 100]} hundred"
    return str(n)


def count_words(text: str) -> int:
    return len([t for t in text.split() if re.search(r"\w", t)])


def reading_body_words(passage: str) -> int:
    lines = [ln.strip() for ln in passage.splitlines() if ln.strip()]
    body = [ln for ln in lines[1:] if not LABEL_LINE.match(ln)]
    return count_words("\n".join(body))


def listening_body_words(transcript: str) -> int:
    return count_words(SPEAKER.sub("", transcript))


def norm(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip().lower()


def span_fragments(span: str) -> list[str]:
    return [f.strip() for f in re.split(r"\.\.\.|…", span) if f.strip()]


def span_in_text(span: str, text: str) -> bool:
    haystack = norm(text)
    return all(norm(f) in haystack for f in span_fragments(span))


def answer_variants(answer: str) -> set[str]:
    """The answer as written, plus its spoken form when it is a plain number ('$30' -> thirty)."""
    variants = {norm(answer)}
    plain = answer.strip().lstrip("$£€").replace(",", "")
    if plain.isdigit():
        words = number_words(int(plain))
        variants |= {norm(words), norm(words.replace("-", " "))}
    return variants


def spelled_in_text(answer: str, text: str) -> bool:
    """Name spelled out letter by letter in the recording ('H, A, R, T, L, E, Y')."""
    letters = ", ".join(answer.upper().replace(" ", ""))
    return letters in text.upper()


def answer_in_text(answer: str, text: str) -> bool:
    hay = norm(text)
    if any(re.search(rf"(?<!\w){re.escape(v)}(?!\w)", hay) for v in answer_variants(answer)):
        return True
    return answer.isalpha() and spelled_in_text(answer, text)


def check_meta(item: dict, out: list, warn: list) -> None:
    for key in META:
        if item.get(key) in (None, "", []):
            out.append(f"missing metadata field: {key}")
    source = item.get("source")
    if source not in SOURCES:
        out.append(f"source {str(source)[:40]!r} not an allowed provenance value")
    if item.get("license") not in LICENSES:
        out.append(f"license {item.get('license')!r} not in {sorted(LICENSES)}")
    ver = item.get("verification") or {}
    if source == "llm_generated":
        warn.append("draft: llm_generated, pending human review")
        if ver.get("status") != "pending_human_review" or ver.get("reviewer"):
            out.append("llm_generated item must honestly stay pending_human_review")
    if source == "llm_generated_verified" and not (
            ver.get("status") == "approved" and ver.get("reviewer") and ver.get("reviewed_at")):
        out.append("llm_generated_verified needs verification approved + reviewer + reviewed_at")
    if source == "open_license":
        if not str(item.get("source_url", "")).startswith("http"):
            out.append("open_license item needs source_url")
        if not str(item.get("attribution", "")).strip():
            out.append("open_license item needs attribution")
    band = item.get("target_band")
    if not (isinstance(band, list) and len(band) == 2 and all(
            isinstance(x, (int, float)) and 0 <= x <= 9 for x in band) and band[0] <= band[1]):
        out.append("target_band must be [low, high] within 0-9")


def check_question(q: dict, text: str, out: list, warn: list, word_limit_unit: str) -> None:
    qid = q.get("question_id", "?")
    qtype = q.get("question_type")
    key = q.get("answer_key")
    if not isinstance(key, str) or not key.strip():
        out.append(f"{qid}: answer_key missing")
        return
    if qtype in CHOICE:
        options = q.get("options") or []
        if key not in options:
            out.append(f"{qid}: answer_key not in options")
        # TFNG/YNNG option lists and MCQ option counts are checked by group_problems.
    elif qtype in LABELLED:
        pass  # key vs the group's option labels: group_problems
    elif qtype == "short_answer":
        limit = q.get("word_limit")
        if not isinstance(limit, int) or limit < 1:
            out.append(f"{qid}: short_answer needs integer word_limit")
        elif len(key.split()) > limit:
            out.append(f"{qid}: answer '{key}' exceeds word_limit {limit}")
        if not answer_in_text(key, text):
            out.append(f"{qid}: answer '{key}' not found verbatim in the {word_limit_unit}")
    else:
        out.append(f"{qid}: unknown question_type {qtype!r}")
    span = q.get("evidence_span", "")
    if qtype in NOT_GIVEN_TYPES and key == "Not Given":
        if span.strip():
            out.append(f"{qid}: NOT GIVEN item must have an empty evidence_span")
    else:
        if not span.strip():
            out.append(f"{qid}: evidence_span missing")
        elif not span_in_text(span, text):
            out.append(f"{qid}: evidence_span not found verbatim in the {word_limit_unit}")
        elif qtype == "short_answer" and not answer_in_text(key, span):
            out.append(f"{qid}: evidence_span does not contain the answer")


def check_rl(item: dict, skill: str, out: list, warn: list) -> dict:
    text = item.get("passage" if skill == "reading" else "transcript", "")
    questions = item.get("questions", [])
    if skill == "reading":
        words, lo, hi, qlo, qhi = reading_body_words(text), 600, 900, 8, 14
    else:
        words, lo, hi, qlo, qhi = listening_body_words(text), 400, 700, 8, 10
    if not lo <= words <= hi:
        out.append(f"{words} words outside {lo}-{hi}")
    if not qlo <= len(questions) <= qhi:
        out.append(f"{len(questions)} questions outside {qlo}-{qhi}")
    # "Question type" in the assignment = the IELTS task type, i.e. the group type.
    types = {g.get("type") for g in item.get("question_groups", [])}
    if skill == "reading" and len(types) < 3:
        out.append(f"only {len(types)} question types (need >= 3)")
    unit = "passage" if skill == "reading" else "transcript"
    for q in questions:
        check_question(q, text, out, warn, unit)
    out.extend(group_problems(item, skill))
    ids = [q.get("question_id") for q in questions]
    if len(ids) != len(set(ids)):
        out.append("duplicate question_id")
    return {"words": words, "questions": len(questions), "types": len(types)}


def check_writing(item: dict, out: list, warn: list) -> dict:
    task = item.get("task_type")
    if task not in {"task1", "task2"}:
        out.append("task_type must be task1|task2")
    if not str(item.get("prompt", "")).strip():
        out.append("prompt missing")
    if task == "task1" and item.get("question_type") in DIAGRAM_TYPES:
        try:
            validate_diagram_charts(item["question_type"], item.get("charts"))
        except ValueError as exc:
            out.append(f"diagram: {exc}")
        if item["question_type"] == "map" and not item.get("changes"):
            out.append("map needs a changes list (grading reference)")
        if not item.get("key_features"):
            out.append("task1 needs key_features")
        if not item.get("data_note"):
            warn.append("no data_note (invented-data disclaimer)")
    elif task == "task1":
        charts = item.get("charts") or []
        if not charts:
            out.append("task1 needs charts (table/chart data)")
        for chart in charts:
            cols, rows = chart.get("columns"), chart.get("rows")
            if not cols or not rows or any(len(r) != len(cols) for r in rows):
                out.append("chart columns/rows missing or ragged")
        if not item.get("data_note"):
            warn.append("no data_note (invented-data disclaimer)")
    return {"task": task, "type": item.get("question_type")}


def check_speaking(item: dict, out: list, warn: list) -> dict:
    p1 = item.get("part1") or []
    cue = item.get("cue_card") or {}
    bullets = cue.get("bullets") or []
    pool = item.get("part3_question_pool") or []
    if not 4 <= len(p1) <= 6:
        out.append(f"part1 has {len(p1)} questions (need 4-6)")
    if not str(cue.get("prompt", "")).strip() or not 3 <= len(bullets) <= 4:
        out.append("cue card needs a prompt and 3-4 bullets")
    if not pool:
        out.append("no Part 3 questions")
    return {"part1": len(p1), "bullets": len(bullets), "part3": len(pool)}


def load(skill: str, bank_dir: Path) -> list:
    return json.loads((bank_dir / f"{skill}.json").read_text(encoding="utf-8"))


def check_papers(bank_dir: Path) -> dict:
    """Per paper: errors (always violations), missing content (a violation only when the manifest
    says status "ready"), and the status itself."""
    manifest = load_manifest(bank_dir)
    reports = manifest_report(manifest, load_banks(bank_dir))
    return {n: {"status": manifest[n]["status"], **r} for n, r in sorted(reports.items())}


def validate(bank_dir: Path = BANK) -> dict:
    """Return {"items": [...], "bank": [...]}; each item has errors/warnings lists."""
    report = {"items": [], "bank": []}
    all_ids: set[str] = set()
    counts: dict[str, int] = {}
    for skill in ("reading", "listening", "writing", "speaking"):
        items = load(skill, bank_dir)
        for item in items:
            out: list[str] = []
            warn: list[str] = []
            if item.get("skill") != skill:
                out.append(f"skill field {item.get('skill')!r} != {skill}")
            if item.get("item_id") in all_ids:
                out.append("duplicate item_id")
            all_ids.add(item.get("item_id"))
            check_meta(item, out, warn)
            check = {"reading": lambda: check_rl(item, "reading", out, warn),
                     "listening": lambda: check_rl(item, "listening", out, warn),
                     "writing": lambda: check_writing(item, out, warn),
                     "speaking": lambda: check_speaking(item, out, warn)}[skill]
            stats = check()
            key = skill if skill not in ("writing",) else f"writing_{item.get('task_type')}"
            counts[key] = counts.get(key, 0) + 1
            report["items"].append({"skill": skill, "item_id": item.get("item_id"),
                                    "stats": stats, "errors": out, "warnings": warn})
        if skill == "writing":
            types = {i.get("question_type") for i in items if i.get("task_type") == "task2"}
            if not TASK2_TYPES <= types:
                report["bank"].append(f"writing task2 missing types {sorted(TASK2_TYPES - types)}")
    for key, need in (("reading", 6), ("listening", 4), ("writing_task1", 10),
                      ("writing_task2", 10), ("speaking", 10)):
        if counts.get(key, 0) < need:
            report["bank"].append(f"{key}: {counts.get(key, 0)} items (need >= {need})")
    report["counts"] = counts
    report["papers"] = check_papers(bank_dir)
    return report


def paper_violations(report: dict) -> list[str]:
    out = []
    for number, p in report["papers"].items():
        out += [f"paper {number}: {e}" for e in p["errors"]]
        if p["status"] == "ready":
            out += [f"paper {number} is marked ready but incomplete: {m}" for m in p["missing"]]
    return out


def violations(report: dict) -> int:
    return (len(report["bank"]) + sum(len(i["errors"]) for i in report["items"])
            + len(paper_violations(report)))


def render(report: dict, markdown: bool) -> str:
    lines = []
    if markdown:
        lines += ["# Báo cáo kiểm tra ngân hàng đề (tự động)", "",
                  "Sinh bởi `python3 scripts/validate_bank.py --markdown`. Quy tắc đếm từ và các "
                  "luật kiểm tra: xem docstring của script và `docs/data_sources.md`. Báo cáo chỉ "
                  "kiểm tra quy tắc máy kiểm được; nội dung vẫn cần người duyệt.", "",
                  f"Số mục: {report['counts']}", "",
                  f"**Vi phạm: {violations(report)}**", "",
                  "| skill | item_id | thống kê | kết quả |", "|---|---|---|---|"]
    for it in report["items"]:
        status = "OK" if not it["errors"] else "; ".join(it["errors"])
        if it["warnings"]:
            status += " (cảnh báo: " + "; ".join(it["warnings"]) + ")"
        stats = ", ".join(f"{k}={v}" for k, v in it["stats"].items())
        if markdown:
            lines.append(f"| {it['skill']} | `{it['item_id']}` | {stats} | {status} |")
        else:
            lines.append(f"[{'FAIL' if it['errors'] else 'ok  '}] {it['skill']:9} "
                         f"{it['item_id']:34} {stats} :: {status}")
    lines.append("")
    for number, p in report["papers"].items():
        todo = "; ".join(p["missing"]) or "complete"
        lines.append(f"- Paper {number} ({p['status']}): {todo}" if markdown
                     else f"[paper {number}] {p['status']}: {todo}")
    for problem in [*report["bank"], *paper_violations(report)]:
        lines.append(f"- BANK: {problem}" if markdown else f"[FAIL] BANK: {problem}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    report = validate()
    sys.stdout.write(render(report, "--markdown" in argv))
    return 1 if violations(report) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
