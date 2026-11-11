"""TEST ONLY doubles for the Writing pipeline. Never used by the application."""

import json
import re
import zlib
from pathlib import Path

import numpy as np

from agent.writing.embedder import normalise
from agent.writing.graph import ESSAY_END, ESSAY_START
from agent.writing.retrieval import CRITERIA
from agent.writing.service import WritingService
from agent.writing.storage import WritingStore
from agent.writing.vector_store import VectorStore
from evals.writing_essays import SAMPLE_CORPUS


class HashedBagOfWordsEmbedder:
    """TEST ONLY: deterministic hashed bag-of-words vectors, not a real language model."""

    name = "TEST_ONLY_hashed_bow"
    dim = 64

    def _vector(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        for word in text.lower().split():
            word = "".join(ch for ch in word if ch.isalnum())
            if word:
                vec[zlib.crc32(word.encode()) % self.dim] += 1
        return vec

    def embed_passages(self, texts):
        return normalise([self._vector(t) for t in texts])

    def embed_query(self, text):
        return normalise(self._vector(text))


def synthetic_chunks() -> list[dict]:
    """TEST_ONLY descriptor-shaped chunks: every (test_part, criterion, band 1-9)."""
    chunks = []
    for test_part, criteria in CRITERIA.items():
        for criterion in criteria:
            for band in range(1, 10):
                chunks.append({
                    "chunk_id": f"writing:{test_part[-5:]}:{criterion}:{band}:testonly",
                    "test_part": test_part, "criterion": criterion, "band": band,
                    "version": "testonly", "source_url": "TEST_ONLY", "page": 1,
                    "text": f"TEST_ONLY {test_part} {criterion} band{band} descriptor sample",
                })
    return chunks


# ---- scripted model and service builder (TEST ONLY) ----

OTHER_TASK = {"task1": "task2", "task2": "task1"}


def action(tool_name, **arguments):
    return json.dumps({"type": "tool_call", "name": tool_name, "arguments": arguments})


class ScriptedWritingModel:
    """TEST ONLY: replays a prearranged action sequence, it is not an LLM and grades nothing.

    corrupt: None | "evidence" | "descriptor" | "arithmetic" | "bad_json" | "unknown_tool"
    | "wrong_test_part" -- each breaks exactly one invariant the validators must reject.
    """

    def __init__(self, corrupt=None, bands=(6, 6, 6, 6), task_relevance="on_topic"):
        self.corrupt, self.bands, self.task_relevance = corrupt, list(bands), task_relevance
        self.calls = 0

    def complete(self, messages, trace):
        self.calls += 1
        trace.emit("model_completed", model="SCRIPTED_OFFLINE_ONLY", duration_ms=0,
                   prompt_tokens=None, completion_tokens=None, cost_usd=None)
        if self.corrupt == "bad_json":
            return "this is not json"
        if self.corrupt == "unknown_tool":
            return action("shell", cmd="rm -rf /")
        data = json.loads(messages[1]["content"].split("\n", 1)[1])
        essay = data["essay"].split(ESSAY_START + "\n", 1)[1].rsplit("\n" + ESSAY_END, 1)[0]
        task = data["task_type"]
        part = f"writing_{task}"
        names = CRITERIA[part]
        seen = [json.loads(m["content"]) for m in messages[2:]
                if m["role"] == "user" and m["content"].startswith('{"tool_observation"')]
        used = [o["tool_observation"] for o in seen]
        retrieved = [o for o in seen if o["tool_observation"] == "retrieve_descriptors"]
        if "load_skill" not in used:
            return action("load_skill", name="writing-assessment")
        if not retrieved:  # one batch call covers all four criteria
            wrong = self.corrupt == "wrong_test_part"
            return action("retrieve_descriptors", test_part=f"writing_{OTHER_TASK[task]}" if wrong
                          else part, requests=[{"criterion": name, "query": "scripted query",
                                                "band": 6} for name in names])
        if "compute_band" not in used:
            bands = [9, 9, 9, 9] if self.corrupt == "arithmetic" else self.bands
            return action("compute_band", bands=bands)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", essay) if len(s.strip()) >= 10]
        criteria = []
        by_criterion = {r["criterion"]: r["chunks"] for r in retrieved[0]["result"]["results"]}
        for i, name in enumerate(names):
            ref = by_criterion[name][0]["chunk_id"]
            criteria.append({
                "criterion": name, "band": self.bands[i],
                "evidence": [{"quote": sentences[i % len(sentences)][:120]}],
                "descriptor_refs": [ref], "comment": "Nhận xét mẫu của bộ kiểm thử, không phải AI chấm.",
            })
        if self.corrupt == "evidence":
            criteria[0]["evidence"][0]["quote"] = "THIS QUOTE DOES NOT EXIST IN THE ESSAY"
        if self.corrupt == "descriptor":  # a Task 2 chunk cited for a Task 1 essay, never retrieved
            criteria[1]["descriptor_refs"] = [f"writing:{OTHER_TASK[task]}:{names[1]}:5:testonly"]
        result = {
            "criteria": criteria, "task_relevance": self.task_relevance,
            "corrections": [{"original": sentences[0][:40], "suggestion": "Scripted suggestion.",
                             "reason": "Gợi ý mẫu của bộ kiểm thử.", "category": "grammar"}],
        }
        return json.dumps({"type": "final", "result": result})


def make_writing_service(directory: Path, model=None, *, corpus=True):
    """Service wired to TEST_ONLY index chunks, the hashed embedder and the sample corpus."""
    directory.mkdir(parents=True, exist_ok=True)
    embedder = HashedBagOfWordsEmbedder()
    chunks = synthetic_chunks()
    index = directory / "index.sqlite3"
    VectorStore(index).replace_all(
        chunks, embedder.embed_passages([c["text"] for c in chunks]),
        embedder.name, embedder.dim, version="testonly")
    corpus_path = directory / "corpus.json"
    if corpus:
        corpus_path.write_text(json.dumps(SAMPLE_CORPUS), encoding="utf-8")
    now = [1000.0]
    service = WritingService(
        model or ScriptedWritingModel(), WritingStore(directory / "writing.sqlite3"), index,
        corpus_path, embedder, clock=lambda: now[0], trace_dir=directory / "traces")
    return service, now


def trace_text(directory: Path) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in (directory / "traces").glob("*.jsonl"))


def sample_draft() -> dict:
    """A schema-valid Task 2 draft (refs/quotes are placeholders, not tied to an essay)."""
    criteria = [{"criterion": c, "band": 6, "evidence": [{"quote": "abc"}],
                 "descriptor_refs": [f"writing:task2:{c}:6:x"], "comment": "Nhận xét đủ dài."}
                for c in CRITERIA["writing_task2"]]
    return {"criteria": criteria, "task_relevance": "on_topic", "corrections": [
        {"original": "a", "suggestion": "b", "reason": "Lý do sửa.", "category": "grammar"}]}
