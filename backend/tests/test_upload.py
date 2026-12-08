"""Upload validation, presigned URL, and unauthorized-access tests."""
import io

from conftest import register


def _upload(client, filename, content=b"hello world", field="file"):
    data = {field: (io.BytesIO(content), filename)}
    return client.post("/api/upload", data=data, content_type="multipart/form-data")


def test_upload_requires_authentication(client):
    resp = _upload(client, "note.txt")
    assert resp.status_code == 401
    assert resp.get_json()["code"] == 401


def test_list_files_requires_authentication(client):
    resp = client.post("/api/files")
    assert resp.status_code == 401
    assert resp.get_json()["code"] == 401


def test_authenticated_upload_succeeds(client, valid_password):
    register(client, valid_password)
    resp = _upload(client, "note.txt")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "success"


def test_disallowed_extension_rejected(client, valid_password):
    register(client, valid_password)
    resp = _upload(client, "evil.exe")
    body = resp.get_json()
    assert body["code"] == 400
    assert "not allowed" in body["message"].lower()


def test_filename_with_path_traversal_is_sanitized(app_module, valid_password):
    client = app_module.app.test_client()
    register(client, valid_password)

    # A malicious name must not escape the user's folder.
    resp = _upload(client, "../../etc/passwd.txt")
    assert resp.status_code == 200

    userid = _current_userid(app_module)
    keys = _list_keys(app_module)
    # Every stored key stays under "<userid>/" and has no parent-dir segments.
    assert keys, "expected at least one stored object"
    for key in keys:
        assert key.startswith(f"{userid}/")
        assert ".." not in key


def test_uploaded_file_is_listed_with_presigned_urls(client, valid_password):
    register(client, valid_password)
    _upload(client, "photo.png", content=b"\x89PNG\r\n")

    resp = client.post("/api/files")
    assert resp.status_code == 200
    files = resp.get_json()["files"]
    assert len(files) == 1
    entry = files[0]
    assert entry["name"] == "photo.png"
    assert entry["type"] == "image"
    # Presigned URLs are generated and carry a signature (SigV4 uses
    # X-Amz-Signature; older/mocked signers use Signature=).
    def _is_signed(url):
        return bool(url) and ("X-Amz-Signature" in url or "Signature=" in url)

    assert _is_signed(entry["view_url"])
    assert _is_signed(entry["download_url"])
    # View is inline, download is attachment.
    assert "inline" in entry["view_url"]
    assert "attachment" in entry["download_url"]


def test_oversized_upload_rejected(app_module, valid_password):
    client = app_module.app.test_client()
    register(client, valid_password)

    # Shrink the limit so the test payload is cheap.
    app_module.app.config["MAX_CONTENT_LENGTH"] = 100
    resp = _upload(client, "big.txt", content=b"x" * 500)
    assert resp.status_code == 413
    assert resp.get_json()["code"] == 413


# --- helpers that reach into the app/moto state -----------------------------

def _current_userid(app_module):
    with app_module.app.app_context():
        cursor = app_module.mysql.connection.cursor()
        cursor.execute("SELECT userid FROM user LIMIT 1")
        row = cursor.fetchone()
        cursor.close()
        return row[0]


def _list_keys(app_module):
    bucket = app_module.s3.Bucket(app_module.S3_BUCKET_NAME)
    return [obj.key for obj in bucket.objects.all()]
