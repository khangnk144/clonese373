"""JSON views of stored sessions. Pure functions: no exam decisions are made here."""

import math

from agent.bank import session_item

PREP_SECONDS = 60
PLANNED_BY_MODE = {  # part -> planned answers; Part 1 depends on the bank item
    "full": (None, 1, 4), "part1": (None, 0, 0), "part2": (0, 1, 0), "part3": (0, 0, 4),
}


def session_code(session_id):
    return "SP-" + session_id[:4].upper()


def verification_status(item):
    return (item.get("verification") or {}).get("status")


def planned_counts(session):
    part1, part2, part3 = PLANNED_BY_MODE[session.mode]
    if part1 is None:
        part1 = len(session_item(session)["part1"])
    return {"1": part1, "2": part2, "3": part3}


def answered_counts(session):
    return {str(part): sum(a.part == part for a in session.answers) for part in (1, 2, 3)}


def session_view(session, updated_at, now):
    item = session_item(session)
    planned = planned_counts(session)
    seconds_left = None
    if session.part == "part2_prepare" and session.preparation_started_at is not None:
        seconds_left = max(0, math.ceil(PREP_SECONDS - (now - session.preparation_started_at)))
    finished = session.part in {"assessment", "completed"}
    return {
        "session_id": session.session_id, "code": session_code(session.session_id),
        "mode": session.mode, "item_id": session.item_id, "topic": item["topic"],
        "cue_card": {"prompt": item["cue_card"]["prompt"], "bullets": item["cue_card"]["bullets"]},
        "bank_verification": verification_status(item), "part": session.part,
        "current_question": None if finished else session.current_question,
        "pending_action": session.pending_action,
        "answers": [{"turn_id": a.turn_id, "part": a.part, "question": a.question, "text": a.text}
                    for a in session.answers],
        "progress": {"answered": len(session.answers), "total": sum(planned.values()),
                     "by_part": answered_counts(session), "planned": planned},
        "preparation_started_at": session.preparation_started_at,
        "preparation_seconds_left": seconds_left,
        "created_at": session.created_at, "updated_at": updated_at,
        "elapsed_seconds": session.elapsed_seconds, "flags": list(session.flags),
        "assessment": session.assessment,
    }


def session_summary(session, updated_at):
    return {
        "session_id": session.session_id, "code": session_code(session.session_id),
        "mode": session.mode, "topic": session_item(session)["topic"], "part": session.part,
        "answered": len(session.answers), "total": sum(planned_counts(session).values()),
        "updated_at": updated_at, "completed": session.part == "completed",
    }


def bank_view(item):
    cue = item["cue_card"]
    return {
        "item_id": item["item_id"], "topic": item["topic"], "part1_count": len(item["part1"]),
        "cue_card": {"prompt": cue["prompt"], "bullets": cue["bullets"]},
        "verification": verification_status(item),
    }
