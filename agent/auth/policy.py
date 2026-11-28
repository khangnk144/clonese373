"""Who may see what. Pure functions over a Principal and the AuthStore."""

from agent.auth.models import Principal


class PermissionDenied(Exception):
    """`code`: not_own_data | other_class | role_forbidden."""

    def __init__(self, code: str, message: str | None = None):
        super().__init__(message or code)
        self.code = code


def can_view_learner(principal: Principal, learner_id: str, auth_store) -> bool:
    if principal.role == "learner":
        return principal.user_id == learner_id
    if principal.role == "teacher":
        return any(user.user_id == learner_id
                   for user in auth_store.learners_of_teacher(principal.user_id))
    return False


def require_view_learner(principal: Principal, learner_id: str, auth_store) -> None:
    if can_view_learner(principal, learner_id, auth_store):
        return
    raise PermissionDenied("not_own_data" if principal.role == "learner" else "other_class")


def require_learner(principal: Principal) -> None:
    if principal.role != "learner":
        raise PermissionDenied("role_forbidden", "Tài khoản giáo viên không làm bài luyện tập.")


def require_teacher(principal: Principal) -> None:
    if principal.role != "teacher":
        raise PermissionDenied("role_forbidden", "Chức năng này chỉ dành cho giáo viên.")
