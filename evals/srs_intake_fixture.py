"""TEST ONLY: a stored UC-02 attempt (synthetic essay, no learner) used by the UC-06 intake eval."""

ATTEMPT = {
    "attempt_id": "0" * 32, "item_id": "wt2-university-peer-feedback", "status": "completed",
    "essay": ("Many universities now ask students to comment on each other's drafts. "
              "I think this is useful because learners can mitigate common mistakes before "
              "the final deadline. However, students also do a big effort to read long texts, "
              "so the time must be planned carefully. In my view the method is worth keeping."),
    "assessment": {"task_type": "task2", "corrections": [
        {"original": "do a big effort", "suggestion": "make a great effort",
         "reason": "Sai collocation: dùng make an effort.", "category": "lexis"},
        {"original": "can mitigate common mistakes", "suggestion": "mitigate",
         "reason": "Từ chính xác hơn cho giảm lỗi.", "category": "lexis"},
        {"original": "the time must be planned", "suggestion": "time must be planned",
         "reason": "Thừa mạo từ.", "category": "grammar"},
    ]},
}
