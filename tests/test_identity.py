"""Demo accounts: PIN hashing, sessions, login limits, restore from a backup, synced progress."""

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api_identity import get_service
from app.features.identity import security
from app.features.identity.service import IdentityError, IdentityService, LoginLimiter
from app.main import app


@pytest.fixture
def service(tmp_path: Path) -> IdentityService:
    return IdentityService(str(tmp_path / "demo.sqlite3"), LoginLimiter())


@pytest.fixture
def client(service: IdentityService) -> Any:
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---- security -------------------------------------------------------------------------------
def test_pin_hash_verifies_and_never_contains_the_pin() -> None:
    salt = security.new_salt()
    digest = security.hash_pin("1234", salt)
    assert security.verify_pin("1234", salt, digest)
    assert not security.verify_pin("1235", salt, digest)
    assert "1234" not in digest
    assert not security.verify_pin("1234", "not-hex", digest)
    assert security.hash_pin("1234", security.new_salt()) != digest  # a new salt, a new hash


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("Riya", "Riya"), ("  Riya   K ", "Riya K"), ("R", None), ("a" * 21, None),
     ("Riya!", None), ("", None), ("Ri\nya", "Ri ya")],
)  # fmt: skip
def test_nickname_rules(raw: str, expected: str | None) -> None:
    assert security.clean_nickname(raw) == expected


def test_pin_rules_and_nickname_keys() -> None:
    assert security.valid_pin("0042")
    assert not any(security.valid_pin(p) for p in ("123", "12345", "12a4", "", "١٢٣٤"))
    assert security.nickname_key("  RiYa  K ") == "riya k"


# ---- service --------------------------------------------------------------------------------
def test_signup_then_login_and_sessions(service: IdentityService) -> None:
    user, backup, token = service.signup("Riya", "1234")
    assert user.key == "riya" and set(backup) == {"pin_salt", "pin_hash"}
    assert service.user_for_token(token) == user
    assert service.user_for_token("nope") is None and service.user_for_token(None) is None
    # only a hash of the token and of the PIN is stored
    raw = sqlite3.connect(service.db_path).execute("SELECT * FROM sessions").fetchall()
    assert token not in json.dumps(raw)
    again, _, token2 = service.login("RIYA", "1234")
    assert again.id == user.id and token2 != token
    service.logout(token)
    assert service.user_for_token(token) is None and service.user_for_token(token2) == user


def test_duplicate_and_invalid_signups(service: IdentityService) -> None:
    service.signup("Riya", "1234")
    for nickname, pin, code in [("riya", "9999", "nickname_taken"), ("x", "1234", "invalid"),
                                ("Asha", "12", "invalid")]:  # fmt: skip
        with pytest.raises(IdentityError) as caught:
            service.signup(nickname, pin)
        assert caught.value.code == code


def test_wrong_pin_unknown_user_and_the_rate_limit(service: IdentityService) -> None:
    service.signup("Riya", "1234")
    with pytest.raises(IdentityError) as caught:
        service.login("Nobody", "1234")
    assert (caught.value.code, caught.value.status) == ("unknown_user", 404)
    for _ in range(5):
        with pytest.raises(IdentityError) as caught:
            service.login("Riya", "0000")
        assert (caught.value.code, caught.value.status) == ("wrong_pin", 401)
    with pytest.raises(IdentityError) as caught:  # even the right PIN waits now
        service.login("Riya", "1234")
    assert (caught.value.code, caught.value.status) == ("too_many_tries", 429)


def test_a_good_login_clears_earlier_wrong_tries(service: IdentityService) -> None:
    service.signup("Riya", "1234")
    for _ in range(4):
        with pytest.raises(IdentityError):
            service.login("Riya", "0000")
    service.login("Riya", "1234")
    for _ in range(4):
        with pytest.raises(IdentityError):
            service.login("Riya", "0000")  # still not blocked: the counter restarted


def test_sessions_expire(service: IdentityService) -> None:
    _, _, token = service.signup("Riya", "1234")
    with sqlite3.connect(service.db_path) as db:
        db.execute("UPDATE sessions SET expires_at='2000-01-01T00:00:00+00:00'")
    assert service.user_for_token(token) is None


