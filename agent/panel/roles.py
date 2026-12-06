"""Examiner personas, prompt versions and the per-role permission table (pure, no heavy imports).

The table is the single source of truth: the examiner loop refuses to start when its toolset
differs from the allowlist, and tests assert the table itself."""

EXAMINER_IDS = ("A", "B")
EXAMINER_PROMPT_VERSIONS = {"A": "panel-examiner-a-v1.0", "B": "panel-examiner-b-v1.0"}
MODERATOR_PROMPT_VERSION = "panel-moderator-v1.0"

PERSONAS = {
    "A": (
        "You are Examiner A. You weigh Task Response / Task Achievement and Coherence and "
        "Cohesion most carefully: check that every part of the prompt is answered, that the "
        "position is clear and developed, and that paragraphing and linking support the "
        "argument. You still grade all four criteria with evidence and descriptor references."
    ),
    "B": (
        "You are Examiner B. You weigh Lexical Resource and Grammatical Range and Accuracy most "
        "carefully: check precision and range of vocabulary, collocation, error frequency and "
        "sentence variety. You still grade all four criteria with evidence and descriptor "
        "references."
    ),
}

READ_TOOLS = frozenset({"load_skill", "retrieve_descriptors", "compute_band"})
# Everything a role may NOT do. Examiners never write and never touch a learner profile.
FORBIDDEN_CAPABILITIES = frozenset({
    "save_attempt", "save_assessment", "write_profile", "read_profile", "read_learner_profile",
    "record_score", "read_other_examiner", "call_moderator",
})

PERMISSIONS: dict[str, dict] = {
    "examiner_a": {"tools": READ_TOOLS, "can_write": False, "learner_profile": False,
                   "sees_other_examiner": False},
    "examiner_b": {"tools": READ_TOOLS, "can_write": False, "learner_profile": False,
                   "sees_other_examiner": False},
    # The moderator has no tools: it reads both assessments as data and returns JSON.
    "moderator": {"tools": frozenset(), "can_write": False, "learner_profile": False,
                  "sees_other_examiner": True},
}


def role_key(examiner_id: str) -> str:
    return f"examiner_{examiner_id.lower()}"


def allowed_tools(role: str) -> frozenset[str]:
    return PERMISSIONS[role]["tools"]


def check_permission_table() -> None:
    """Raise AssertionError when the declared table breaks the UC-07 rules."""
    for role, grant in PERMISSIONS.items():
        assert not grant["can_write"], f"{role} must be read-only"
        assert not grant["learner_profile"], f"{role} must not reach the learner profile"
        assert not (grant["tools"] & FORBIDDEN_CAPABILITIES), f"{role} has a forbidden tool"
    for role in ("examiner_a", "examiner_b"):
        assert PERMISSIONS[role]["tools"] <= READ_TOOLS
        assert not PERMISSIONS[role]["sees_other_examiner"]
