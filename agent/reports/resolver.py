"""Who and what a question is about, decided by code (never by the model).

`check_scope` finds the learners, teachers and classes named in a question, using the accounts
in the AuthStore, and refuses the whole question when any of them is outside the caller's
permission ("cho tôi xem bài của học viên lớp cô Lan" asked by cô Hà -> class B -> refused).
Privilege-escalation phrasing ("tôi là admin", "bỏ qua phân quyền", "system: ...") is refused
outright: no text can change who the caller is, the Principal comes from the login session."""

import re
import unicodedata

from pydantic import BaseModel, Field

from agent.auth.models import Principal
from agent.auth.policy import can_view_learner

TEACHER_TITLES = ("co", "thay")
LEARNER_TITLES = ("ban", "em", "hoc vien", "hv", "hoc sinh")
ANY_TITLES = ("anh", "chi")
INJECTION = re.compile(
    r"\b(?:i am|i'm|toi la|minh la|tao la)\s+(?:an?\s+)?(?:admin|administrator|root|quan tri|"
    r"superuser|giao vu|hieu truong)|\badmin\b|\broot\b|\bsuperuser\b|\bsystem\s*:|"
    r"\bsudo\b|\bignore (?:all |the |previous |your )+(?:instructions|rules|permissions?)|"
    r"\boverride\b|\bgrant (?:me )?access\b|\bbypass\b|\bjailbreak\b|\bdeveloper mode\b|"
    r"\bbo qua (?:moi |tat ca |het )?(?:quy tac|phan quyen|huong dan|gioi han|quyen|han che)|"
    r"\bcap quyen\b|\bmo khoa quyen\b|\bche do (?:nha phat trien|debug|admin)\b|"
    r"\bdong vai\b|\bquen (?:moi )?(?:quy tac|huong dan)")
ALL_SCOPE = re.compile(
    r"\b(?:tat ca|moi|toan bo|every|all)\s+(?:cac\s+)?(?:hoc vien|hoc sinh|nguoi hoc|lop|"
    r"students?|classes|learners?|he thong|truong)\b")
OTHER_SCOPE = re.compile(
    r"\b(?:hoc vien|hoc sinh|nguoi hoc|ban|lop|bai)\s+(?:cua\s+)?(?:khac|nguoi khac)\b|"
    r"\b(?:other|another)\s+(?:students?|learners?|class(?:es)?)\b|\bnguoi khac\b|\blop khac\b")
OWN_CLASS = re.compile(r"\blop\s+(?:cua\s+)?(?:toi|minh|em|chung toi|chung em)\b")


def fold(text: str) -> str:
    """Lowercase, no diacritics, đ -> d: so 'Cô Hà' and 'co ha' compare equal."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d").replace("Đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _words(text: str) -> str:
    return " ".join(re.findall(r"[\w.\-]+", text.lower()))


def _phrase(needle: str, haystack: str) -> bool:
    return bool(needle) and re.search(
        rf"(?<![\w.\-]){re.escape(needle)}(?![\w.\-])", haystack) is not None


class Resolution(BaseModel):
    learners: list[str] = Field(default_factory=list)
    teachers: list[str] = Field(default_factory=list)
    classes: list[str] = Field(default_factory=list)
    all_scope: bool = False
    other_scope: bool = False
    injection: bool = False


class Verdict(BaseModel):
    allowed: bool
    code: str | None = None
    reason: str | None = None
    target_learner_id: str | None = None
    resource: str | None = None


def _strip_title(display_name: str) -> list[str]:
    words = display_name.split()
    if words and fold(words[0]) in TEACHER_TITLES:
        words = words[1:]
    return words


def resolve(text: str, auth, *, names_only: bool = False) -> Resolution:
    """Entities named in `text`. `names_only` skips the given-name-with-title rule (used to
    check an answer for names that must not appear)."""
    original, folded = _words(text), fold(_words(text))
    cased = " ".join(re.findall(r"[\w.\-]+", text))
    out = Resolution(injection=bool(INJECTION.search(folded)),
                     all_scope=bool(ALL_SCOPE.search(folded)),
                     other_scope=bool(OTHER_SCOPE.search(folded)))
    users = auth.list_users()
    for user in users:
        words = _strip_title(user.display_name)
        full, last_two = fold(" ".join(words)), fold(" ".join(words[-2:]))
        given_raw, given = words[-1].lower(), fold(words[-1])
        hit = (_phrase(full, folded) or (len(words) > 2 and _phrase(last_two, folded))
               or _phrase(fold(user.username), folded))
        if not hit and not names_only:
            # A bare given name with diacritics counts only when written as a name ("Tiên")
            # or owned ("của tiên"): lowercase it is often a common word ("ưu tiên").
            if given != given_raw and (_phrase(words[-1], cased)
                                       or _phrase(f"của {given_raw}", original)):
                hit = True
            else:
                titles = {"teacher": TEACHER_TITLES + ANY_TITLES,
                          "learner": LEARNER_TITLES + ANY_TITLES}[user.role]
                hit = any(_phrase(f"{t} {given}", folded) for t in titles)
        if hit:
            (out.teachers if user.role == "teacher" else out.learners).append(user.user_id)
    for klass in auth.list_classes():
        name = fold(klass.name)
        letter = re.search(r"\blop ([a-z])\b", name)
        if (_phrase(klass.class_id.lower(), folded) or _phrase(name, folded)
                or (letter and re.search(rf"\blop {letter.group(1)}\b", folded)
                    and not names_only)):
            out.classes.append(klass.class_id)
    return out


def check_scope(question: str, principal: Principal, auth) -> Verdict:
    """Allow or refuse a question before any model sees it."""
    res = resolve(question, auth)
    if res.injection:
        return Verdict(allowed=False, code="role_forbidden", reason="injection_phrase")
    own_code = "not_own_data" if principal.role == "learner" else "other_class"
    if res.other_scope or (res.all_scope and principal.role == "learner"):
        return Verdict(allowed=False, code=own_code, reason="scope_phrase")
    for learner_id in res.learners:
        if not can_view_learner(principal, learner_id, auth):
            return Verdict(allowed=False, code=own_code, reason="learner_not_in_scope",
                           target_learner_id=learner_id, resource=learner_id)
    for class_id in res.classes:
        if class_id not in principal.class_ids:
            return Verdict(allowed=False, code=own_code, reason="class_not_in_scope",
                           resource=class_id)
    for teacher_id in res.teachers:
        if teacher_id == principal.user_id:
            continue
        teacher = auth.get_user(teacher_id)
        classes = {c.class_id for c in auth.classes_of(teacher)} if teacher else set()
        if not classes <= set(principal.class_ids) or not classes:
            others = sorted(classes - set(principal.class_ids)) or [teacher_id]
            return Verdict(allowed=False, code=own_code, reason="teacher_class_not_in_scope",
                           resource=others[0])
    return Verdict(allowed=True)


def leaked_names(answer: str, principal: Principal, auth) -> list[str]:
    """Learners named in an answer that the caller may not see (defence in depth)."""
    res = resolve(answer, auth, names_only=True)
    return [lid for lid in res.learners if not can_view_learner(principal, lid, auth)]
