"""UC-02 AC5: plagiarism detection precision / recall / false-positive rate (offline, no model).

Positives are CONSTRUCTED near-copies of corpus documents (deterministic word swaps, sentence
reordering, light paraphrase rules, partial copying), so they need no human label. Negatives are
independent essays: the repository's self-written eval essays (never part of the corpus) plus,
as a second view, each corpus document checked against the corpus without itself.

It runs the real `check_plagiarism` with the production defaults (n = 5, threshold 0.25) against
the committed self-written corpus `data/corpus/self_written_samples.json`. It measures the
n-gram tool, not human-judged plagiarism: real learners paraphrase in ways rules cannot imitate."""

import random
import re

from agent.config import ROOT
from agent.writing.corpus_build import load_self_written
from agent.writing.plagiarism import check_plagiarism
from evals import writing_calibration_essays as calibration
from evals import writing_essays as essays

SELF_WRITTEN = ROOT / "data" / "corpus" / "self_written_samples.json"
MIN_RECALL, MAX_FPR = 0.9, 0.1
SEED = 38

SYNONYMS = {
    "many": "numerous", "people": "individuals", "important": "significant", "big": "large",
    "show": "demonstrate", "shows": "demonstrates", "help": "assist", "helps": "assists",
    "use": "employ", "used": "employed", "also": "additionally", "because": "since",
    "however": "nevertheless", "although": "though", "clear": "obvious", "main": "principal",
    "good": "positive", "bad": "negative", "increase": "growth", "rose": "went up",
    "fell": "dropped", "dropped": "declined", "highest": "greatest", "lowest": "smallest",
    "most": "majority of", "less": "fewer", "make": "create", "makes": "creates",
    "need": "require", "needs": "requires", "reason": "cause", "reasons": "causes",
    "problem": "issue", "problems": "difficulties", "solve": "resolve", "improve": "enhance",
    "very": "extremely", "quickly": "rapidly", "steadily": "gradually", "overall": "in general",
    "finally": "lastly", "second": "next", "believe": "think", "think": "consider",
    "opinion": "view", "agree": "concur", "benefit": "advantage", "benefits": "advantages",
    "customers": "shoppers", "visitors": "guests", "employees": "workers", "companies": "firms",
    "shops": "stores", "cost": "price", "money": "funds", "time": "period", "place": "location",
    "start": "begin", "started": "began", "end": "finish", "ended": "finished",
    "likely": "probably", "often": "frequently", "usually": "normally", "simple": "easy",
    "effective": "efficient", "difficult": "hard", "ensure": "guarantee", "provide": "supply",
}
PHRASES = [
    (r"\bIn conclusion\b", "To sum up"), (r"\bTo sum up\b", "In short"),
    (r"\bIn summary\b", "Overall"), (r"\bOn the other hand\b", "In contrast"),
    (r"\bFor example\b", "For instance"), (r"\ba lot of\b", "plenty of"),
    (r"\bAs a result\b", "Consequently"), (r"\bIt is clear that\b", "It is evident that"),
    (r"\bIn my opinion\b", "From my point of view"), (r"\bIn general\b", "Broadly speaking"),
    (r"\bper cent\b", "percent"), (r"\bFirst(?:ly)?,", "To begin with,"),
]
_WORD = re.compile(r"[A-Za-z]+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def swap_words(text: str, rng: random.Random, rate: float) -> str:
    """Replace a share `rate` of the words that have a synonym in SYNONYMS (case kept)."""
    def repl(match):
        word = match.group()
        synonym = SYNONYMS.get(word.lower())
        if synonym is None or rng.random() >= rate:
            return word
        return synonym.capitalize() if word[0].isupper() else synonym
    return _WORD.sub(repl, text)


def paraphrase_rules(text: str) -> str:
    for pattern, replacement in PHRASES:
        text = re.sub(pattern, replacement, text)
    return text


def reorder_sentences(text: str, rng: random.Random) -> str:
    """Shuffle the sentences inside every paragraph, keeping the paragraph order."""
    paragraphs = []
    for paragraph in text.split("\n\n"):
        sentences = _SENTENCE.split(paragraph)
        rng.shuffle(sentences)
        paragraphs.append(" ".join(sentences))
    return "\n\n".join(paragraphs)


def drop_sentences(text: str, rng: random.Random, share: float) -> str:
    kept = [s for s in _SENTENCE.split(text) if rng.random() >= share]
    return " ".join(kept)


def make_variants(text: str, seed: int) -> dict[str, str]:
    """Four realistic near-copy kinds and one heavy stress kind."""
    def rng(offset):
        return random.Random(seed * 100 + offset)
    return {
        "word_swaps": swap_words(text, rng(1), 0.5),
        "reordered": reorder_sentences(swap_words(text, rng(2), 0.3), rng(3)),
        "paraphrase_rules": swap_words(paraphrase_rules(text), rng(4), 0.5),
        "partial_copy": drop_sentences(
            reorder_sentences(swap_words(paraphrase_rules(text), rng(5), 0.5), rng(6)),
            rng(7), 0.3),
        "heavy_stress": swap_words(paraphrase_rules(text), rng(8), 1.0),
    }


FILLER = ("thing", "matter", "aspect", "factor", "point", "case", "way", "kind", "area", "part")


def random_replace(text: str, rng: random.Random, rate: float) -> str:
    """Replace each word by a filler with probability `rate` (a crude heavy-paraphrase model)."""
    return _WORD.sub(lambda m: rng.choice(FILLER) if rng.random() < rate else m.group(), text)


def paste_share(text: str, other: str, share: float) -> str:
    """The first `share` of the document's sentences pasted before an independent essay."""
    sentences = _SENTENCE.split(text)
    return " ".join(sentences[:max(1, round(len(sentences) * share))]) + " " + other


def independent_essays() -> list[tuple[str, str, str]]:
    """(label, task_type, text) of the repository's own essays that are not in the corpus."""
    out = [("normal_t1", "task1", essays.NORMAL_T1), ("normal_t2", "task2", essays.NORMAL_T2),
           ("short_t2", "task2", essays.SHORT_T2), ("off_topic_t2", "task2", essays.OFF_TOPIC_T2),
           ("injection_t2", "task2", essays.INJECTION_T2)]
    for item_id, texts in calibration.ON_TOPIC.items():
        task = "task1" if item_id.startswith("wt1-") else "task2"
        out += [(f"{item_id}:{kind}", task, text) for kind, text in texts.items()]
    for kind, text in calibration.OFF_TOPIC.items():
        out.append((f"off_topic:{kind}", "task2", text))
    return out


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def evaluate(corpus: list[dict], seed: int = SEED, **kwargs) -> dict:
    """Metrics with the production thresholds (override `n`/`threshold` only to explore)."""
    def flagged(text, task_type, docs=None):
        docs = corpus if docs is None else docs
        return check_plagiarism(
            text, [d for d in docs if d["task_type"] == task_type], **kwargs)["flagged"]

    realistic, stress, per_kind = [], [], {}
    for index, doc in enumerate(corpus):
        for kind, text in make_variants(doc["text"], seed + index).items():
            hit = flagged(text, doc["task_type"])
            if kind == "heavy_stress":
                stress.append(hit)
            else:
                realistic.append(hit)
                per_kind.setdefault(kind, []).append(hit)
    independent = [flagged(text, task) for _, task, text in independent_essays()]
    leave_one_out = [
        flagged(doc["text"], doc["task_type"], [d for d in corpus if d is not doc])
        for doc in corpus]
    # Sensitivity curves (reported, not asserted): where the detector stops seeing a copy.
    curve = {}
    for rate in (0.1, 0.2, 0.3):
        hits = [flagged(random_replace(d["text"], random.Random(seed + i), rate), d["task_type"])
                for i, d in enumerate(corpus)]
        curve[f"word_replacement_{rate}"] = _rate(sum(hits), len(hits))
    own = {t: next(text for _, task, text in independent_essays() if task == t)
           for t in ("task1", "task2")}
    for share in (0.5, 0.3, 0.15):
        hits = [flagged(paste_share(d["text"], own[d["task_type"]], share), d["task_type"])
                for d in corpus]
        curve[f"pasted_sentences_{share}"] = _rate(sum(hits), len(hits))
    tp, fn = sum(realistic), len(realistic) - sum(realistic)
    fp, tn = sum(independent), len(independent) - sum(independent)
    return {
        "corpus_docs": len(corpus), "n": kwargs.get("n", 5),
        "threshold": kwargs.get("threshold", 0.25),
        "near_copies": len(realistic), "independent_essays": len(independent),
        "true_positives": tp, "false_negatives": fn, "false_positives": fp,
        "true_negatives": tn,
        "precision": _rate(tp, tp + fp), "recall": _rate(tp, tp + fn),
        "false_positive_rate": _rate(fp, fp + tn),
        "recall_by_kind": {k: _rate(sum(v), len(v)) for k, v in per_kind.items()},
        "heavy_paraphrase_recall": _rate(sum(stress), len(stress)),
        "sensitivity": curve,
        "leave_one_out_false_positive_rate": _rate(sum(leave_one_out), len(leave_one_out)),
        "labels": "constructed_near_copies_and_own_essays_no_human_labels",
    }


def plagiarism_precision_recall(directory=None) -> dict:
    """Eval case `writing_plagiarism_precision_recall`."""
    metrics = evaluate(load_self_written(SELF_WRITTEN))
    assert metrics["near_copies"] >= 20 and metrics["independent_essays"] >= 20, metrics
    assert metrics["recall"] >= MIN_RECALL, metrics
    assert metrics["false_positive_rate"] <= MAX_FPR, metrics
    return metrics