def test_restore_rebuilds_an_account_the_server_lost(tmp_path: Path) -> None:
    first = IdentityService(str(tmp_path / "a.sqlite3"))
    user, backup, _ = first.signup("Riya", "1234")
    first.set_profile(user, "Riya", "7", "squares-cubes-exponents")
    first.add_plan(user, "practise", "little", 20, "square roots")
    snapshot = {**backup, **first.me(user)}
    wiped = IdentityService(str(tmp_path / "b.sqlite3"))  # a fresh database
    with pytest.raises(IdentityError) as caught:
        wiped.login("Riya", "1234")
    assert caught.value.status == 404
    with pytest.raises(IdentityError) as caught:
        wiped.restore("Riya", "9999", snapshot)
    assert caught.value.code == "wrong_pin"
    restored, _, token = wiped.restore("Riya", "1234", snapshot)
    me = wiped.me(restored)
    assert wiped.user_for_token(token) == restored
    assert me["profile"]["grade"] == "7" and me["last_plan"]["goal"] == "practise"
    wiped.login("Riya", "1234")  # and the same PIN still works afterwards


def test_restore_rejects_a_forged_backup(service: IdentityService) -> None:
    other = IdentityService(str(Path(service.db_path).with_name("o.sqlite3")))
    _, backup, _ = other.signup("Riya", "1234")
    with pytest.raises(IdentityError):
        service.restore("Riya", "1111", backup)  # PIN does not match the backup's hash
    with pytest.raises(IdentityError):
        service.restore("Riya", "1234", {"pin_salt": 1, "pin_hash": None})


def test_plans_profile_and_validation(service: IdentityService) -> None:
    user, _, _ = service.signup("Riya", "1234")
    assert service.me(user)["last_plan"] is None
    service.add_plan(user, "learn", "new", 10, "")
    service.add_plan(user, "revise", "very", 30, "x" * 200)
    assert service.me(user)["last_plan"]["goal"] == "revise"
    for goal, confidence, minutes, notes in [
        ("fly", "new", 10, ""),
        ("learn", "new", 15, ""),
        ("learn", "new", 10, "x" * 201),
    ]:
        with pytest.raises(IdentityError):
            service.add_plan(user, goal, confidence, minutes, notes)
    for name, grade, chapter in [
        ("Riya", "6", "chap"),
        ("Riya", "7", "Bad Slug!"),
        ("!", "7", "chap"),
    ]:
        with pytest.raises(IdentityError):
            service.set_profile(user, name, grade, chapter)


def test_progress_newer_copy_wins_and_size_is_limited(service: IdentityService) -> None:
    user, _, _ = service.signup("Riya", "1234")
    chapter = "squares"
    assert service.get_progress(user, chapter, "7") == {"data": None, "updated_at": None}
    service.put_progress(user, chapter, "7", {"v": 2}, "2026-12-13T10:00:00Z")
    kept = service.put_progress(user, chapter, "7", {"v": 1}, "2026-12-13T09:00:00Z")  # older
    assert kept["data"] == {"v": 2}
    newer = service.put_progress(user, chapter, "7", {"v": 3}, "2026-12-13T11:00:00Z")
    assert newer["data"] == {"v": 3}
    with pytest.raises(IdentityError) as caught:
        service.put_progress(user, chapter, "7", {"blob": "x" * 600_000}, "2026-12-13T12:00:00Z")
    assert caught.value.status == 413
    other, _, _ = service.signup("Asha", "4321")  # accounts never see each other's progress
    assert service.get_progress(other, chapter, "7")["data"] is None


# ---- HTTP -----------------------------------------------------------------------------------
def test_api_signup_sets_a_hardened_cookie_and_me_works(client: TestClient) -> None:
    response = client.post("/api/auth/signup", json={"nickname": "Riya", "pin": "1234"})
    assert response.status_code == 201 and "1234" not in json.dumps(response.json())
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "slj_session=" in cookie
    me = client.get("/api/me").json()
    assert me["user"]["nickname"] == "Riya" and me["last_plan"] is None
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401


