"""Turn a validated model draft into the final WritingAssessment (code decides numbers and flags)."""

import time

from agent.config import DISCLAIMER
from agent.writing.checks import compute_writing_band
from agent.writing.graph import WRITING_PROMPT_VERSION
from agent.writing.models import CRITERIA_BY_TASK, WritingAssessment
from agent.writing.off_topic_caps import cap_note, caps_for, off_topic_level
from agent.writing.retrieval import retrieve_exact_band

CAP_QUERY = "response is off-topic, unrelated to the prompt or task"


def cap_descriptor(store, embedder, trace, test_part, criterion, cap) -> str:
    """Retrieve (and trace, metadata only) the descriptor chunk at the cap band; return its id."""
    args = {"test_part": test_part, "k": 1, "caller": "code", "requests": [
        {"criterion": criterion, "band": cap, "query_chars": len(CAP_QUERY)}]}
    started = time.perf_counter()
    trace.emit("tool_started", tool="retrieve_descriptors", arguments=args)
    hits = retrieve_exact_band(store, embedder, test_part=test_part, criterion=criterion,
                               band=cap, query=CAP_QUERY)
    if not hits:
        trace.emit("tool_error", tool="retrieve_descriptors", arguments=args,
                   error_type="NoDescriptor")
        raise ValueError(f"Không có descriptor band {cap} cho {criterion}.")
    trace.emit("tool_completed", tool="retrieve_descriptors", arguments=args,
               result={"chunk_ids": {criterion: [hits[0]["chunk_id"]]}},
               duration_ms=round((time.perf_counter() - started) * 1000))
    return hits[0]["chunk_id"]


def build_assessment(attempt, draft: dict, descriptor_version: str, run_id: str, trace,
                     store, embedder) -> dict:
    """`attempt.checks` holds the deterministic results (word_count, plagiarism, relevance, flags).

    Code and model off-topic judgements stay separate facts; their agreement sets the level."""
    item, essay, checks = attempt.bank_item, attempt.essay, attempt.checks
    task_type = item["task_type"]
    code_off_topic = checks["relevance"]["off_topic"]
    level = off_topic_level(code_off_topic, draft["task_relevance"])
    caps = caps_for(level)
    by_name = {c["criterion"]: c for c in draft["criteria"]}
    criteria, capped = [], {}
    for name in CRITERIA_BY_TASK[task_type]:  # canonical order
        criterion = by_name[name]
        for evidence in criterion["evidence"]:
            start = essay.index(evidence["quote"])  # the agent loop validated it is a substring
            evidence.update(start_char=start, end_char=start + len(evidence["quote"]))
        cap = caps.get(name)
        if cap is not None and criterion["band"] > cap:
            capped[name] = {"criterion": name, "original_band": criterion["band"],
                            "capped_band": cap}
            criterion["band"] = cap
            criterion["comment"] += cap_note(level, cap)
            if level == "confirmed":  # the cap is grounded in the descriptor at the cap band
                ref = cap_descriptor(store, embedder, trace, f"writing_{task_type}", name, cap)
                if ref not in criterion["descriptor_refs"]:
                    criterion["descriptor_refs"].append(ref)
        criteria.append(criterion)
    if capped:
        trace.emit("band_capped", level=level, code_off_topic=code_off_topic,
                   model_task_relevance=draft["task_relevance"], criteria=list(capped.values()))
    flags = list(checks["flags"])
    if level != "none" and "off_topic" not in flags:
        flags.append("off_topic")
    result = {
        "task_type": task_type, "item_id": item["item_id"], "word_count": checks["word_count"],
        "criteria": criteria, "overall_band": compute_writing_band([c["band"] for c in criteria]),
        "corrections": draft["corrections"], "flags": flags,
        "plagiarism": {k: checks["plagiarism"][k]
                       for k in ("score", "threshold", "flagged", "corpus_available")},
        "relevance": {"similarity": checks["relevance"]["similarity"],
                      "keyword_coverage": checks["relevance"]["keyword_coverage"],
                      "code_off_topic": code_off_topic,
                      "model_task_relevance": draft["task_relevance"],
                      "off_topic_level": level, "off_topic": level != "none"},
        "disclaimer": DISCLAIMER, "run_id": run_id, "prompt_version": WRITING_PROMPT_VERSION,
        "descriptor_version": descriptor_version,
        "bank_provenance": {
            "item_id": item["item_id"], "version": attempt.bank_version, "source": item["source"],
            "verification": item.get("verification", {}).get("status"),
        },
        "essay": essay,
    }
    return WritingAssessment.model_validate(result).model_dump()
