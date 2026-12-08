"""Authentication and password-validation tests."""
import io

from conftest import register, login


def test_health_is_public(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "online"


def test_create_account_sets_session_cookie(client, valid_password):
    resp = register(client, valid_password)
    body = resp.get_json()
    assert body["code"] == 201
    assert body["status"] == "success"
    # A session cookie must be issued on account creation.
    assert "cfsa_session" in resp.headers.get("Set-Cookie", "")


def test_returning_user_logs_in_with_same_password(client, valid_password):
    register(client, valid_password)
    # Second call with the same password logs in rather than creating a new account.
    resp = register(client, valid_password)
    assert resp.get_json()["code"] == 200


def test_login_only_rejects_unknown_password(client):
    resp = login(client, "Aa1!neverseen123")
    body = resp.get_json()
    assert body["code"] == 400
    assert "cfsa_session" not in resp.headers.get("Set-Cookie", "")


def test_login_succeeds_for_existing_account(client, valid_password):
    register(client, valid_password)
    fresh = client.application.test_client()
    resp = login(fresh, valid_password)
    assert resp.get_json()["code"] == 200


def test_empty_password_rejected(client):
    resp = client.post("/password", data={"password": ""})
    assert resp.get_json()["code"] == 400


def test_weak_password_rejected(client):
    # Too short, no uppercase/digit/special.
    resp = client.post("/password", data={"password": "abc"})
    assert resp.get_json()["code"] == 400


def test_password_missing_special_char_rejected(client):
    resp = client.post("/password", data={"password": "Abcdefg1"})
    body = resp.get_json()
    assert body["code"] == 400
    assert "special" in body["message"].lower()
