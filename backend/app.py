from flask import Flask, jsonify, make_response, request
from flask_cors import CORS
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import MySQLdb.cursors
import re
import boto3
from botocore.exceptions import ClientError
from datetime import datetime, timedelta
import hashlib
import secrets
import uuid
import os
from dotenv import load_dotenv

load_dotenv()


def _env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


# --- Configuration (environment-driven, with safe defaults) ---
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "aws-cfsa")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION") or os.getenv("AWS_REGION")
# Optional S3 endpoint override. When set (e.g. LocalStack), boto3 talks to it
# instead of real AWS. When unset, normal AWS endpoints are used.
AWS_ENDPOINT_URL = os.getenv("AWS_ENDPOINT_URL") or None

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500"
    ).split(",")
    if origin.strip()
]

FLASK_DEBUG = _env_bool("FLASK_DEBUG", False)
COOKIE_SECURE = _env_bool("COOKIE_SECURE", False)

# --- Upload limits / validation ---
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024
ALLOWED_EXTENSIONS = {
    "jpg", "jpeg", "png", "gif", "webp",
    "pdf",
    "doc", "docx",
    "mp4", "mov", "webm",
    "txt", "csv",
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
CORS(
    app,
    supports_credentials=True,
    origins=CORS_ORIGINS,
)

# When AWS_ENDPOINT_URL is set we are in a local/demo mode (e.g. LocalStack).
# Passing endpoint_url=None keeps normal AWS behaviour unchanged.
_s3_kwargs = {}
if AWS_ENDPOINT_URL:
    _s3_kwargs["endpoint_url"] = AWS_ENDPOINT_URL
if AWS_REGION:
    _s3_kwargs["region_name"] = AWS_REGION

s3 = boto3.resource("s3", **_s3_kwargs)
s3_client = boto3.client("s3", **_s3_kwargs)

# Presigned URLs must be signed against the host the browser will actually
# call. In Docker, the backend reaches LocalStack by its service name
# (AWS_ENDPOINT_URL), but the browser can only reach it on localhost. We sign
# with AWS_PUBLIC_ENDPOINT_URL so the signature stays valid for the browser
# (no host rewriting that would break SigV4). When unset, we reuse s3_client,
# which is the correct behaviour for real AWS.
AWS_PUBLIC_ENDPOINT_URL = os.getenv("AWS_PUBLIC_ENDPOINT_URL") or None
if AWS_PUBLIC_ENDPOINT_URL:
    _presign_kwargs = {"endpoint_url": AWS_PUBLIC_ENDPOINT_URL}
    if AWS_REGION:
        _presign_kwargs["region_name"] = AWS_REGION
    s3_presign_client = boto3.client("s3", **_presign_kwargs)
else:
    s3_presign_client = s3_client

SESSION_COOKIE_NAME = "cfsa_session"
SESSION_DURATION = timedelta(hours=1)

def generate_presigned_view_url(bucket_name, object_key, file_name, expires_in=3600):
    try:
        return s3_presign_client.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": bucket_name,
                "Key": object_key,
                "ResponseContentDisposition": f'inline; filename="{file_name}"'
            },
            ExpiresIn=expires_in
        )
    except ClientError as e:
        print(f"Error generating view URL for {object_key}: {e}")
        return None

def generate_presigned_download_url(bucket_name, object_key, file_name, expires_in=3600):
    try:
        return s3_presign_client.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": bucket_name,
                "Key": object_key,
                "ResponseContentDisposition": f'attachment; filename="{file_name}"'
            },
            ExpiresIn=expires_in
        )
    except ClientError as e:
        print(f"Error generating download URL for {object_key}: {e}")
        return None

def get_file_type(filename):
    filename = filename.lower()
    if filename.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
        return "image"
    elif filename.endswith(".pdf"):
        return "pdf"
    elif filename.endswith((".doc", ".docx")):
        return "document"
    elif filename.endswith((".mp4", ".mov", ".webm")):
        return "video"
    elif filename.endswith((".txt", ".csv")):
        return "text"
    else:
        return "other"

