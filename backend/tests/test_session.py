"""Session expiry and logout tests."""
from datetime import datetime, timedelta

from conftest import register


def _expire_all_sessions(app_module):
    with app_module.app.app_context():
        cursor = app_module.mysql.connection.cursor()
        cursor.execute(
            "UPDATE user_session SET expires_at = %s",
            (datetime.utcnow() - timedelta(hours=2),),
        )
        app_module.mysql.connection.commit()
        cursor.close()


def test_logout_invalidates_session(client, valid_password):
    register(client, valid_password)
    # Authenticated action works before logout.
    assert client.post("/api/files").status_code == 200

    resp = client.post("/logout")
    assert resp.get_json()["code"] == 200

    # After logout the session is gone server-side.
    assert client.post("/api/files").status_code == 401


def test_expired_session_is_rejected(app_module, valid_password):
    client = app_module.app.test_client()
    register(client, valid_password)
    assert client.post("/api/files").status_code == 200

    _expire_all_sessions(app_module)

    resp = client.post("/api/files")
    assert resp.status_code == 401
    assert resp.get_json()["code"] == 401


def test_logout_without_session_is_safe(client):
    resp = client.post("/logout")
    assert resp.status_code == 200
