"""Demo accounts: sign up, log in, restore from a browser backup, sessions, plans, results and a
synced copy of the learner's progress. No PIN, hash, token or note is ever logged."""

import json
import re
import sqlite3
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.features.engine.safety import mask_pii
from app.features.identity import security
from app.features.identity.db import connect

MAX_FAILS = 5
FAIL_WINDOW_SECONDS = 300
MAX_PROGRESS_BYTES = 512 * 1024
MAX_BACKUP_BYTES = 128 * 1024
GOALS = ("learn", "practise", "revise", "doubt", "test")
CONFIDENCE = ("new", "little", "fairly", "very")
MINUTES = (10, 20, 30)


class IdentityError(Exception):
    """A rule was broken. `code` is a short machine-readable reason; `status` the HTTP status."""

    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class User:
    id: int
    nickname: str
    key: str

    def public(self) -> dict[str, Any]:
        return {"id": self.id, "nickname": self.nickname, "key": self.key}


class LoginLimiter:
    """At most five wrong PINs per nickname in five minutes, counted in memory."""

    def __init__(self) -> None:
        self._fails: dict[str, deque[float]] = defaultdict(deque)

    def _recent(self, key: str) -> deque[float]:
        fails = self._fails[key]
        cutoff = time.monotonic() - FAIL_WINDOW_SECONDS
        while fails and fails[0] < cutoff:
            fails.popleft()
        return fails

    def blocked(self, key: str) -> bool:
        return len(self._recent(key)) >= MAX_FAILS

    def fail(self, key: str) -> None:
        self._recent(key).append(time.monotonic())

    def clear(self, key: str) -> None:
        self._fails.pop(key, None)


def _json_size_ok(value: object, limit: int) -> bool:
    return len(json.dumps(value, separators=(",", ":")).encode()) <= limit


