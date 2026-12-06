"""Tools the Writing agent may call, and the final-draft validator that enforces the invariants."""

import hashlib
import time
from typing import Literal

from pydantic import Field, StrictInt, model_validator

from agent.config import ROOT
from agent.models import StrictModel
from agent.writing.checks import compute_writing_band
from agent.writing.embedder import Embedder
from agent.writing.models import (
    CRITERIA_BY_TASK,
    CRITERION,
    MAX_ORIGINAL_CHARS,
    MAX_QUOTE_CHARS,
    WritingDraft,
)
from agent.writing.quote_align import align_quote
from agent.writing.retrieval import MAX_QUERY_CHARS, retrieve_descriptors
from agent.writing.vector_store import VectorStore

SKILL_NAME = "writing-assessment"
SKILL_PATH = ROOT / "skills" / SKILL_NAME / "SKILL.md"
MAX_K_PER_CRITERION = 3
MAX_MODEL_RETRIEVES = 2  # the batch call plus one optional follow-up


def substantive(text: str) -> bool:
    """At least 3 non-space characters and at least one letter."""
    return sum(not c.isspace() for c in text) >= 3 and any(c.isalpha() for c in text)


class SkillArgs(StrictModel):
    name: Literal["writing-assessment"]


class RetrieveRequest(StrictModel):
    criterion: CRITERION
    query: str = Field(min_length=1, max_length=MAX_QUERY_CHARS)
    band: StrictInt | None = Field(default=None, ge=1, le=9)


class RetrieveArgs(StrictModel):
    """One call covers up to four criteria; each is filtered by test_part + criterion first."""

    test_part: Literal["writing_task1", "writing_task2"]
    requests: list[RetrieveRequest] = Field(min_length=1, max_length=4)
    k: StrictInt = Field(default=3, ge=1, le=MAX_K_PER_CRITERION)  # chunks per criterion

    @model_validator(mode="after")
    def distinct_criteria(self):
        names = [r.criterion for r in self.requests]
        if len(set(names)) != len(names):
            raise ValueError("requests must name each criterion at most once.")
        return self


class BandArgs(StrictModel):
    bands: list[float] = Field(min_length=4, max_length=4)