app.config["MYSQL_HOST"] = os.getenv("MYSQL_HOST")
app.config["MYSQL_USER"] = os.getenv("MYSQL_USER")
app.config["MYSQL_PASSWORD"] = os.getenv("MYSQL_PASSWORD")
app.config["MYSQL_DB"] = os.getenv("MYSQL_DB")
app.config["MYSQL_PORT"] = int(os.getenv("MYSQL_PORT", 3306))

mysql = MySQL(app)

def create_tables():
    cursor = mysql.connection.cursor()
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS user (" \
        "userid VARCHAR(36) NOT NULL PRIMARY KEY, " \
        "password_hash VARCHAR(255) NOT NULL" \
        ")"
    )
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS user_session (" \
        "session_id_hash CHAR(64) NOT NULL PRIMARY KEY, " \
        "userid VARCHAR(36) NOT NULL, " \
        "expires_at DATETIME NOT NULL, " \
        "FOREIGN KEY (userid) REFERENCES user(userid) ON DELETE CASCADE" \
        ")"
    )
    mysql.connection.commit()
    cursor.close()


def hash_session_token(session_token):
    return hashlib.sha256(session_token.encode("utf-8")).hexdigest()


def create_session(userid):
    session_token = secrets.token_urlsafe(32)
    session_hash = hash_session_token(session_token)
    expires_at = datetime.utcnow() + SESSION_DURATION

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM user_session WHERE expires_at <= UTC_TIMESTAMP()")
    cursor.execute("DELETE FROM user_session WHERE userid = %s", (userid,))
    cursor.execute(
        "INSERT INTO user_session (session_id_hash, userid, expires_at) VALUES (%s, %s, %s)",
        (session_hash, userid, expires_at),
    )
    mysql.connection.commit()
    cursor.close()

    return session_token


def get_userid_from_session():
    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_token:
        return None

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM user_session WHERE expires_at <= UTC_TIMESTAMP()")
    cursor.execute(
        "SELECT userid FROM user_session WHERE session_id_hash = %s AND expires_at > UTC_TIMESTAMP()",
        (hash_session_token(session_token),),
    )
    session_row = cursor.fetchone()
    mysql.connection.commit()
    cursor.close()

    if not session_row:
        return None

    return session_row[0]


def clear_session(session_token=None):
    if not session_token:
        return

    cursor = mysql.connection.cursor()
    cursor.execute("DELETE FROM user_session WHERE session_id_hash = %s", (hash_session_token(session_token),))
    mysql.connection.commit()
    cursor.close()


def build_auth_response(payload, userid, status_code):
    response = make_response(jsonify(payload), status_code)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        create_session(userid),
        httponly=True,
        samesite="Lax",
        secure=COOKIE_SECURE,
        max_age=int(SESSION_DURATION.total_seconds()),
    )
    return response


def validate_password(password):
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if len(password) > 20:
        return "Password must be no more than 20 characters long."
    if not re.search(r"[A-Z]", password):
        return "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must contain at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password must contain at least one digit."
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return "Password must contain at least one special character."
    return None


def find_userid_by_password(password):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT userid, password_hash FROM user")
    users = cursor.fetchall()
    cursor.close()

    for user in users:
        if check_password_hash(user[1], password):
            return user[0]
    return None

def init_db():
    """Create tables if they don't exist. Safe to call more than once."""
    with app.app_context():
        create_tables()


# Create tables on startup when a database is reachable. Guarded so the module
# can still be imported (e.g. by the test suite) before the DB is up; callers
# that need the schema use init_db() explicitly.
if os.getenv("SKIP_DB_INIT", "").strip().lower() not in ("1", "true", "yes"):
    try:
        init_db()
    except Exception as exc:  # pragma: no cover - startup diagnostic only
        print(f"Deferred table creation (database not ready yet): {exc}")

