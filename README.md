# Sookshma Dharshini AI

Sookshma Dharshini AI is a prototype elderly fall monitoring application. It combines a React dashboard, a FastAPI service with SQLite persistence, and an optional isolated Python inference worker that integrates with an external GuardianEye checkout and its local model checkpoints.

## What works today

- Authentication, settings, analysis history, alerts, and dashboard summaries are served by FastAPI and persisted in SQLite.
- Uploaded videos are decoded with OpenCV for metadata and representative previews. When the GuardianEye runtime is configured and its models load, the original upload is also analyzed by local GuardianEye inference.
- Live browser camera frames are sent to an authenticated local API session and then to the GuardianEye worker. Pose, temporal score, event state, and active fusion branches are returned when inference is ready.
- The scenario prediction endpoint and the four preloaded illustrated video entries are **mock demonstrations**. They do not run AI inference; their labels are selected by the scenario and their confidence values are fixed.
- Hospital notification is an integration boundary only. This repository does not contact a hospital or emergency service.

AI scores are prototype outputs, not clinical probabilities or validated medical decisions. Do not use this application as the sole means of protecting a person.

## Architecture and data flow

```text
React + Vite browser
  ├─ login, settings, history and mock scenario requests ──> FastAPI
  ├─ selected video upload ────────────────────────────────> FastAPI/OpenCV + GuardianEye worker
  └─ camera JPEG frames ───────────────────────────────────> FastAPI session ──> GuardianEye worker
                                                               ├─ YOLO pose
                                                               ├─ pose Skeleton GRU
                                                               ├─ optional CNN-LSTM video branch
                                                               └─ configured score fusion and temporal verification
FastAPI ──> SQLite users, settings, analysis history and alerts
```

The worker is a separate loopback-only process. FastAPI starts it when available and supplies a per-process authentication token. Its temporal buffers are session-scoped. Video uploads and camera frames are not retained as permanent media; upload previews and temporary files are removed after processing. Analysis metadata and event records remain in SQLite.

## Technology

- Frontend: React 19, React Router, Vite, Axios, Recharts, and oxlint.
- API and persistence: Python, FastAPI, SQLAlchemy, SQLite, OpenCV, PyJWT, and Argon2 password hashing through `pwdlib`.
- AI runtime: Python, PyTorch, Ultralytics YOLO pose, OpenCV, NumPy, and GuardianEye inference modules.

## Repository layout

```text
frontend/       React and Vite dashboard
backend/        FastAPI API, SQLite models, services, and tests
ai_runtime/     Isolated GuardianEye worker entry point and runtime tests
experiments/    Phase 5.7–5.9 evaluation reports, scripts, and results
```

## Frontend setup

Use Node.js compatible with the installed Vite version. From `frontend/`:

```powershell
npm ci
Copy-Item .env.example .env
npm run dev
```

The development server is normally available at `http://localhost:5173`. `VITE_API_URL` selects the API base URL. Useful checks are `npm run lint` and `npm run build`.

## Backend setup

Use Python 3.10 or newer. From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

On macOS or Linux, activate `.venv/bin/activate`. The API listens on `http://127.0.0.1:8000`; interactive API documentation is at `/docs`. For production, set `SDAI_ENV=production`, configure a unique `SDAI_JWT_SECRET` of at least 32 characters and secure bootstrap credentials, and serve behind a correctly configured TLS proxy. The checked-in development bootstrap values are for local demonstration only.

## Database

SQLite is created automatically at `backend/data/sookshma_dharshini.db` by default. `SDAI_DATABASE_PATH` can select another relative or absolute path. Tables cover users, hospitals, alerts, analysis history, and user settings. Startup creates missing tables and applies a backward-compatible addition for `analysis_history.processing_details`; it does not drop tables. Database files and SQLite sidecars are ignored by Git. Back up the database using an SQLite-consistent backup method before upgrades or maintenance.

## GuardianEye AI runtime