class WritingToolset:
    schemas = {"load_skill": SkillArgs, "retrieve_descriptors": RetrieveArgs,
               "compute_band": BandArgs}

    def __init__(self, task_type: str, store: VectorStore, embedder: Embedder):
        self.task_type = task_type
        self.test_part = f"writing_{task_type}"
        self.store = store
        self.embedder = embedder
        self.skill_loaded = False
        self.retrieved: dict[str, dict] = {}  # chunk_id -> {test_part, criterion}
        self.computed_bands: list[list[float]] = []
        self.model_retrieves = 0  # successful model-initiated retrieve_descriptors calls

    def definitions(self):
        return [{"name": name, "parameters": schema.model_json_schema()}
                for name, schema in self.schemas.items()]

    def execute(self, name: str, arguments: dict, trace) -> dict:
        if name not in self.schemas:
            raise ValueError("Tool not allowed in this task.")
        args = self.schemas[name].model_validate(arguments)
        started = time.perf_counter()
        if name == "load_skill":
            trace.emit("tool_started", tool=name, arguments={"name": args.name})
            content = SKILL_PATH.read_text(encoding="utf-8")
            result = {"name": args.name, "content": content}
            log_result = {"name": args.name, "sha256": hashlib.sha256(content.encode()).hexdigest()}
            self.skill_loaded = True
            trace.emit("skill_loaded", skill=args.name, version=1)
            log_args = {"name": args.name}
        elif name == "retrieve_descriptors":
            # Queries are model-written free text that may echo the essay: log lengths only.
            log_args = {"test_part": args.test_part, "k": args.k, "requests": [
                {"criterion": r.criterion, "band": r.band, "query_chars": len(r.query)}
                for r in args.requests]}
            trace.emit("tool_started", tool=name, arguments=log_args)
            result, log_result = self._retrieve(args)
        else:
            overall = compute_writing_band(args.bands)
            log_args = {"bands": args.bands}
            trace.emit("tool_started", tool=name, arguments=log_args)
            self.computed_bands.append(list(args.bands))
            result = log_result = {"overall_band": overall, "criteria_count": 4}
        trace.emit("tool_completed", tool=name, arguments=log_args, result=log_result,
                   duration_ms=round((time.perf_counter() - started) * 1000))
        return result

    def _retrieve(self, args: RetrieveArgs):
        if args.test_part != self.test_part:
            raise ValueError(f"test_part phải là {self.test_part} (đúng loại bài đang chấm).")
        if self.model_retrieves >= MAX_MODEL_RETRIEVES:
            raise ValueError("retrieve_descriptors: at most one follow-up retrieve after the "
                             "first call; use the chunks already returned and continue.")
        valid = CRITERIA_BY_TASK[self.task_type]
        bad = [r.criterion for r in args.requests if r.criterion not in valid]
        if bad:
            raise ValueError(f"Tiêu chí {bad} không hợp lệ cho {self.test_part}; "
                             f"dùng: {', '.join(valid)}.")
        found = []
        for request in args.requests:
            hits = retrieve_descriptors(
                self.store, self.embedder, test_part=args.test_part, criterion=request.criterion,
                query=request.query, band=request.band, k=args.k)
            if not hits:
                raise ValueError(f"Không có descriptor cho {request.criterion}; "
                                 "thử bỏ band hoặc đổi truy vấn.")
            found.append((request.criterion, hits))
        results = []
        for criterion, hits in found:  # remember chunks only when every request succeeded
            for hit in hits:
                self.retrieved[hit["chunk_id"]] = {"test_part": hit["test_part"],
                                                   "criterion": hit["criterion"]}
            results.append({"criterion": criterion, "chunks": [
                {"chunk_id": h["chunk_id"], "band": h["band"], "page": h["page"],
                 "text": h["text"]} for h in hits]})
        self.model_retrieves += 1
        chunk_ids = {r["criterion"]: [c["chunk_id"] for c in r["chunks"]] for r in results}
        return {"results": results}, {"chunk_ids": chunk_ids}

    def validate_draft(self, draft: WritingDraft, essay: str):
        if not self.skill_loaded:
            raise ValueError("Call load_skill before final.")
        expected = CRITERIA_BY_TASK[self.task_type]
        if sorted(c.criterion for c in draft.criteria) != sorted(expected):
            raise ValueError("Use exactly these four criteria once each: " + ", ".join(expected))
        for criterion in draft.criteria:
            for item in criterion.evidence:
                actual = align_quote(item.quote, essay)
                if actual is None or not substantive(actual):
                    # Naming the failing quote lets the repair turn fix it instead of resending it.
                    raise ValueError(
                        f"Evidence for {criterion.criterion} must be an exact substring of the "
                        "essay (copy characters verbatim; at least 3 non-space characters "
                        f"including a letter). Not found in the essay: {item.quote[:120]!r}. "
                        "Copy that span character by character from the essay, or replace it.")
                if len(actual) > MAX_QUOTE_CHARS:  # the aligned span can be longer than the quote
                    raise ValueError(f"Evidence for {criterion.criterion} is too long; quote at "
                                     f"most {MAX_QUOTE_CHARS} characters of the essay.")
                item.quote = actual
            if len({i.quote for i in criterion.evidence}) != len(criterion.evidence):
                raise ValueError(f"Evidence quotes for {criterion.criterion} must be distinct.")
            if len(set(criterion.descriptor_refs)) != len(criterion.descriptor_refs):
                raise ValueError(f"descriptor_refs for {criterion.criterion} must be distinct.")
            for ref in criterion.descriptor_refs:
                chunk = self.retrieved.get(ref)
                if (not chunk or chunk["test_part"] != self.test_part
                        or chunk["criterion"] != criterion.criterion):
                    raise ValueError(
                        f"descriptor_refs for {criterion.criterion} must be chunk_ids returned by "
                        f"retrieve_descriptors in this run for {self.test_part} and that criterion.")
        bands = sorted(c.band for c in draft.criteria)
        if not any(bands == sorted(previous) for previous in self.computed_bands):
            raise ValueError("Call compute_band with exactly the four final criterion bands.")
        for correction in draft.corrections:
            actual = align_quote(correction.original, essay)
            if actual is None or not substantive(actual):
                raise ValueError("Each correction.original must be an exact substring of the "
                                 "essay (at least 3 non-space characters including a letter). "
                                 f"Not found in the essay: {correction.original[:120]!r}.")
            if len(actual) > MAX_ORIGINAL_CHARS:
                raise ValueError(f"correction.original is too long; use at most "
                                 f"{MAX_ORIGINAL_CHARS} characters of the essay.")
            correction.original = actual
        pairs = {(c.original, c.suggestion) for c in draft.corrections}
        if len(pairs) != len(draft.corrections):
            raise ValueError("Corrections must be distinct (original, suggestion) pairs.")
