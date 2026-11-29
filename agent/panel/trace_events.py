"""Coordination trace: whitelisted, metadata-only events (never essay, quotes or comments)."""

MAX_STRING = 120
# event -> allowed fields. Anything else is rejected, so essay text cannot slip in by accident.
ALLOWED = {
    "panel_started": {"use_case", "item_id", "task_type", "bank_version", "from_attempt_id"},
    "checks_completed": {"word_count", "flags"},
    "examiner_started": {"examiner", "role", "model", "prompt_version", "input_sha256",
                         "examiner_run_id"},
    "examiner_completed": {"examiner", "model", "prompt_version", "input_sha256",
                           "examiner_run_id", "overall", "criteria", "calls", "prompt_tokens",
                           "completion_tokens", "cost_usd", "latency_ms", "off_topic_signal"},
    "independence_verified": {"input_sha256_a", "input_sha256_b", "user_message_sha256",
                              "same_user_message", "a_output_in_b_input", "b_output_in_a_input"},
    "disagreement": {"overall_diff", "max_criterion_diff", "triggered", "reasons",
                     "off_topic_disagreement"},
    "moderator_called": {"called", "reason"},
    "moderator_started": {"model", "prompt_version", "moderator_run_id"},
    "moderator_completed": {"decision", "valid", "repairs", "final_bands", "final_overall",
                            "out_of_range", "cited", "calls", "prompt_tokens",
                            "completion_tokens", "cost_usd", "latency_ms", "model"},
    "escalated": {"code"},
    "on_result_failed": {"error_type"},
    "panel_final": {"status", "final_overall", "final_bands", "needs_teacher_review", "wall_ms",
                    "estimated_usd", "calls"},
    "panel_failed": {"error_type", "recoverable"},
}


def _scalar_ok(value) -> bool:
    if isinstance(value, str):
        return len(value) <= MAX_STRING
    if isinstance(value, dict):
        return all(isinstance(k, str) and len(k) <= MAX_STRING and _scalar_ok(v)
                   for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return all(_scalar_ok(v) for v in value)
    return value is None or isinstance(value, (bool, int, float))


def emit(trace, event: str, **fields) -> None:
    """Emit `event` after checking the field whitelist and that no value is long free text."""
    allowed = ALLOWED.get(event)
    if allowed is None:
        raise ValueError(f"Sự kiện trace không được khai báo: {event}")
    extra = set(fields) - allowed
    if extra:
        raise ValueError(f"Trường trace không được phép cho {event}: {sorted(extra)}")
    for name, value in fields.items():
        if not _scalar_ok(value):
            raise ValueError(f"Giá trị trace không hợp lệ (quá dài hoặc sai kiểu): {event}.{name}")
    trace.emit(event, **fields)
