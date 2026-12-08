# Cloud File Storage App (CloudVault)

A full-stack web app for uploading and managing files in AWS S3. Each user is identified by a password, and their files are kept in a private per-user folder in the bucket.

## Project background

I built this as a personal learning project to get hands-on with cloud application development: AWS S3, Python, Flask, MySQL, authentication, session handling, and wiring a frontend to a REST API. It started as a way to understand how the pieces fit together end to end, not as a production service. Some of my early design decisions (see [Known limitations](#known-limitations)) reflect that learning process, and I've kept them rather than quietly swapping them out, because they're part of how the project actually grew.

> **This is a learning prototype.** It is not hardened for production and should not be used to store real, private, or sensitive files.

I later added a local demo environment, an automated test suite, a dependency audit, and these docs to make the project easier to run and review. I used an AI assistant to help with that later round of documentation, testing, and security hardening; the original application design and implementation are my own.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, JavaScript (Vanilla), Bootstrap 5 |
| Backend | Python 3, Flask |
| Database | MySQL |
| Cloud Storage | AWS S3 (boto3) |
| Auth | Session cookies (HttpOnly, SHA-256 hashed tokens) |
| Local demo | Docker Compose + LocalStack (S3), no AWS account needed |

## Features

- **Password-based accounts** — users create a password on first use; returning users enter the same password to reach their files
- **Secure session management** — sessions use `HttpOnly` cookies with SHA-256 hashed tokens stored in MySQL; the raw token never leaves the cookie
- **File upload** — multi-file upload via XHR with a real-time progress bar; the upload button locks during an in-flight request to prevent duplicate submissions
- **Upload validation** — filenames are sanitized, file types are restricted to a supported list, and a per-request size limit is enforced
- **File browser** — lists the authenticated user's files with size, type badge, and preview/download actions
- **Inline file preview** — images, PDFs, and videos open in the browser via S3 presigned URLs with `inline` content-disposition
- **Office document viewer** — `.doc` / `.docx` open through the Microsoft Office Web Viewer
- **Download** — a separate presigned URL with `attachment` content-disposition forces a download
- **Logout** — invalidates the server-side session and clears the cookie
- **Server health indicator** — live status check at the top of the page

## Architecture

```mermaid
flowchart TD
    Browser["User Browser<br/>(HTML / CSS / JS, served on :5500)"]
    Backend["Flask Backend (:5000)<br/>auth, sessions, file API"]
    DB[("MySQL<br/>users & sessions")]
    S3[("AWS S3 / LocalStack<br/>file storage")]

    Browser -->|"fetch / XHR with credentials"| Backend
    Backend --> DB
    Backend -->|"boto3"| S3
    Browser -.->|"presigned view / download URLs"| S3
```

In the real-AWS setup the backend talks to Amazon S3. In the local demo it talks to LocalStack instead, with no code changes — only environment variables differ.

## Screenshots

These are from the local LocalStack demo.

**Home page** — the landing view with the live backend status indicator.

![CloudVault home page](docs/screenshots/cfsa-homepage.png)

**Creating a password and uploading** — after a valid password is entered, the file input unlocks and uploads report success.

![Uploading files after creating a password](docs/screenshots/cfsa-upload.png)

**Viewing your files** — entering the same password lists the files in that user's private folder, each with a size, type badge, and View/Download actions.

![File browser listing an uploaded file](docs/screenshots/cfsa-view-file.png)

**Opening a file** — View File opens the file in the browser through a presigned S3 URL.

![Previewing a file through a presigned URL](docs/screenshots/csfa-preview.png)

## Project Structure

```
Cloud-File-Storage-App/
├── backend/
│   ├── app.py                  # Flask REST API
│   ├── requirements.txt
│   ├── requirements-dev.txt    # test/dev extras
│   ├── pytest.ini
│   ├── tests/                  # pytest suite
│   └── README.md
├── frontend/
│   ├── index.html              # Page markup
│   ├── script.js               # App logic
│   ├── styles.css              # Custom styles
│   └── README.md
├── localstack/
│   └── init-s3.sh              # creates the demo bucket on startup
├── docker-compose.yml          # base stack (real AWS)
├── docker-compose.localstack.yml  # local demo overlay (LocalStack)
├── .env.example                # safe template; copy to .env
└── README.md
```

## Setup

### Option A — Local demo with LocalStack (no AWS account)

This is the easiest way to try the app. It uses [LocalStack](https://localstack.cloud/) Community edition to emulate S3 locally. No AWS account, no credentials, and no paid LocalStack plan are required.

**Prerequisites:** Docker Desktop (with Docker Compose v2).

```bash
# 1. Create your local env file from the template
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env

# 2. Start everything (backend, frontend, MySQL, LocalStack)
docker compose -f docker-compose.yml -f docker-compose.localstack.yml up --build
```

Then open **http://localhost:5500**.

The demo uses isolated local credentials and forces the S3 endpoint to LocalStack, so it **cannot** reach a real AWS bucket. The demo bucket is created automatically on startup.

**Ports the demo exposes on your machine:**

| Service | Host port | Notes |
|---------|-----------|-------|
| Frontend | `5500` | open this in the browser |
| Backend API | `5000` | — |
| LocalStack (S3) | `4566` | used for presigned-URL previews/downloads |
| MySQL | *(not published)* | reached only inside the Docker network; not exposed to the host |

The demo database runs in its own volume, `cloud-file-storage-app_mysql_demo_data`, which is separate from any volume a real-AWS run would use.

**Stop the demo** (keeps the demo database):

```bash
docker compose -f docker-compose.yml -f docker-compose.localstack.yml stop
```

**Start it again later:**

```bash
docker compose -f docker-compose.yml -f docker-compose.localstack.yml up -d
```

**Reset the demo** (removes demo containers and the demo database only). To avoid
touching any other volume, remove the named demo volume explicitly:

```bash
docker compose -f docker-compose.yml -f docker-compose.localstack.yml down
docker volume rm cloud-file-storage-app_mysql_demo_data
```

### Option B — Real AWS S3

**Prerequisites:** Python 3.10+, a MySQL database, and an AWS account with an S3 bucket plus credentials (via `~/.aws/credentials`, environment variables, or an IAM role).

1. Copy `.env.example` to `.env` and set your MySQL values, your `S3_BUCKET_NAME`, and `AWS_DEFAULT_REGION`. Leave `AWS_ENDPOINT_URL` and `AWS_PUBLIC_ENDPOINT_URL` **unset** so the app uses real AWS.
2. Run the backend:

   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate       # Windows
   source .venv/bin/activate      # macOS / Linux
   pip install -r requirements.txt
   python app.py
   ```

   The backend starts at `http://localhost:5000` and creates its MySQL tables on first run.
3. In another terminal, serve the frontend:

   ```bash
   cd frontend
   python -m http.server 5500
   ```

   Open `http://localhost:5500`.

## Configuration

All configuration is read from environment variables (see `.env.example`):

| Variable | Purpose | Default |
|----------|---------|---------|
| `MYSQL_HOST` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DB` / `MYSQL_PORT` | MySQL connection | — |
| `S3_BUCKET_NAME` | S3 bucket for files | `aws-cfsa` |
| `AWS_DEFAULT_REGION` | AWS region | `us-east-1` |
| `AWS_ENDPOINT_URL` | S3 endpoint override (set for LocalStack; unset for real AWS) | unset |
| `AWS_PUBLIC_ENDPOINT_URL` | Browser-facing host used to sign presigned URLs | unset |
| `FLASK_DEBUG` | Enable Flask debugger (keep off outside local dev) | `false` |
| `COOKIE_SECURE` | Mark the session cookie `Secure` (needs HTTPS) | `false` |
| `CORS_ORIGINS` | Comma-separated allowed origins | `http://localhost:5500,http://127.0.0.1:5500` |
| `MAX_UPLOAD_MB` | Max upload size per request | `25` |

## Running the tests

The test suite covers authentication, session expiry, logout, unauthorized access, upload validation, presigned URLs, and file ownership isolation. S3 is mocked with `moto`; the tests need a reachable MySQL.

```bash
cd backend
pip install -r requirements-dev.txt
# point these at any disposable MySQL (e.g. a local container)
export MYSQL_HOST=127.0.0.1 MYSQL_USER=root MYSQL_PASSWORD=root MYSQL_DB=cfsa_test MYSQL_PORT=3306
pytest
```

GitHub Actions runs the same tests (with a MySQL service) plus a `pip-audit` dependency scan on every push and pull request to `main`.

## API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/password` | Create account or log in (Upload section) |
| `POST` | `/password/login` | Log in only — returns 400 if the password isn't found (View Files section) |
| `POST` | `/logout` | Invalidate session and clear cookie |
| `POST` | `/api/upload` | Upload one or more files to S3 (requires an active session) |
| `POST` | `/api/files` | List the authenticated user's files (requires an active session) |

## Security Notes

- Session tokens are generated with `secrets.token_urlsafe(32)` and stored only as SHA-256 hashes in MySQL — the raw token exists only in the cookie
- Cookies are `HttpOnly` and `SameSite=Lax`; `Secure` is configurable via `COOKIE_SECURE`
- Passwords are hashed with Werkzeug's `generate_password_hash` (PBKDF2 + salt)
- Uploaded filenames are sanitized with `secure_filename`, so an object key always stays inside the user's own folder
- CORS is restricted to the configured origins with `supports_credentials=True`
- Presigned S3 URLs expire after 1 hour

## Known limitations

These are deliberate trade-offs from a learning project, kept and documented rather than hidden:

- **A password *is* the account.** There are no usernames. If two people pick the same password, they share an account and see each other's files. This also means a forgotten password cannot be recovered.
- **Login scans every user.** To find a matching account, the backend checks the submitted password against every stored hash. That is `O(number of users)` password-hash comparisons per login and does not scale.
- **No CSRF tokens.** State-changing requests rely on the `SameSite=Lax` cookie attribute rather than per-request CSRF tokens.
- **No rate limiting** on login or upload.
- **Prototype storage model.** Files are not encrypted at rest beyond S3's defaults, and there is no virus/malware scanning on upload.

## How a future version could improve this

- **Real usernames + passwords:** add a `username` column, look the user up by username, then verify the password hash for that one row. This removes the password-as-identity problem and the full-table scan in one change.
- **Account recovery** via email, once usernames exist.
- **CSRF protection** with per-session tokens (e.g. Flask-WTF) on state-changing endpoints.
- **Rate limiting** (e.g. Flask-Limiter) on authentication and upload routes.
- **Stricter upload handling:** validate content type by inspecting file bytes, not just the extension, and add server-side antivirus scanning.

## Deployment (ecs branch)

The `ecs` branch contains a separate experiment deploying this app to **AWS ECS** with configuration pulled from **AWS Secrets Manager**, as a way to learn container orchestration and secrets handling on AWS. It's kept as a reference and is not required to run the app locally.
