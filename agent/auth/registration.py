"""Rules for learner self-registration: input validation and class choice (no I/O)."""

import re
import unicodedata

USERNAME_RE = re.compile(r"^[a-z][a-z0-9._]{2,31}$")
USERNAME_TAKEN = "Tên đăng nhập đã có người dùng."


class RegistrationError(ValueError):
    """Invalid input (`field` names the offending field) or a username that is taken."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


class UsernameTaken(RegistrationError):
    def __init__(self):
        super().__init__("username", USERNAME_TAKEN)


def clean_registration(username: str, display_name: str, password: str) -> tuple[str, str]:
    """Return (username lowercased, display_name trimmed) or raise RegistrationError."""
    name = username.strip().lower()
    if not USERNAME_RE.match(name):
        raise RegistrationError(
            "username", "Tên đăng nhập gồm 3-32 ký tự: chữ thường, số, dấu chấm hoặc gạch dưới, "
            "bắt đầu bằng chữ cái.")
    shown = " ".join(display_name.split())
    if not 2 <= len(shown) <= 60 or any(unicodedata.category(c) == "Cc" for c in display_name):
        raise RegistrationError("display_name", "Họ và tên cần từ 2 đến 60 ký tự, không chứa ký tự điều khiển.")
    if not 8 <= len(password) <= 200:
        raise RegistrationError("password", "Mật khẩu cần từ 8 đến 200 ký tự.")
    if password.lower() == name:
        raise RegistrationError("password", "Mật khẩu không được trùng tên đăng nhập.")
    return name, shown


def pick_class_id(db) -> str | None:
    """Class (with a teacher) that has the fewest enrolled learners; ties go to the smallest id."""
    row = db.execute(
        "SELECT c.class_id FROM classes c LEFT JOIN enrollments e ON e.class_id=c.class_id "
        "WHERE c.teacher_id IS NOT NULL AND c.teacher_id != '' "
        "GROUP BY c.class_id ORDER BY COUNT(e.learner_id), c.class_id LIMIT 1").fetchone()
    return row[0] if row else None
