# Cloud File Storage App

A full-stack web application that lets users securely upload and manage files stored in AWS S3. Each user is identified by a password, and all files are isolated to their own private folder in the cloud.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, JavaScript (Vanilla), Bootstrap 5 |
| Backend | Python 3, Flask |
| Database | MySQL |
| Cloud Storage | AWS S3 (boto3) |
| Auth | Session cookies (HttpOnly, SHA-256 hashed tokens) |

## Features

- **Password-based accounts** — users create a password on first use; returning users authenticate with the same password to access their files
- **Secure session management** — sessions use `HttpOnly` cookies with SHA-256 hashed tokens stored in MySQL; no credentials exposed to JavaScript
- **File upload** — multi-file upload via XHR with a real-time progress bar; upload button is locked during an in-flight request to prevent duplicate submissions
- **File browser** — lists all files belonging to the authenticated user with file size, type badge, and preview/download actions
- **Inline file preview** — images, PDFs, and videos open directly in the browser via S3 presigned URLs with `inline` content-disposition
- **Office document viewer** — `.doc` and `.docx` files open through Microsoft Office Web Viewer
- **Download** — all file types support a direct forced download via a separate presigned URL with `attachment` content-disposition
- **Logout** — invalidates the server-side session and clears the session cookie
- **Server health indicator** — live status check displayed at the top of the page

## Architecture

```
User Browser
     │
     │  HTTP (fetch / XHR with credentials)
     ▼
Frontend  (HTML / CSS / JS — served on :5500)
     │
     │  REST API calls
     ▼
Flask Backend  (:5000)
     ├── MySQL  (users & sessions)
     └── AWS S3 (file storage via boto3)
```

## Project Structure

```
Cloud-File-Storage-App/
├── backend/
│   ├── app.py            # Flask REST API
│   ├── requirements.txt
│   └── README.md
├── frontend/
│   ├── index.html        # Page markup
│   ├── script.js         # All app logic
│   ├── styles.css        # Custom styles
│   └── README.md
└── README.md
```

## Setup

### Prerequisites

- Python 3.10+
- MySQL database
- AWS account with an S3 bucket and IAM credentials configured (via `~/.aws/credentials` or environment variables)

### AWS Secrets Manager variables

Set these environment variables for the backend:

```
AWS_REGION=us-east-2
AWS_APP_CONFIG_SECRET_NAME=cfsa/dev
```

Supported secret layouts:

1. One JSON secret (`cfsa/dev`) containing all DB keys:

```
{
     "MYSQL_HOST": "...",
     "MYSQL_USER": "...",
     "MYSQL_PASSWORD": "...",
     "MYSQL_DB": "...",
     "MYSQL_PORT": "3306"
}
```

2. Individual secrets per key (fallback):

```
cfsa/dev/MYSQL_HOST
cfsa/dev/MYSQL_USER
cfsa/dev/MYSQL_PASSWORD
cfsa/dev/MYSQL_DB
cfsa/dev/MYSQL_PORT
```

Optional: override per-key secret IDs with `MYSQL_HOST_SECRET_ID`, `MYSQL_USER_SECRET_ID`, etc.

AWS credentials are read from the standard boto3 credential chain (environment variables, `~/.aws/credentials`, or IAM role).

### 1. Run the backend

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

Backend starts at `http://localhost:5000`. MySQL tables are created automatically on first run.

### 2. Run the frontend

In a separate terminal:

```bash
cd frontend
python -m http.server 5500
```

Open `http://localhost:5500` in your browser.

## ECS Deployment (Fargate)

Use the templates in the `ecs/` folder to deploy this app on ECS:

- `ecs/backend-task-definition.json`
- `ecs/frontend-task-definition.json`
- `ecs/backend-task-role-policy.json`

### Important ECS notes

- Use an ECS task role for the backend (do not inject `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` into containers).
- Keep database credentials in AWS Secrets Manager. The backend loads them at startup using:
     - `AWS_REGION`
     - `AWS_APP_CONFIG_SECRET_NAME` (default: `cfsa/dev`)
- For production cookies across HTTPS, set:
     - `SESSION_COOKIE_SECURE=true`
     - `SESSION_COOKIE_SAMESITE=None`
- Set `CORS_ALLOWED_ORIGINS` to your frontend URL(s), comma-separated.

### Networking recommendation

Deploy frontend and backend behind an Application Load Balancer and use path-based routing on one domain (for example, `/` to frontend and `/api` + auth routes to backend). This avoids cross-site cookie issues.

### About docker-compose.yml

`docker-compose.yml` in this repo is for local development/testing. ECS deployment should be done with ECS task definitions/services (or AWS Copilot/CDK/Terraform), not by relying on Docker Compose secrets semantics.

## API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/password` | Create account or log in (Upload section) |
| `POST` | `/password/login` | Log in only — returns 400 if password not found (View Files section) |
| `POST` | `/logout` | Invalidates session and clears cookie |
| `POST` | `/api/upload` | Upload one or more files to S3 (requires active session) |
| `POST` | `/api/files` | List all files for the authenticated user (requires active session) |

## Security Notes

- Session tokens are generated with `secrets.token_urlsafe(32)` and stored as SHA-256 hashes in MySQL — the raw token only ever exists in the cookie
- Cookies are set with `HttpOnly=True` and `SameSite=Lax` to mitigate XSS and CSRF risks
- Passwords are hashed with Werkzeug's `generate_password_hash` (PBKDF2 + salt)
- CORS is restricted to `localhost:5500` / `127.0.0.1:5500` with `supports_credentials=True`
- Presigned S3 URLs expire after 1 hour