class IdentityService:
    def __init__(self, db_path: str, limiter: LoginLimiter | None = None) -> None:
        self.db_path = db_path
        self.limiter = limiter or LoginLimiter()

    # ---- accounts -------------------------------------------------------------------------
    def signup(self, nickname: str, pin: str) -> tuple[User, dict[str, str], str]:
        name = security.clean_nickname(nickname)
        if name is None or not security.valid_pin(pin):
            raise IdentityError("invalid", 422)
        salt = security.new_salt()
        pin_hash = security.hash_pin(pin, salt)
        key = security.nickname_key(name)
        with connect(self.db_path) as db:
            try:
                created = security.iso(security.now())
                cursor = db.execute(
                    "INSERT INTO users(nickname, nickname_key, pin_salt, pin_hash, created_at)"
                    " VALUES(?,?,?,?,?)",
                    (name, key, salt, pin_hash, created),
                )
            except sqlite3.IntegrityError as error:
                raise IdentityError("nickname_taken", 409) from error
            user_id = int(cursor.lastrowid or 0)
            db.execute(
                "INSERT INTO profiles(user_id, display_name, updated_at) VALUES(?,?,?)",
                (user_id, name, created),
            )
            token = self._open_session(db, user_id)
        return User(user_id, name, key), {"pin_salt": salt, "pin_hash": pin_hash}, token

    def login(self, nickname: str, pin: str) -> tuple[User, dict[str, str], str]:
        name = security.clean_nickname(nickname)
        if name is None or not security.valid_pin(pin):
            raise IdentityError("invalid", 422)
        key = security.nickname_key(name)
        if self.limiter.blocked(key):
            raise IdentityError("too_many_tries", 429)
        with connect(self.db_path) as db:
            row = db.execute("SELECT * FROM users WHERE nickname_key=?", (key,)).fetchone()
            if row is None:
                raise IdentityError("unknown_user", 404)
            if not security.verify_pin(pin, row["pin_salt"], row["pin_hash"]):
                self.limiter.fail(key)
                raise IdentityError("wrong_pin", 401)
            self.limiter.clear(key)
            token = self._open_session(db, row["id"])
            user = User(row["id"], row["nickname"], key)
            backup = {"pin_salt": row["pin_salt"], "pin_hash": row["pin_hash"]}
        return user, backup, token

    def restore(
        self, nickname: str, pin: str, backup: dict[str, Any]
    ) -> tuple[User, dict[str, str], str]:
        """Recreate an account that the server lost, from the copy kept in the browser. The PIN
        typed now must match the backup's salt and hash."""
        name = security.clean_nickname(nickname)
        salt, pin_hash = backup.get("pin_salt"), backup.get("pin_hash")
        if name is None or not security.valid_pin(pin):
            raise IdentityError("invalid", 422)
        if not isinstance(salt, str) or not isinstance(pin_hash, str):
            raise IdentityError("invalid", 422)
        if not _json_size_ok(backup, MAX_BACKUP_BYTES):
            raise IdentityError("too_large", 413)
        key = security.nickname_key(name)
        if self.limiter.blocked(key):
            raise IdentityError("too_many_tries", 429)
        if not security.verify_pin(pin, salt, pin_hash):
            self.limiter.fail(key)
            raise IdentityError("wrong_pin", 401)
        self.limiter.clear(key)
        with connect(self.db_path) as db:
            try:
                created = security.iso(security.now())
                cursor = db.execute(
                    "INSERT INTO users(nickname, nickname_key, pin_salt, pin_hash, created_at)"
                    " VALUES(?,?,?,?,?)",
                    (name, key, salt, pin_hash, created),
                )
            except sqlite3.IntegrityError as error:
                raise IdentityError("nickname_taken", 409) from error
            user_id = int(cursor.lastrowid or 0)
            raw_profile = backup.get("profile")
            profile: dict[str, Any] = raw_profile if isinstance(raw_profile, dict) else {}
            display = str(profile.get("display_name") or name)[:20]
            db.execute(
                "INSERT INTO profiles(user_id, display_name, grade, chapter, updated_at)"
                " VALUES(?,?,?,?,?)",
                (
                    user_id,
                    display,
                    _grade(profile.get("grade")),
                    _slug(profile.get("chapter")),
                    created,
                ),
            )
            plan = backup.get("last_plan")
            if isinstance(plan, dict) and _plan_ok(plan):
                self._insert_plan(db, user_id, plan, str(plan.get("created_at") or created))
            result = backup.get("last_assessment")
            if isinstance(result, dict) and result.get("chapter") and result.get("grade"):
                db.execute(
                    "INSERT INTO assessments(user_id, chapter, grade, created_at, answers_json,"
                    " result_json) VALUES(?,?,?,?,?,?)",
                    (user_id, str(result["chapter"]), str(result["grade"]),
                     str(result.get("created_at") or created), "[]", json.dumps(result)),
                )  # fmt: skip
            token = self._open_session(db, user_id)
        return User(user_id, name, key), {"pin_salt": salt, "pin_hash": pin_hash}, token

    # ---- sessions -------------------------------------------------------------------------
    @staticmethod
    def _open_session(db: sqlite3.Connection, user_id: int) -> str:
        token = security.new_token()
        start = security.now()
        db.execute(
            "INSERT INTO sessions(token_hash, user_id, created_at, expires_at) VALUES(?,?,?,?)",
            (
                security.hash_token(token), user_id,
                security.iso(start), security.iso(security.session_expiry(start)),
            ),
        )  # fmt: skip
        db.execute("DELETE FROM sessions WHERE expires_at < ?", (security.iso(start),))
        return token

    def user_for_token(self, token: str | None) -> User | None:
        if not token:
            return None
        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT u.id, u.nickname, u.nickname_key, s.expires_at FROM sessions s"
                " JOIN users u ON u.id = s.user_id WHERE s.token_hash=?",
                (security.hash_token(token),),
            ).fetchone()
        if row is None or datetime.fromisoformat(row["expires_at"]) < security.now():
            return None
        return User(row["id"], row["nickname"], row["nickname_key"])

    def logout(self, token: str | None) -> None:
        if token:
            with connect(self.db_path) as db:
                db.execute("DELETE FROM sessions WHERE token_hash=?", (security.hash_token(token),))

    # ---- profile, plans, results ----------------------------------------------------------
    def me(self, user: User) -> dict[str, Any]:
        with connect(self.db_path) as db:
            profile = db.execute("SELECT * FROM profiles WHERE user_id=?", (user.id,)).fetchone()
            plan = db.execute(
                "SELECT * FROM day_plans WHERE user_id=? ORDER BY id DESC LIMIT 1", (user.id,)
            ).fetchone()
            result = db.execute(
                "SELECT result_json FROM assessments WHERE user_id=? ORDER BY id DESC LIMIT 1",
                (user.id,),
            ).fetchone()
        return {
            "user": user.public(),
            "profile": {
                "display_name": profile["display_name"], "grade": profile["grade"],
                "chapter": profile["chapter"],
            } if profile else None,
            "last_plan": {
                "goal": plan["goal"], "confidence": plan["confidence"],
                "minutes": plan["minutes"], "notes": plan["notes"],
                "created_at": plan["created_at"],
            } if plan else None,
            "last_assessment": json.loads(result["result_json"]) if result else None,
        }  # fmt: skip

    def set_profile(self, user: User, display_name: str, grade: str, chapter: str) -> None:
        name = security.clean_nickname(display_name)
        if name is None or _grade(grade) is None or _slug(chapter) is None:
            raise IdentityError("invalid", 422)
        with connect(self.db_path) as db:
            db.execute(
                "UPDATE profiles SET display_name=?, grade=?, chapter=?, updated_at=?"
                " WHERE user_id=?",
                (name, grade, chapter, security.iso(security.now()), user.id),
            )

    def add_plan(self, user: User, goal: str, confidence: str, minutes: int, notes: str) -> None:
        plan = {"goal": goal, "confidence": confidence, "minutes": minutes, "notes": notes}
        if not _plan_ok(plan):
            raise IdentityError("invalid", 422)
        with connect(self.db_path) as db:
            self._insert_plan(db, user.id, plan, security.iso(security.now()))

    @staticmethod
    def _insert_plan(db: sqlite3.Connection, user_id: int, plan: dict[str, Any], when: str) -> None:
        db.execute(
            "INSERT INTO day_plans(user_id, created_at, goal, confidence, minutes, notes)"
            " VALUES(?,?,?,?,?,?)",
            (user_id, when, plan["goal"], plan["confidence"], int(plan["minutes"]),
             mask_pii(str(plan.get("notes") or ""))[0][:200]),
        )  # fmt: skip

    def save_assessment(
        self, user: User, chapter: str, grade: str, answers: list[dict[str, Any]],
        result: dict[str, Any],
    ) -> None:  # fmt: skip
        with connect(self.db_path) as db:
            db.execute(
                "INSERT INTO assessments(user_id, chapter, grade, created_at, answers_json,"
                " result_json) VALUES(?,?,?,?,?,?)",
                (user.id, chapter, grade, security.iso(security.now()),
                 json.dumps(answers), json.dumps(result)),
            )  # fmt: skip

    # ---- progress sync --------------------------------------------------------------------
    def get_progress(self, user: User, chapter: str, grade: str) -> dict[str, Any]:
        with connect(self.db_path) as db:
            row = db.execute(
                "SELECT data_json, updated_at FROM progress"
                " WHERE user_id=? AND chapter=? AND grade=?",
                (user.id, chapter, grade),
            ).fetchone()
        if row is None:
            return {"data": None, "updated_at": None}
        return {"data": json.loads(row["data_json"]), "updated_at": row["updated_at"]}

    def put_progress(
        self, user: User, chapter: str, grade: str, data: dict[str, Any], updated_at: str
    ) -> dict[str, Any]:
        if _slug(chapter) is None or _grade(grade) is None:
            raise IdentityError("invalid", 422)
        raw = json.dumps(_mask_typed_text(data), separators=(",", ":"))
        if len(raw.encode()) > MAX_PROGRESS_BYTES:
            raise IdentityError("too_large", 413)
        with connect(self.db_path) as db:
            db.execute(
                "INSERT INTO progress(user_id, chapter, grade, data_json, updated_at)"
                " VALUES(?,?,?,?,?) ON CONFLICT(user_id, chapter, grade) DO UPDATE SET"
                " data_json=excluded.data_json, updated_at=excluded.updated_at"
                " WHERE excluded.updated_at >= progress.updated_at",
                (user.id, chapter, grade, raw, updated_at),
            )
        return self.get_progress(user, chapter, grade)  # the newer copy wins


def _mask_typed_text(data: dict[str, Any]) -> dict[str, Any]:
    """The progress copy with the learner's own-words explanations masked: the only text typed
    freely in it (answers are left alone, so large numbers in them stay as they were)."""
    lessons = data.get("lessons")
    if not isinstance(lessons, dict):
        return data
    masked: dict[str, Any] = {}
    for lesson_id, lesson in lessons.items():
        if isinstance(lesson, dict) and isinstance(lesson.get("explanation"), str):
            lesson = {**lesson, "explanation": mask_pii(lesson["explanation"])[0]}
        masked[lesson_id] = lesson
    return {**data, "lessons": masked}


def _grade(value: object) -> str | None:
    return value if value in ("7", "8") else None


def _slug(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[a-z0-9-]{1,60}", value) else None


def _plan_ok(plan: dict[str, Any]) -> bool:
    return (
        plan.get("goal") in GOALS
        and plan.get("confidence") in CONFIDENCE
        and plan.get("minutes") in MINUTES
        and len(str(plan.get("notes") or "")) <= 200
    )
