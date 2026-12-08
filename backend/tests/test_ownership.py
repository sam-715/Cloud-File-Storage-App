"""File ownership isolation: a user can only see their own files."""
import io
import uuid

from conftest import register


def _upload(client, filename, content=b"data"):
    data = {"file": (io.BytesIO(content), filename)}
    return client.post("/api/upload", data=data, content_type="multipart/form-data")


def _names(resp):
    return sorted(f["name"] for f in resp.get_json()["files"])


def test_users_only_see_their_own_files(app_module):
    pw_a = f"Aa1!{uuid.uuid4().hex[:12]}"
    pw_b = f"Bb2!{uuid.uuid4().hex[:12]}"

    # Separate clients => separate sessions/cookies.
    user_a = app_module.app.test_client()
    user_b = app_module.app.test_client()

    register(user_a, pw_a)
    register(user_b, pw_b)

    assert _upload(user_a, "a-only.txt").status_code == 200
    assert _upload(user_b, "b-only.txt").status_code == 200

    files_a = user_a.post("/api/files")
    files_b = user_b.post("/api/files")

    assert _names(files_a) == ["a-only.txt"]
    assert _names(files_b) == ["b-only.txt"]

    # Neither user's listing contains the other's file.
    assert "b-only.txt" not in _names(files_a)
    assert "a-only.txt" not in _names(files_b)


def test_objects_are_namespaced_by_userid(app_module):
    pw = f"Aa1!{uuid.uuid4().hex[:12]}"
    client = app_module.app.test_client()
    register(client, pw)
    _upload(client, "doc.txt")

    with app_module.app.app_context():
        cursor = app_module.mysql.connection.cursor()
        cursor.execute("SELECT userid FROM user LIMIT 1")
        userid = cursor.fetchone()[0]
        cursor.close()

    bucket = app_module.s3.Bucket(app_module.S3_BUCKET_NAME)
    keys = [obj.key for obj in bucket.objects.all()]
    assert keys == [f"{userid}/doc.txt"]