Actual inference requires an independently available GuardianEye source checkout and compatible local artifacts. They are intentionally not vendored here. The integration expects GuardianEye's `services.inference` modules and the configured checkpoints, including the YOLO pose model (reported evaluation artifact: `yolo11n-pose.pt`), pose GRU (`pose_skeleton_gru.pt`), video CNN-LSTM (`video_cnn_lstm.pt`), and optional fitted fusion metadata (`fusion_meta.json`). Use checkpoint versions compatible with the GuardianEye inference code and the experiment reports; the repository does not download them or verify arbitrary checkpoint compatibility.

1. Create `ai_runtime/.venv` using the same Python version supported by the GuardianEye checkout.
2. Install a compatible CPU PyTorch/torchvision pair using the official PyTorch instructions for your platform, then install `ai_runtime/requirements.txt`. The listed pins describe the evaluated environment; availability can vary by Python/platform.
3. Set `SDAI_GUARDIANEYE_ROOT` in `backend/.env` to the local GuardianEye checkout.
4. Create the ignored `ai_runtime/guardianeye.local.yaml` from the applicable GuardianEye inference configuration. Set explicit local checkpoint paths and disable automatic pose-model downloads (`fallback_model_name: null`). Do not commit this file or checkpoint data.
5. Start the backend. The worker reports unavailable if its environment, GuardianEye source, config, or required checkpoints cannot be loaded. `/api/monitoring/status` requires authentication and reports worker readiness.

`ai_runtime/worker.py` imports GuardianEye code at process startup and loads its configured models once. If GuardianEye is absent, scenario predictions still work as mock demonstrations, while actual video/live inference reports unavailable or uncertain; it does not silently substitute mock output for an uploaded video.

## Environment configuration

Copy the example files and edit only local copies:

- `backend/.env.example`: environment mode, SQLite location, JWT and bootstrap settings, upload/frame limits, and optional `SDAI_GUARDIANEYE_ROOT`.
- `frontend/.env.example`: API URL and live frame interval.

Keep real `.env` files, GuardianEye local YAML, checkpoints, virtual environments, dependencies, build output, caches, logs, temporary processing files, and local databases out of version control. Never put real passwords, signing keys, or tokens in an example file.

## API overview

All application routes are under `/api`. Except for login and health, routes require a bearer JWT.

| Route | Purpose |
| --- | --- |
| `GET /health` | API process health |
| `POST /auth/login`, `GET /auth/me` | Sign in and identify the current user |
| `GET /analysis/history`, `GET /analysis/summary` | Persisted analysis records and dashboard totals |
| `POST /analysis/predict` | Explicitly mock scenario prediction |
| `POST /analysis/upload` | Validate/decode an upload, then request local GuardianEye inference |
| `GET /monitoring/status` | Worker readiness |
| `POST /monitoring/sessions`, `POST /monitoring/frame`, `DELETE /monitoring/sessions/{id}` | Authenticated live inference lifecycle |
| `GET /alerts` | User alert history and filters; `confirmed_only=true` restricts the feed to completed GuardianEye upload/live falls |
| `GET /settings`, `PUT /settings` | User detection and history settings |

The complete request and response schemas are available from FastAPI's `/docs` endpoint.

## Security and privacy

Use TLS outside local development, unique production credentials and JWT signing secrets, network access controls, protected backups, and reviewed camera/video access policies. JWTs are stored by the browser in local storage, so protect the frontend origin from script injection and use a trusted device. The worker binds to loopback and uses an ephemeral shared secret; it is not designed to be exposed on a network. Uploaded video is temporarily stored for processing and removed afterward, but filenames and analysis metadata can be recorded. Configure upload size limits and filesystem permissions for the deployment environment.

## Known limitations

- This is a prototype, not a clinically validated or safety-certified system.
- Mock scenarios are not model inference. Four preloaded videos are illustrations and do not correspond to media files.
- Live and upload AI inference depends on separately supplied GuardianEye code/config/checkpoints and compatible dependencies. None of those external resources are included in this repository.
- Browser camera availability, video codec support, CPU throughput, and frame cadence vary by device. Poor cadence can reset temporal scoring; the UI reports unavailable/insufficient data instead of claiming a result.
- Hospital integration is not implemented. Authentication and account management are intentionally small local-app flows and need deployment-specific review before wider use.
- SQLite is suited to local/prototype use; concurrent production deployment, retention policy, migrations, monitoring, and backup operations need further engineering.
