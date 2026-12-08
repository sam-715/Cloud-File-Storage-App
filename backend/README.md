# Backend (Python / Flask)

Flask REST API that handles authentication, session management, and file operations via AWS S3.

## Stack

- **Flask 3.1** — web framework
- **Flask-MySQLdb** — MySQL integration
- **boto3** — AWS SDK for S3 uploads and presigned URLs
- **Werkzeug** — password hashing (PBKDF2 + salt)
- **python-dotenv** — environment variable loading

## Quick Start

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Backend starts at `http://localhost:5000`. MySQL tables are created automatically on startup if they don't exist.

## Environment Variables

Configuration is read from environment variables. The repository root has a
`.env.example` template with every variable and sensible defaults; copy it to
`.env` and adjust. The main ones:

```
MYSQL_HOST=localhost
MYSQL_USER=your_mysql_user
MYSQL_PASSWORD=your_mysql_password
MYSQL_DB=your_database_name
MYSQL_PORT=3306

S3_BUCKET_NAME=aws-cfsa
AWS_DEFAULT_REGION=us-east-1

# Optional: set these to point at LocalStack for a local demo.
# Leave unset to use real AWS.
# AWS_ENDPOINT_URL=http://localstack:4566
# AWS_PUBLIC_ENDPOINT_URL=http://localhost:4566

FLASK_DEBUG=false        # Flask debugger; keep off outside local dev
COOKIE_SECURE=false      # mark the session cookie Secure (needs HTTPS)
CORS_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
MAX_UPLOAD_MB=25
```

For real AWS, credentials come from the standard boto3 chain
(`~/.aws/credentials`, environment variables, or an IAM role). For the
LocalStack demo, dummy `test` credentials are used and the S3 endpoint is
overridden, so the app never reaches a real AWS bucket.

Tables are created on startup when the database is reachable. If the database
is not up yet (for example while importing the module in tests), startup logs a
notice and continues; `init_db()` can be called to create the schema
explicitly.

## Database Schema

```sql
CREATE TABLE user (
	userid        VARCHAR(36) PRIMARY KEY,
	password_hash VARCHAR(255) NOT NULL
);

CREATE TABLE user_session (
	session_id_hash CHAR(64) PRIMARY KEY,   -- SHA-256 of the raw token
	userid          VARCHAR(36) NOT NULL,
	expires_at      DATETIME NOT NULL,
	FOREIGN KEY (userid) REFERENCES user(userid) ON DELETE CASCADE
);
```

## API Endpoints

### `GET /health`
Returns service status.

```json
{ "status": "online", "service": "Backend" }
```

---

### `POST /password`
Create a new account or log in with an existing password. Used by the Upload section.

- If the password matches an existing user → returns `200` and sets session cookie.
- If the password is new and passes validation → creates account, returns `201` and sets session cookie.
- If the password is new but fails validation → returns `400` with an error message.

Form field: `password`

---

### `POST /password/login`
Login-only endpoint. Returns `400` if the password does not match any existing account. Used by the View Files section to prevent accidental account creation.

Form field: `password`

---

### `POST /logout`
Deletes the server-side session record and clears the `cfsa_session` cookie.

---

### `POST /api/upload`
Upload one or more files to S3. Requires a valid `cfsa_session` cookie.

- Filenames are sanitized with `secure_filename`, so the stored key always
  stays under `{userid}/` and cannot escape the user's folder.
- Only supported extensions are accepted (images, PDF, `.doc`/`.docx`, common
  video types, `.txt`/`.csv`); anything else is rejected with `400`.
- A per-request size limit (`MAX_UPLOAD_MB`) is enforced; oversized requests
  get `413`.
- `ContentType` is preserved from the uploaded file.

Form field: `file` (supports multiple)

---

### `POST /api/files`
List all files for the authenticated user. Requires a valid `cfsa_session` cookie.

Returns for each file:
- `name` — filename
- `size` — formatted size in KB
- `type` — one of `image`, `pdf`, `document`, `video`, `text`, `other`
- `view_url` — presigned URL with `inline` content-disposition (1-hour expiry)
- `download_url` — presigned URL with `attachment` content-disposition (1-hour expiry)

## Session Security

- Tokens are generated with `secrets.token_urlsafe(32)` and only stored as SHA-256 hashes in the database.
- Cookies are `HttpOnly`, `SameSite=Lax`, with a 1-hour `max_age`. `Secure` is set when `COOKIE_SECURE=true`.
- Expired sessions are cleaned up automatically on each authenticated request.

## Tests

```bash
pip install -r requirements-dev.txt
# point at a reachable MySQL:
export MYSQL_HOST=127.0.0.1 MYSQL_USER=root MYSQL_PASSWORD=root MYSQL_DB=cfsa_test MYSQL_PORT=3306
pytest
```

`tests/` covers authentication, session expiry, logout, unauthorized access,
upload validation, presigned URL generation, and file ownership isolation. S3
is mocked with `moto`, so the tests do not touch real AWS.
