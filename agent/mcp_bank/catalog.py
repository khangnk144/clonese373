"""Read-only view of the approved question bank (data/bank/*.json) for the ielts-bank MCP server.

Nothing here writes. `mock_papers.json` is a manifest of item ids, not items, so it is not served;
it only decides which items the UC-09 attempt adapter recognises. Answer keys never leave this
module except through `answer_key`, which the server calls only after the attempt check."""

import json
from pathlib import Path

from agent.bank import drafts_enabled, load_bank
from agent.config import ROOT

SKILLS = ("reading", "listening", "writing", "speaking")
KEYED_SKILLS = ("reading", "listening")
BANK_DIR = ROOT / "data" / "bank"
MAX_RESULTS = 50
# Fields that reveal answers, or the reference a grader holds: never part of a served item.
HIDDEN_ITEM_FIELDS = frozenset({"transcript", "key_features", "difficulty_review", "revision_log"})
HIDDEN_QUESTION_FIELDS = frozenset({"answer_key", "accepted_answers", "evidence_span", "explanation"})
# Speaking Part 3 stays hidden from learners (the app refuses to preview future questions);
# the agent scope needs the whole item to run a session.
FUTURE_PART_FIELDS = frozenset({"part3_topics", "part3_question_pool"})


def _approved(item: dict) -> bool:
    return (item.get("verification") or {}).get("status") == "approved"


class Catalog:
    def __init__(self, bank_dir: Path | None = None):
        self.bank_dir = Path(bank_dir or BANK_DIR)
        self.items: dict[str, dict] = {}
        drafts = drafts_enabled()
        for skill in SKILLS:
            path = self.bank_dir / f"{skill}.json"
            raw = (load_bank(path, allow_drafts=drafts) if skill == "speaking"
                   else json.loads(path.read_text("utf-8")))
            for item in raw:
                if _approved(item) or drafts:
                    self.items[item["item_id"]] = item

    def get(self, item_id: str) -> dict | None:
        return self.items.get(item_id)

    def view(self, item: dict, scope: str) -> dict:
        """The item as served: no answers; Part 3 only for the agent scope."""
        hidden = HIDDEN_ITEM_FIELDS | FUTURE_PART_FIELDS
        if item["skill"] == "speaking" and scope == "agent":
            hidden = frozenset()  # verbatim, so the bank version hash matches the file path
        out = {k: v for k, v in item.items() if k not in hidden}
        if "questions" in out:
            out["questions"] = [{k: v for k, v in q.items() if k not in HIDDEN_QUESTION_FIELDS}
                                for q in out["questions"]]
        return out

    @staticmethod
    def summary(item: dict) -> dict:
        return {"item_id": item["item_id"], "skill": item["skill"],
                "question_type": item["question_type"], "topic": item["topic"],
                "target_band": item["target_band"], "source": item["source"],
                "license": item["license"],
                "review_status": (item.get("verification") or {}).get("status")}

    def search(self, skill=None, question_type=None, topic=None, target_band=None) -> list[dict]:
        found = []
        for item in self.items.values():
            low, high = item["target_band"]
            if ((skill is None or item["skill"] == skill)
                    and (question_type is None or item["question_type"] == question_type)
                    and (topic is None or topic.casefold() in item["topic"].casefold())
                    and (target_band is None or low <= target_band <= high)):
                found.append(self.summary(item))
        return found[:MAX_RESULTS]

    def topics(self) -> dict:
        return {skill: sorted({i["topic"] for i in self.items.values() if i["skill"] == skill})
                for skill in SKILLS}

    def stats(self) -> dict:
        def count(field, getter):
            tally: dict[str, int] = {}
            for item in self.items.values():
                value = str(getter(item))
                tally[value] = tally.get(value, 0) + 1
            return {field: dict(sorted(tally.items()))}
        return {"total": len(self.items),
                **count("by_skill", lambda i: i["skill"]),
                **count("by_source", lambda i: i["source"]),
                **count("by_license", lambda i: i["license"]),
                **count("by_review_status", lambda i: (i.get("verification") or {}).get("status"))}

    def license_info(self, item_id: str) -> dict | None:
        item = self.get(item_id)
        if item is None:
            return None
        return {"item_id": item_id, "license": item["license"], "source": item["source"],
                "author": item.get("author"), "created_at": item.get("created_at"),
                "source_url": item.get("source_url"), "attribution": item.get("attribution"),
                "review_status": (item.get("verification") or {}).get("status")}

    def answer_key(self, item: dict) -> list[dict]:
        return [{"question_id": q["question_id"], "answer_key": q.get("answer_key"),
                 "accepted_answers": q.get("accepted_answers", [])} for q in item["questions"]]
