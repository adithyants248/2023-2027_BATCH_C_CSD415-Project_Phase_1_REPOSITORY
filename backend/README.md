# Sookshma Dharshini AI API

FastAPI backend with SQLite persistence. The database is created automatically at `backend/data/sookshma_dharshini.db` on startup. SQLite files are ignored by Git.

## Local setup (PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

For local development, the default bootstrap user remains `admin` / `demo123`. It is created only when the matching development bootstrap configuration is active. For a deployment, set `SDAI_ENV=production`, provide a unique `SDAI_JWT_SECRET` of at least 32 characters, and provide a secure bootstrap username/password through environment variables before first startup. Do not use the development credentials in production.

Run the API from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Persistence and authentication

SQLAlchemy creates these tables at startup:

- `users` — unique usernames, Argon2 password hashes, role, active flag, and nullable hospital reference.
- `hospitals` — unique hospital names.
- `alerts` — user and nullable hospital references, event/detection status, confidence, UTC timestamp, source, and alert status.
- `analysis_history` — user and nullable hospital references, source, analysis type, mock result, confidence, processing state, model label, and UTC timestamp.
- `user_settings` — one JSON settings row per user and category (`general`, `camera`, `detection`, `alerts`, `history`, `profile`, `hospital`). The existing `/api/settings` contract still reads and writes the four detection/alert/history values used by the current UI.

Passwords use Argon2 through `pwdlib`. Login returns a signed JWT bearer token with an expiry. The API reloads the user from SQLite for protected requests. If no JWT secret is configured in development, a temporary random secret is generated for that process and a warning is logged; configure `SDAI_JWT_SECRET` in `.env` to keep sessions valid across restarts. Production refuses to start without an explicit secret.

`create_all` initializes missing tables. Phase 3 adds nullable `analysis_history.processing_details` with a backward-compatible `ALTER TABLE` at startup when it is missing; existing records remain intact. No table is dropped or recreated.

## API behavior

- `POST /api/auth/login`, `GET /api/auth/me`
- `GET /api/alerts` supports optional `event_type`, `start`, `end`, and `limit` query parameters. `confirmed_only=true` returns only completed GuardianEye fall analyses from uploaded-video or live-camera flows, excluding mock demo falls.
- `POST /api/analysis/predict` persists an explicitly mock scenario result.
- `POST /api/analysis/upload` accepts MP4, AVI, MOV, WebM, and MKV files (subject to the local OpenCV codecs), validates and temporarily saves the stream, extracts sampled frames and metadata, returns a small set of JPEG previews, stores processing metadata with history, then removes the uploaded video and extracted frame files. Its prediction remains mock and never uses the filename to infer a fall.
- `POST /api/monitoring/frame` requires the existing JWT bearer token and accepts one raw `image/jpeg` request body. It validates JPEG framing, dimensions, and byte size, then returns `{ "status": "accepted", "size_bytes": ..., "received_at": ... }`. Frames are decoded in memory and not stored; this endpoint does not run fall detection or create database records.
- `GET /api/analysis/history` returns the authenticated user’s previous analysis records with pagination.
- `GET /api/analysis/summary` returns dashboard totals from persisted analysis history and accepts a `start`/`end` interval for local-day counts.
- `GET /api/settings`, `PUT /api/settings`
- `GET /api/health`

OpenCV processing is isolated in `app/services/video_processing.py`, separate from the mock predictor in `app/services/predictor.py`. Configure `SDAI_MAX_VIDEO_UPLOAD_BYTES` (default 100 MiB), `SDAI_VIDEO_SAMPLE_INTERVAL` (default 30 decoded frames), and `SDAI_VIDEO_MAX_EXTRACTED_FRAMES` (default 8). Temporary uploads and frame previews live under `backend/data/videos` and `backend/data/processing` and are cleaned after requests. Set a processing directory outside a synchronized or publicly served location if local policy requires it.

No actual demonstration video files were present in the repository. The current illustrated demo entries are mock prediction scenarios, not media files and do not go through OpenCV. Put real, licensed demo videos in a future managed demo directory and expose them through an authenticated allowlisted route before adding them to the UI. No trained model or hospital integration is active; `app/services/hospital.py` remains an integration protocol only.

The live camera page captures browser canvas JPEGs up to 640 pixels on the longest edge and sends one authenticated frame at a time, targeting the GuardianEye GRU's approximately 16 FPS cadence (62.5 ms interval). Set `VITE_LIVE_FRAME_INTERVAL_MS` in `frontend/.env` to change the interval; slower settings can cause the temporal window to reset and suppress GRU scores. The backend defaults to a 2 MiB frame limit and 4096 pixel dimension limit via `SDAI_MAX_CAMERA_FRAME_BYTES` and `SDAI_MAX_CAMERA_FRAME_DIMENSION`.
