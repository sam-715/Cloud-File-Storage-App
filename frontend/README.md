# Frontend (HTML / CSS / JavaScript)

Single-page application built with plain HTML, CSS, and vanilla JavaScript. Uses Bootstrap 5 for layout and components.

## Files

| File | Purpose |
|------|---------|
| `index.html` | Page structure and Bootstrap markup |
| `script.js` | All application logic (auth, upload, file listing) |
| `styles.css` | Custom styles on top of Bootstrap |

## Quick Start

```bash
cd frontend
python -m http.server 5500
```

Open `http://localhost:5500` in your browser. The backend must be running at `http://localhost:5000`.

## Runtime Config

The frontend can use a runtime backend base URL from `config.js`:

```js
window.__BACKEND_BASE_URL__ = "";
```

- Leave it empty (`""`) when frontend and backend are served from the same domain.
- Set it to a full URL (for example `https://api.example.com`) when backend is hosted on a separate domain.

## How It Works

### Authentication
- The **Upload Files** section accepts a password that either creates a new account or logs in to an existing one (`POST /password`).
- The **View Your Files** section uses a login-only flow (`POST /password/login`) so it never creates accidental accounts.
- On success, the backend sets an `HttpOnly` session cookie (`cfsa_session`). All subsequent requests use `credentials: "include"` so the cookie is sent automatically.
- A **Logout** button clears the session on both the server and the browser.

### Upload
- File input and upload button are disabled until the user authenticates.
- Files are sent via `XMLHttpRequest` so the upload progress bar can be updated in real time.
- An `isUploading` flag prevents duplicate submissions — the button is disabled immediately on submit and re-enabled only after the server responds or the request errors.
- On success, the file input is cleared so the same files cannot be re-submitted.

### File Browser
- After authenticating in the View section, all files for the user are fetched from `/api/files`.
- Each file is rendered as a Bootstrap card showing the filename, size, and a type badge.
- **View** — opens the file inline in a new tab using a presigned S3 URL. Images, PDFs, and videos render natively in the browser. `.doc`/`.docx` files are routed through Microsoft Office Web Viewer.
- **Download** — triggers a forced download using a separate presigned URL with `attachment` content-disposition.

## Dependencies

Loaded from CDN — no build step required.

- [Bootstrap 5.3.8](https://getbootstrap.com/)
