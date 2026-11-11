import importlib.util
import json
from pathlib import Path

import pytest

from agent.writing.vector_store import VectorStore
from evals.writing_fixtures import HashedBagOfWordsEmbedder, synthetic_chunks

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "bootstrap_writing_descriptors.py"


@pytest.fixture
def bootstrap(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("bootstrap_writing_descriptors", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "LocalEmbedder", HashedBagOfWordsEmbedder)
    return module


def stub_download(module, monkeypatch, parsed):
    monkeypatch.setattr(module, "download", lambda url: b"%PDF-1.7 test-only bytes")
    monkeypatch.setattr(module, "parse_pdf", lambda data, digest: parsed)


def test_bootstrap_replaces_junk_index_and_leaves_no_tmp(bootstrap, tmp_path, monkeypatch):
    directory = tmp_path / "runtime" / "knowledge"
    directory.mkdir(parents=True)
    (directory / "writing_index.sqlite3").write_bytes(b"junk, not sqlite " * 50)
    stub_download(bootstrap, monkeypatch, synthetic_chunks())
    bootstrap.main()
    store = VectorStore(directory / "writing_index.sqlite3")
    embedder = HashedBagOfWordsEmbedder()
    assert store.ensure_compatible(embedder.name, embedder.dim)["count"] == 72
    assert json.loads((directory / "writing_descriptors.json").read_text("utf-8"))["chunks"]
    assert (directory / "writing-descriptors.pdf").read_bytes().startswith(b"%PDF")
    assert list(directory.glob("*.tmp")) == []


def test_incomplete_parse_leaves_existing_files_untouched(bootstrap, tmp_path, monkeypatch):
    directory = tmp_path / "runtime" / "knowledge"
    stub_download(bootstrap, monkeypatch, synthetic_chunks())
    bootstrap.main()
    before = (directory / "writing_index.sqlite3").read_bytes()
    stub_download(bootstrap, monkeypatch, synthetic_chunks()[1:])
    with pytest.raises(RuntimeError, match="layout changed"):
        bootstrap.main()
    assert (directory / "writing_index.sqlite3").read_bytes() == before
    assert list(directory.glob("*.tmp")) == []


def test_non_pdf_response_stops_ingestion(bootstrap, tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, "download", lambda url: b"<html>not a pdf</html>")
    with pytest.raises(RuntimeError, match="not return a PDF"):
        bootstrap.main()
    assert not (tmp_path / "runtime" / "knowledge" / "writing_index.sqlite3").exists()


def test_failed_final_swap_restores_previous_working_state(bootstrap, tmp_path, monkeypatch):
    directory = tmp_path / "runtime" / "knowledge"
    stub_download(bootstrap, monkeypatch, synthetic_chunks())
    bootstrap.main()
    names = ["writing_index.sqlite3", "writing_descriptors.json", "writing-descriptors.pdf"]
    before = {name: (directory / name).read_bytes() for name in names}

    changed = [{**c, "text": c["text"] + " changed"} for c in synthetic_chunks()]
    stub_download(bootstrap, monkeypatch, changed)
    real_replace = bootstrap.os.replace

    def failing_replace(source, destination):
        if Path(destination).name == "writing-descriptors.pdf":
            raise PermissionError("locked")
        return real_replace(source, destination)

    monkeypatch.setattr(bootstrap.os, "replace", failing_replace)
    with pytest.raises(PermissionError):
        bootstrap.main()
    monkeypatch.undo()

    assert {name: (directory / name).read_bytes() for name in names} == before
    assert sorted(p.name for p in directory.iterdir()) == sorted(names)  # no .tmp / .bak
    embedder = HashedBagOfWordsEmbedder()
    assert VectorStore(directory / names[0]).ensure_compatible(embedder.name, embedder.dim)
