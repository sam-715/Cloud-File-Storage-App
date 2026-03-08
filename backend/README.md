# Backend (Python)

This folder contains the Python backend service.

## Quick start

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Backend starts on `http://localhost:5000`.

## Endpoints

- `GET /health` - health check
- `GET /api/files` - sample file list (placeholder)
- `POST /api/upload` - sample upload endpoint (placeholder)