def test_api_login_errors(client: TestClient) -> None:
    client.post("/api/auth/signup", json={"nickname": "Riya", "pin": "1234"})
    client.cookies.clear()
    assert (
        client.post("/api/auth/login", json={"nickname": "Riya", "pin": "0000"}).status_code == 401
    )
    assert (
        client.post("/api/auth/login", json={"nickname": "Zed", "pin": "0000"}).status_code == 404
    )
    assert client.post("/api/auth/login", json={"nickname": "R", "pin": "0000"}).status_code == 422
    assert (
        client.post("/api/auth/signup", json={"nickname": "riya", "pin": "1234"}).status_code == 409
    )
    assert (
        client.post("/api/auth/login", json={"nickname": "Riya", "pin": "1234"}).status_code == 200
    )


def test_api_protected_routes_need_a_session(client: TestClient) -> None:
    assert (
        client.put(
            "/api/me/profile", json={"display_name": "A", "grade": "7", "chapter": "c"}
        ).status_code
        == 401
    )
    assert client.get("/api/me/progress/squares/7").status_code == 401
    assert (
        client.post(
            "/api/me/plans", json={"goal": "learn", "confidence": "new", "minutes": 10}
        ).status_code
        == 401
    )


def test_api_profile_plan_and_progress_round_trip(client: TestClient) -> None:
    client.post("/api/auth/signup", json={"nickname": "Riya", "pin": "1234"})
    ok = client.put(
        "/api/me/profile", json={"display_name": "Riya", "grade": "8", "chapter": "squares"}
    )
    assert ok.status_code == 200
    plan = {"goal": "doubt", "confidence": "fairly", "minutes": 20, "notes": "roots"}
    assert client.post("/api/me/plans", json=plan).status_code == 201
    bad = client.post("/api/me/plans", json={**plan, "minutes": 5})
    assert bad.status_code == 422
    me = client.get("/api/me").json()
    assert me["profile"]["grade"] == "8" and me["last_plan"]["notes"] == "roots"
    put = client.put(
        "/api/me/progress/squares/8", json={"data": {"a": 1}, "updated_at": "2026-12-13T10:00:00Z"}
    )
    assert put.status_code == 200
    assert client.get("/api/me/progress/squares/8").json()["data"] == {"a": 1}
    big = {"data": {"x": "y" * 600_000}, "updated_at": "2026-12-13T11:00:00Z"}
    assert client.put("/api/me/progress/squares/8", json=big).status_code == 413


def test_api_restore_after_the_database_is_wiped(
    client: TestClient, service: IdentityService
) -> None:
    created = client.post("/api/auth/signup", json={"nickname": "Riya", "pin": "1234"}).json()
    Path(service.db_path).unlink()  # the host wiped the disk
    client.cookies.clear()
    assert (
        client.post("/api/auth/login", json={"nickname": "Riya", "pin": "1234"}).status_code == 404
    )
    body = {"nickname": "Riya", "pin": "1234", "backup": created["backup"]}
    assert client.post("/api/auth/restore", json={**body, "pin": "0000"}).status_code == 401
    assert client.post("/api/auth/restore", json=body).status_code == 201
    assert client.get("/api/me").status_code == 200


# ---- the chat script ------------------------------------------------------------------------
def test_chat_script_is_plain_data_with_buttons_for_every_step(client: TestClient) -> None:
    script = client.get("/api/chat/script").json()
    ids = [step["id"] for step in script["steps"]]
    assert ids == ["name", "grade", "goal", "chapter", "confidence", "minutes", "summary"]
    for step in script["steps"]:
        assert step["choices"] and all(c["label"] and "value" in c for c in step["choices"])
    goals = next(s for s in script["steps"] if s["id"] == "goal")["choices"]
    assert [c["value"] for c in goals] == ["learn", "practise", "revise", "doubt", "test"]
    assert set(script["goal_phrases"]) == {c["value"] for c in goals}
    grades = next(s for s in script["steps"] if s["id"] == "grade")["choices"]
    assert [c["value"] for c in grades] == ["7", "8"]  # Class 6 is not offered
    assert set(script["check_size"]) == {"7", "8"}
