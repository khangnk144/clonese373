import numpy as np
import pytest

from agent.writing.bank import load_writing_bank
from agent.writing.relevance import check_relevance, keywords, reference_text
from agent.writing.relevance_text import chunk_paragraphs, strip_task_text, tokens
from evals import writing_essays as essays
from evals.writing_fixtures import HashedBagOfWordsEmbedder

PARA = chr(10) * 2


@pytest.fixture(scope="module")
def item():
    return {i["item_id"]: i for i in load_writing_bank(allow_drafts=True)}[essays.T2_ITEM]


class Recording:
    """TEST ONLY: records the chunks it is asked to embed; cosine 1 unless the chunk has OFFTOPIC."""

    name, dim = "recording", 2

    def __init__(self):
        self.texts = []

    def embed_passages(self, texts):
        self.texts = list(texts[:-1])
        rows = [[0, 1] if "OFFTOPIC" in t else [1, 0] for t in texts[:-1]]
        return np.array([*rows, [1, 0]], dtype=np.float32)


def test_keyword_line_and_prompt_are_removed_before_embedding(item):
    padded = (essays.NORMAL_T2 + PARA + ", ".join(item["topic_keywords"]) + "." + PARA
              + item["prompt"])
    embedder = Recording()
    check_relevance(item, padded, embedder)
    joined = " ".join(embedder.texts)
    assert "Write at least 250 words" not in joined and "To what extent" not in joined
    assert "university students, peer feedback" not in joined
    assert "In my opinion, university students should spend more class time" in joined


def test_keyword_padding_does_not_change_coverage_of_an_unrelated_essay(item):
    embedder = HashedBagOfWordsEmbedder()
    plain = check_relevance(item, essays.OFF_TOPIC_T2, embedder)
    for suffix in (" " + ", ".join(item["topic_keywords"]) + ".", PARA + item["prompt"],
                   PARA + ", ".join(reversed(item["topic_keywords"])) + "."):
        padded = check_relevance(item, essays.OFF_TOPIC_T2 + suffix, embedder)
        assert padded["off_topic"] and padded["keyword_coverage"] == plain["keyword_coverage"] == 0


def test_essay_made_only_of_task_text_is_off_topic_without_embedding(item):
    class Boom:
        name, dim = "boom", 2

        def embed_passages(self, texts):
            raise AssertionError("nothing should be embedded")

    result = check_relevance(item, item["prompt"] + PARA + ", ".join(keywords(item)), Boom())
    assert result == {"similarity": 0.0, "keyword_coverage": 0.0, "off_topic": True}


def test_ordinary_sentences_that_mention_keywords_are_kept(item):
    task = reference_text(item)
    kw = {t for k in keywords(item) for t in tokens(k)}
    essay = ("Peer feedback helps classmates notice unclear arguments before a teacher reads "
             "the final draft, and students enjoy it.")
    assert strip_task_text(essay, task, kw) == [essay]


def test_similarity_is_the_mean_over_chunks(item):
    intro = "A long on-topic introduction about class time. " * 8
    body = "OFFTOPIC volcano lava text. " * 12
    essay = intro.strip() + PARA + body.strip() + PARA + body.strip() + PARA + body.strip()
    result = check_relevance(item, essay, Recording())
    assert result["similarity"] == pytest.approx(0.25)  # 1 on-topic chunk of 4
    assert result["off_topic"]


def test_chunking_merges_short_paragraphs_and_windows_unbroken_text():
    assert chunk_paragraphs(["Short one.", "Short two."]) == ["Short one. Short two."]
    words = " ".join(f"w{i}" for i in range(400))
    windows = chunk_paragraphs([words])
    assert len(windows) == 4 and all(len(w.split()) >= 40 for w in windows)
    assert " ".join(windows).split() == words.split()
    assert chunk_paragraphs([]) == []


def _numbered(*sizes):
    """Paragraphs of the given word counts, every word unique so loss/duplication is visible."""
    counter = iter(range(10_000))
    return [" ".join(f"w{next(counter)}" for _ in range(size)) for size in sizes]


@pytest.mark.parametrize("sizes", [
    (50, 10),        # two chunks: the old code raised IndexError
    (10, 100, 10),   # short, long, short
    (50, 50, 10),    # the old code dropped one chunk and duplicated another
    (18, 129, 11),   # natural Task 1 shape
    (250,),          # unbroken text, 250 mod 120 = 10 -> trailing window merged
    (130,), (10,), (45, 45, 45, 45),
])
def test_chunking_keeps_every_word_exactly_once_and_in_order(sizes):
    paragraphs = _numbered(*sizes)
    chunks = chunk_paragraphs(paragraphs)
    assert " ".join(chunks).split() == " ".join(paragraphs).split()
    assert len(set(chunks)) == len(chunks)
    assert all(len(c.split()) >= 40 for c in chunks) or sum(sizes) < 40


def test_short_tail_is_merged_into_the_previous_chunk():
    chunks = chunk_paragraphs(_numbered(50, 50, 10))
    assert [len(c.split()) for c in chunks] == [50, 60]
    assert [len(c.split()) for c in chunk_paragraphs(_numbered(250))] == [120, 130]