@app.route("/password", methods=["GET", "POST"])
def store_password():
    message = ''
    if request.method == "POST" and 'password' in request.form:
        password = request.form.get("password")
        if not password:
            message = "Password is required."
            return jsonify({"status": "error", "code": 400, "message": message})

        existing_userid = find_userid_by_password(password)
        if existing_userid:
            message = "Welcome back! You can now upload your files."
            return build_auth_response(
                {"status": "success", "code": 200, "message": message, "userid": existing_userid},
                existing_userid,
                200,
            )

        validation_error = validate_password(password)
        if validation_error:
            return jsonify({"status": "error", "code": 400, "message": validation_error})

        userid = str(uuid.uuid4())
        password_hash = generate_password_hash(password)
        cursor = mysql.connection.cursor()
        cursor.execute("INSERT INTO user (userid, password_hash) VALUES (%s, %s)", (userid, password_hash))
        mysql.connection.commit()
        cursor.close()
        message = "Password successfully created! You can now upload your files."
        return build_auth_response(
            {"status": "success", "code": 201, "message": message, "userid": userid},
            userid,
            201,
        )

    return jsonify({"status": "error", "code": 400, "message": "Password is required."})


@app.post("/password/login")
def login_password():
    password = request.form.get("password")
    if not password:
        return jsonify({"status": "error", "code": 400, "message": "Password is required."})

    existing_userid = find_userid_by_password(password)
    if not existing_userid:
        return jsonify({"status": "error", "code": 400, "message": "Invalid password. Please try again."})

    message = "Welcome back!"
    return build_auth_response(
        {"status": "success", "code": 200, "message": message, "userid": existing_userid},
        existing_userid,
        200,
    )


@app.get("/health")
def health_check():
    return jsonify({"status": "online", "service": "Backend"})


@app.post("/logout")
def logout():
    clear_session(request.cookies.get(SESSION_COOKIE_NAME))

    response = make_response(jsonify({"status": "success", "code": 200, "message": "You have been logged out."}), 200)
    response.delete_cookie(SESSION_COOKIE_NAME, samesite="Lax")
    return response


@app.route("/api/files", methods=["POST"])
def list_files():
    userid = get_userid_from_session()
    if not userid:
        return jsonify({"status": "error", "code": 401, "message": "Your session has expired. Please enter your password again."}), 401

    bucket_name = S3_BUCKET_NAME
    bucket = s3.Bucket(bucket_name)

    files = []

    for obj in bucket.objects.filter(Prefix=f"{userid}/"):
        if obj.key.endswith("/"):
            continue

        file_name = obj.key.split("/")[-1]
        file_type = get_file_type(file_name)

        view_url = generate_presigned_view_url(bucket_name, obj.key, file_name)
        download_url = generate_presigned_download_url(bucket_name, obj.key, file_name)

        files.append({
            "name": file_name,
            "size": f"{obj.size / 1024:.2f} KB",
            "type": file_type,
            "view_url": view_url,
            "download_url": download_url
        })

    return jsonify({"status": "success", "files": files})


def is_allowed_file(filename):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


@app.route("/api/upload", methods=["POST"])
def upload_file():
    bucket = s3.Bucket(S3_BUCKET_NAME)
    if "file" not in request.files:
        return jsonify({"status": "error", "code": 400, "message": "No file part in the request."})
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"status": "error", "code": 400, "message": "No file selected for uploading."})

    userid = get_userid_from_session()
    if not userid:
        return jsonify({"status": "error", "code": 401, "message": "Your session has expired. Please enter your password again."}), 401

    files = request.files.getlist("file")
    for file in files:
        if not file.filename:
            return jsonify({"status": "error", "code": 400, "message": "No file selected for uploading."})

        # Strip any path components and unsafe characters from the client-supplied name.
        safe_name = secure_filename(file.filename)
        if not safe_name:
            return jsonify({"status": "error", "code": 400, "message": "Invalid file name."})

        if not is_allowed_file(safe_name):
            return jsonify({
                "status": "error",
                "code": 400,
                "message": f"File type not allowed: {file.filename}",
            })

        # Key is always scoped to the authenticated user's folder.
        fullkey = f"{userid}/{safe_name}"
        bucket.upload_fileobj(file, fullkey, ExtraArgs={"ContentType": file.content_type})
    return jsonify({"status": "success", "code": 200, "message": "Upload successful."})


@app.errorhandler(413)
def file_too_large(_error):
    max_mb = MAX_UPLOAD_BYTES // (1024 * 1024)
    return jsonify({
        "status": "error",
        "code": 413,
        "message": f"File is too large. Maximum upload size is {max_mb} MB.",
    }), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=FLASK_DEBUG)