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

Create a `.env` file in this folder:

```
MYSQL_HOST=localhost
MYSQL_USER=your_mysql_user
MYSQL_PASSWORD=your_mysql_password
MYSQL_DB=your_database_name
MYSQL_PORT=3306
```

AWS credentials are loaded from the standard boto3 chain (`~/.aws/credentials`, environment variables, or IAM role).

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

- Files are stored under `{userid}/{filename}` in the S3 bucket.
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
- Cookies are `HttpOnly`, `SameSite=Lax`, with a 1-hour `max_age`.
- Expired sessions are cleaned up automatically on each authenticated request.
