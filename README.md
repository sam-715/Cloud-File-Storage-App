# Cloud-File-Storage-App
A simple system where users can upload files that are stored in cloud storage.

# Project Goals:
- Have an S3 bucket.
- Be able to upload files from your web app.
- Files will be stored in the cloud.
- Users will be able to view previously uploaded files.

The goal is for the web app to be a bridge between users and cloud storage.

# Architecture:
```
User Browser
     ↓
Frontend Website
     ↓
Backend (Python server)
     ↓
AWS SDK
     ↓
S3 Bucket (cloud storage)
```

# Project Setup

## Folder structure

```
Cloud-File-Storage-App/
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── README.md
├── frontend/
│   ├── index.html
│   └── README.md
└── README.md
```

## 1. Run backend (Python)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Backend runs at `http://localhost:5000`.

## 2. Run frontend (HTML)

In a separate terminal:

```bash
cd frontend
python3 -m http.server 5500
```

Then open `http://localhost:5500` in your browser.

The frontend is already set to call backend endpoints at `http://localhost:5000`.

## Next coding steps

- Replace sample file list with real S3 `list_objects_v2` logic.
- Implement real upload handling and send files to S3.
- Add environment variables for AWS keys, region, and bucket name.
