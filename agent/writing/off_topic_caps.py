"""Off-topic tiers and the band caps they impose. Code decides; the descriptors justify.

suspected: exactly one signal (code relevance check OR the model's task_relevance) says
           off-topic. Precaution: TA/TR <= 5. This is not a descriptor statement, so no
           descriptor is attached.
confirmed: both signals agree. Caps mirror the official descriptors: TA/TR band 1-2
           ("wholly unrelated" / "barely related"), CC band 2 ("the entire response may be
           off-topic"), LR band 4 ("unrelated to the task"). GRA is untouched.
"""

from typing import Literal

OffTopicLevel = Literal["none", "suspected", "confirmed"]
TA_TR = ("task_achievement", "task_response")
SUSPECTED_CAPS = {name: 5 for name in TA_TR}
CONFIRMED_CAPS = {**{name: 2 for name in TA_TR}, "coherence_cohesion": 2, "lexical_resource": 4}
NOTE_ROOM = 220  # characters reserved after a comment for the cap note


def off_topic_level(code_off_topic: bool, model_relevance: str) -> OffTopicLevel:
    model_off_topic = model_relevance == "off_topic"
    if code_off_topic and model_off_topic:
        return "confirmed"
    return "suspected" if code_off_topic or model_off_topic else "none"


def caps_for(level: str) -> dict[str, int]:
    return {"confirmed": CONFIRMED_CAPS, "suspected": SUSPECTED_CAPS}.get(level, {})


def cap_note(level: str, cap: int) -> str:
    if level == "confirmed":
        return (f" [Điểm tiêu chí này bị giới hạn tối đa {cap} theo mô tả band {cap} của IELTS, "
                "vì cả kiểm tra của hệ thống và đánh giá của model đều cho là bài lạc đề.]")
    return f" [Điểm tiêu chí này bị giới hạn tối đa {cap} vì bài có dấu hiệu lạc đề.]"
