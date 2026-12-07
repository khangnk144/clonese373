"""SQLite store for accounts, classes, login sessions and resource ownership.

Only the sha256 of a session token is stored. Failed logins are throttled per username."""

import hashlib
import json
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from agent.auth.models import OWNER_KINDS, ClassInfo, Principal, User
from agent.auth.passwords import hash_password, verify_password
from agent.auth.registration import UsernameTaken, clean_registration, pick_class_id
from agent.config import ROOT

SESSION_TTL_SECONDS = 12 * 3600
MAX_FAILED_LOGINS = 5
FAIL_WINDOW_SECONDS = 600
LOCK_SECONDS = 600
BAD_CREDENTIALS = "Tên đăng nhập hoặc mật khẩu không đúng."
LOCKED = "Đăng nhập tạm thời bị khóa do thử sai nhiều lần. Vui lòng thử lại sau 10 phút."
# A fixed valid hash so an unknown username costs the same time as a wrong password.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


class InvalidCredentials(Exception):
    pass


class LoginLocked(Exception):
    def __init__(self, retry_after: int):
        super().__init__(LOCKED)
        self.retry_after = retry_after


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthStore:
    def __init__(self, path: Path | None = None, clock=time.time):
        self.path = Path(path or ROOT / "runtime" / "auth.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self.connect() as db:
            db.executescript(
                "CREATE TABLE IF NOT EXISTS users (user_id TEXT PRIMARY KEY, "
                "username TEXT NOT NULL UNIQUE COLLATE NOCASE, display_name TEXT NOT NULL, "
                "role TEXT NOT NULL, password_hash TEXT NOT NULL, class_id TEXT, "
                "consent_code TEXT, allow_teacher_audio INTEGER NOT NULL DEFAULT 0, "
                "simulated INTEGER NOT NULL DEFAULT 1);"
                "CREATE TABLE IF NOT EXISTS classes (class_id TEXT PRIMARY KEY, "
                "name TEXT NOT NULL, teacher_id TEXT);"
                "CREATE TABLE IF NOT EXISTS enrollments (learner_id TEXT NOT NULL, "
                "class_id TEXT NOT NULL, PRIMARY KEY (learner_id, class_id));"
                "CREATE TABLE IF NOT EXISTS login_sessions (token_hash TEXT PRIMARY KEY, "
                "user_id TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL, "
                "revoked INTEGER NOT NULL DEFAULT 0);"
                "CREATE TABLE IF NOT EXISTS resource_owners (kind TEXT NOT NULL, "
                "resource_id TEXT NOT NULL, learner_id TEXT NOT NULL, created_at REAL NOT NULL, "
                "PRIMARY KEY (kind, resource_id));"
                "CREATE INDEX IF NOT EXISTS owners_by_learner ON resource_owners "
                "(learner_id, kind);"
                "CREATE TABLE IF NOT EXISTS login_failures (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "username TEXT NOT NULL, at REAL NOT NULL, locked_until REAL);"
                "CREATE INDEX IF NOT EXISTS failures_by_name ON login_failures (username, at);"
            )
            db.execute("DELETE FROM login_sessions WHERE expires_at < ? OR revoked=1",
                       (self.clock() - 86400,))
            db.execute("DELETE FROM login_failures WHERE at < ?", (self.clock() - 86400,))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    # ---- accounts ---------------------------------------------------------------------
    @staticmethod
    def _user(row) -> User:
        data = {key: row[key] for key in row.keys() if key != "password_hash"}
        data["allow_teacher_audio"] = bool(data["allow_teacher_audio"])
        data["simulated"] = bool(data["simulated"])
        return User(**data)

    def upsert_class(self, class_id: str, name: str, teacher_id: str | None = None) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT INTO classes VALUES (?, ?, ?) ON CONFLICT(class_id) DO UPDATE SET "
                "name=excluded.name, teacher_id=excluded.teacher_id",
                (class_id, name, teacher_id))

    def upsert_user(self, user: User, password: str | None = None) -> str:
        """Create or update the profile. The password is (re)hashed only when it is new or no
        longer verifies, so reseeding is cheap and never changes a matching hash.
        Returns "created" | "updated"."""
        with self.connect() as db:
            row = db.execute("SELECT password_hash FROM users WHERE user_id=?",
                             (user.user_id,)).fetchone()
            current = row["password_hash"] if row else None
            if password is not None and not (current and verify_password(password, current)):
                current = hash_password(password)
            if current is None:
                raise ValueError("A new user needs a password.")
            db.execute(
                "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, "
                "display_name=excluded.display_name, role=excluded.role, "
                "password_hash=excluded.password_hash, class_id=excluded.class_id, "
                "consent_code=excluded.consent_code, "
                "allow_teacher_audio=excluded.allow_teacher_audio, simulated=excluded.simulated",
                (user.user_id, user.username, user.display_name, user.role, current,
                 user.class_id, user.consent_code, int(user.allow_teacher_audio),
                 int(user.simulated)))
            if user.role == "learner":
                db.execute("DELETE FROM enrollments WHERE learner_id=?", (user.user_id,))
                if user.class_id:
                    db.execute("INSERT INTO enrollments VALUES (?, ?)",
                               (user.user_id, user.class_id))
        return "updated" if row else "created"

    def register_learner(self, username: str, display_name: str, password: str) -> User:
        """Self-registration: always a learner, placed in the least-populated class (chosen in
        the same transaction as the insert). Raises RegistrationError / UsernameTaken."""
        name, shown = clean_registration(username, display_name, password)
        password_hash = hash_password(password)
        user_id = "u-" + secrets.token_hex(8)
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")  # serialises concurrent sign-ups: no double count
            try:
                if db.execute("SELECT 1 FROM users WHERE username=?", (name,)).fetchone():
                    raise UsernameTaken()
                class_id = pick_class_id(db)
                db.execute("INSERT INTO users VALUES (?, ?, ?, 'learner', ?, ?, NULL, 0, 0)",
                           (user_id, name, shown, password_hash, class_id))
                if class_id:
                    db.execute("INSERT INTO enrollments VALUES (?, ?)", (user_id, class_id))
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
        finally:
            db.close()
        return User(user_id=user_id, username=name, display_name=shown, role="learner",
                    class_id=class_id, simulated=False)

    def get_user(self, user_id: str) -> User | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        return self._user(row) if row else None

    def get_class(self, class_id: str) -> ClassInfo | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM classes WHERE class_id=?", (class_id,)).fetchone()
        return ClassInfo(**dict(row)) if row else None

    def class_of(self, learner_id: str) -> ClassInfo | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT c.* FROM classes c JOIN enrollments e ON e.class_id=c.class_id "
                "WHERE e.learner_id=? ORDER BY c.class_id LIMIT 1", (learner_id,)).fetchone()
        return ClassInfo(**dict(row)) if row else None

    def classes_of(self, user: User) -> list[ClassInfo]:
        """Classes a learner is enrolled in, or a teacher teaches."""
        sql = ("SELECT c.* FROM classes c JOIN enrollments e ON e.class_id=c.class_id "
               "WHERE e.learner_id=? ORDER BY c.class_id")
        if user.role == "teacher":
            sql = "SELECT * FROM classes WHERE teacher_id=? ORDER BY class_id"
        with self.connect() as db:
            return [ClassInfo(**dict(row)) for row in db.execute(sql, (user.user_id,))]

    def learners_of_teacher(self, teacher_id: str) -> list[User]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT DISTINCT u.* FROM users u JOIN enrollments e ON e.learner_id=u.user_id "
                "JOIN classes c ON c.class_id=e.class_id WHERE c.teacher_id=? AND u.role='learner' "
                "ORDER BY u.class_id, u.display_name", (teacher_id,)).fetchall()
        return [self._user(row) for row in rows]

    def learners_of_class(self, class_id: str) -> list[User]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT u.* FROM users u JOIN enrollments e ON e.learner_id=u.user_id "
                "WHERE e.class_id=? AND u.role='learner' ORDER BY u.display_name",
                (class_id,)).fetchall()
        return [self._user(row) for row in rows]

    def find_user_by_name(self, text: str) -> list[User]:
        """Case-insensitive match on username or part of the display name (all matches)."""
        needle = text.strip().lower()
        if not needle:
            return []
        with self.connect() as db:
            rows = db.execute("SELECT * FROM users ORDER BY display_name").fetchall()
        return [self._user(row) for row in rows
                if needle == row["username"].lower() or needle in row["display_name"].lower()]

    def list_users(self) -> list[User]:
        """Every account (used by the report assistant to recognise names in a question)."""
        with self.connect() as db:
            rows = db.execute("SELECT * FROM users ORDER BY display_name").fetchall()
        return [self._user(row) for row in rows]

    def list_classes(self) -> list[ClassInfo]:
        with self.connect() as db:
            rows = db.execute("SELECT * FROM classes ORDER BY class_id").fetchall()
        return [ClassInfo(**dict(row)) for row in rows]

    def principal_for(self, user: User) -> Principal:
        return Principal(user_id=user.user_id, role=user.role, display_name=user.display_name,
                         class_ids=[c.class_id for c in self.classes_of(user)])

    # ---- login ------------------------------------------------------------------------
    def _locked_until(self, db, name: str) -> float:
        row = db.execute("SELECT MAX(locked_until) FROM login_failures WHERE username=?",
                         (name,)).fetchone()
        return row[0] or 0.0

    def authenticate(self, username: str, password: str) -> User:
        """Verify credentials. Raises InvalidCredentials or LoginLocked (never says which part
        was wrong). A locked username is refused even with the right password."""
        name = username.strip().lower()[:64]
        now = self.clock()
        with self.connect() as db:
            until = self._locked_until(db, name)
            if until > now:
                raise LoginLocked(int(until - now) + 1)
            row = db.execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
        ok = verify_password(password, row["password_hash"] if row else _DUMMY_HASH)
        if ok and row:
            with self.connect() as db:
                db.execute("DELETE FROM login_failures WHERE username=?", (name,))
            return self._user(row)
        with self.connect() as db:
            db.execute("INSERT INTO login_failures (username, at) VALUES (?, ?)", (name, now))
            count = db.execute("SELECT COUNT(*) FROM login_failures WHERE username=? AND at>?",
                               (name, now - FAIL_WINDOW_SECONDS)).fetchone()[0]
            if count >= MAX_FAILED_LOGINS:
                db.execute("UPDATE login_failures SET locked_until=? WHERE id="
                           "(SELECT MAX(id) FROM login_failures WHERE username=?)",
                           (now + LOCK_SECONDS, name))
        raise InvalidCredentials(BAD_CREDENTIALS)

    def create_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = self.clock()
        with self.connect() as db:
            db.execute("INSERT INTO login_sessions VALUES (?, ?, ?, ?, 0)",
                       (token_hash(token), user_id, now, now + SESSION_TTL_SECONDS))
        return token

    def principal_for_token(self, token: str | None) -> Principal | None:
        if not token or len(token) > 200:
            return None
        with self.connect() as db:
            row = db.execute(
                "SELECT u.* FROM login_sessions s JOIN users u ON u.user_id=s.user_id "
                "WHERE s.token_hash=? AND s.revoked=0 AND s.expires_at>?",
                (token_hash(token), self.clock())).fetchone()
        return self.principal_for(self._user(row)) if row else None

    def revoke_session(self, token: str | None) -> bool:
        if not token:
            return False
        with self.connect() as db:
            return db.execute("UPDATE login_sessions SET revoked=1 WHERE token_hash=? AND "
                              "revoked=0", (token_hash(token),)).rowcount > 0

    # ---- ownership --------------------------------------------------------------------
    @staticmethod
    def _kind(kind: str) -> str:
        if kind not in OWNER_KINDS:
            raise ValueError(f"Unknown resource kind: {kind}")
        return kind

    def set_owner(self, kind: str, resource_id: str, learner_id: str) -> None:
        """First owner wins: re-registering a resource never moves it to someone else."""
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO resource_owners VALUES (?, ?, ?, ?)",
                       (self._kind(kind), resource_id, learner_id, self.clock()))

    def owner_of(self, kind: str, resource_id: str) -> str | None:
        with self.connect() as db:
            row = db.execute("SELECT learner_id FROM resource_owners WHERE kind=? AND "
                             "resource_id=?", (self._kind(kind), resource_id)).fetchone()
        return row[0] if row else None

    def owned_ids(self, kind: str, learner_id: str) -> list[str]:
        with self.connect() as db:
            rows = db.execute("SELECT resource_id FROM resource_owners WHERE kind=? AND "
                              "learner_id=? ORDER BY created_at", (self._kind(kind), learner_id))
            return [row[0] for row in rows]

    def delete_owner(self, kind: str, resource_id: str) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM resource_owners WHERE kind=? AND resource_id=?",
                       (self._kind(kind), resource_id))

    def delete_owners_of(self, learner_id: str) -> int:
        with self.connect() as db:
            return db.execute("DELETE FROM resource_owners WHERE learner_id=?",
                              (learner_id,)).rowcount

    # ---- seed -------------------------------------------------------------------------
    def seed_from_file(self, path: Path, password: str) -> dict:
        """Load data/demo/accounts.json (idempotent). Returns counts."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        counts = {"classes": 0, "users_created": 0, "users_updated": 0}
        for entry in data.get("classes", []):
            self.upsert_class(entry["class_id"], entry["name"], entry.get("teacher_id"))
            counts["classes"] += 1
        for entry in data.get("users", []):
            user = User(simulated=bool(data.get("simulated", True)), **entry)
            result = self.upsert_user(user, password)
            counts["users_created" if result == "created" else "users_updated"] += 1
        return counts
