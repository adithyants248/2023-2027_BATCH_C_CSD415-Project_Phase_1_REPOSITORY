---
title: ElderGuard AI
subtitle: Project Implementation Report
date: 1 January 2027
lang: en
---

<div class="title-page">
<h1>ElderGuard AI</h1>
<p class="title-subtitle">Project Implementation Report</p>
<p class="title-description">Source-based account of the elderly fall monitoring prototype implemented in this repository, including its web dashboard, FastAPI service, SQLite persistence, optional GuardianEye inference worker, and Flutter alert companion.</p>
<p><strong>Technology stack</strong><br />React, Vite, FastAPI, Python, SQLAlchemy, SQLite, OpenCV, optional GuardianEye inference modules, Flutter, Dart, and Android</p>
<p class="title-date">1 January 2027</p>
</div>

## Table of Contents

Abstract

1. [Introduction](#introduction)
2. [Project Objectives](#project-objectives)
3. [System Requirements](#system-requirements)
4. [System Architecture](#system-architecture)
5. [Technology Stack](#technology-stack)
6. [Backend Implementation](#backend-implementation)
7. [Frontend Implementation](#frontend-implementation)
8. [Mobile Application Implementation](#mobile-application-implementation)
9. [AI-Based Fall Detection Implementation](#ai-based-fall-detection-implementation)
10. [Database Design](#database-design)
11. [Application Workflow](#application-workflow)
12. [API Documentation](#api-documentation)
13. [Security Implementation](#security-implementation)
14. [Testing and Validation](#testing-and-validation)
15. [Current Implementation Status](#current-implementation-status)
16. [Future Enhancements](#future-enhancements)
17. [Conclusion](#conclusion)
18. [References](#references)

## Abstract

> **Scope and evidence.** This report describes code and configuration present in the repository at the report date. The application is a prototype and is not clinically validated. External GuardianEye code and model checkpoints are not part of the tracked repository. Tests are described as present where test files exist; this report does not claim that they were run during report preparation. Secrets and local credentials are intentionally omitted.

ElderGuard AI is a local prototype for reviewing fall-related events through a browser dashboard and a companion Android application. The repository implements a React and Vite web client, a FastAPI backend, SQLite persistence through SQLAlchemy, and a Flutter app that retrieves confirmed fall alerts. The backend offers bearer-token authentication, user settings, analysis history, alert filtering, video upload handling, and live camera session endpoints.

Two prediction paths must be distinguished. The scenario endpoint is explicitly mock: it maps a caller-selected scenario to a fixed result. Uploaded-video and browser-camera paths can call a separate GuardianEye worker. That integration uses pose estimation, a skeleton-sequence GRU, an optional temporal CNN-LSTM video branch, score fusion, and temporal event logic. The GuardianEye source checkout and model artifacts are external dependencies; their availability and compatibility depend on local setup. If inference is unavailable or evidence is insufficient, upload processing returns an explicit uncertain state rather than substituting the mock result.

The implementation includes test source files and historical experiment artifacts, but this report does not assert that the tests were executed for this review. No accuracy, clinical benefit, or production readiness is claimed.

## 1. Introduction

### 1.1 Background

Falls among older adults can require a timely response. This project explores a software workflow in which video or browser camera frames are processed locally and confirmed events can be reviewed from a dashboard or an Android alert feed. The project is named ElderGuard AI in its mobile interface and report request; parts of the web and backend use the repository's earlier name, Sookshma Dharshini AI.

### 1.2 Problem statement

The implementation addresses the software problem of accepting video or camera input, connecting it to a local inference boundary, recording results, and making selected fall alerts available to authenticated clients. The code does not establish a clinical safety system, unattended emergency response, hospital integration, or validated fall-detection accuracy.

### 1.3 Motivation

The project combines a web operator interface, a backend API, an optional AI process, and a phone-based alert view in one local development repository. This makes it possible to inspect the complete application path while keeping model code and model weights separately provisioned.

### 1.4 Implemented solution

The React client performs sign-in, displays analysis summaries and alerts, submits demonstration scenarios or video uploads, and can capture browser camera frames. FastAPI authenticates requests, processes uploads, maintains monitoring sessions, stores analysis and alert records in SQLite, and communicates with a loopback-only inference worker when the required external runtime is configured. The Flutter client authenticates against the same API and polls for confirmed fall alerts.

## 2. Project Objectives

- Provide a protected browser dashboard for local fall-monitoring workflows.
- Store users, settings, analyses, and alert records in SQLite.
- Keep the demonstration prediction path clearly separate from actual AI inference.
- Support video upload decoding and, when configured, GuardianEye video inference.
- Support authenticated browser-camera frame processing through a live session.
- Expose confirmed fall alerts to a Flutter Android companion with automatic and manual refresh.
- Record implementation limits and avoid presenting model scores as clinical probabilities.

## 3. System Requirements

The repository does not define a complete, benchmarked deployment specification. The following are implementation dependencies and setup needs, not minimum performance guarantees.

| Area | Requirement evidenced by repository | Qualification |
|---|---|---|
| Backend | Python environment; FastAPI, Uvicorn, SQLAlchemy, SQLite, PyJWT, pwdlib, python-dotenv, and OpenCV dependencies | `backend/requirements.txt` declares broad compatible version ranges. |
| Web client | Node.js environment with npm; React 19, Vite, React Router, Axios, Recharts, and lucide-react | `frontend/package.json` supplies dependencies; it does not specify a Node engine version. |
| Android client | Flutter and Dart SDK 3.9 or newer; Android build tools; Android API level 24 or newer per Gradle `minSdk` | `targetSdk` follows the installed Flutter toolchain. |
| AI worker | Separate Python environment, compatible PyTorch/torchvision, Ultralytics, OpenCV, NumPy, external GuardianEye source, local YAML configuration, and configured checkpoints | Runtime availability is conditional. The main repo does not vendor the GuardianEye checkout or checkpoint files. |
| Hardware | A development computer capable of running the selected software and, if AI is configured, its model workloads; an Android phone or emulator for the mobile client | No tested minimum CPU, memory, GPU, or throughput requirement is declared. |
| Network | Browser/phone access to the FastAPI host and port; worker-to-backend communication uses loopback | LAN reachability and firewall configuration are deployment/environment concerns. |

## 4. System Architecture

### 4.1 Overall architecture

The browser and Flutter clients call FastAPI over HTTP. The web client also sends video uploads and camera JPEGs. FastAPI stores application records in SQLite. When configured, FastAPI starts a separate Python worker and communicates with it over loopback HTTP using a per-process token on non-health requests. The worker loads model code and checkpoints from the external GuardianEye setup.

<svg xmlns="http://www.w3.org/2000/svg" width="900" height="300" viewBox="0 0 900 300" role="img" aria-label="ElderGuard AI system architecture">
  <defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#315a82"/></marker></defs>
  <rect width="900" height="300" fill="#f7faff"/>
  <g font-family="Arial,sans-serif" font-size="16" text-anchor="middle" fill="#12304a">
    <rect x="28" y="65" width="190" height="70" rx="12" fill="#e5f1ff" stroke="#5b8fbd"/><text x="123" y="94">React + Vite</text><text x="123" y="117" font-size="13">dashboard / camera</text>
    <rect x="28" y="178" width="190" height="70" rx="12" fill="#eaf7f1" stroke="#64a587"/><text x="123" y="207">Flutter Android</text><text x="123" y="230" font-size="13">confirmed alert feed</text>
    <rect x="325" y="108" width="205" height="90" rx="12" fill="#dcecff" stroke="#477ba9"/><text x="427" y="145">FastAPI</text><text x="427" y="170" font-size="13">auth, routes, services</text>
    <rect x="675" y="50" width="190" height="75" rx="12" fill="#fff2dc" stroke="#b98b42"/><text x="770" y="80">SQLite</text><text x="770" y="104" font-size="13">users / history / alerts</text>
    <rect x="675" y="175" width="190" height="75" rx="12" fill="#f1eaff" stroke="#8a6db0"/><text x="770" y="205">GuardianEye worker</text><text x="770" y="229" font-size="13">optional, loopback only</text>
  </g>
  <g stroke="#315a82" stroke-width="2.4" fill="none" marker-end="url(#a)"><path d="M218 100 H315"/><path d="M218 213 C270 213 270 170 315 170"/><path d="M530 130 C590 125 620 90 665 90"/><path d="M530 175 C590 190 620 210 665 210"/></g>
  <g font-family="Arial,sans-serif" font-size="12" fill="#345"><text x="244" y="91">HTTP / JSON</text><text x="244" y="203">HTTP / bearer JWT</text><text x="565" y="108">SQLAlchemy</text><text x="566" y="203">private HTTP + token</text></g>
</svg>

### 4.2 Component responsibilities

| Component | Responsibility | Boundary or limitation |
|---|---|---|
| React/Vite | Authenticated workspace, analysis and alert views, settings UI, camera capture and request orchestration | Browser JWT is stored in local storage. Camera support depends on browser permission and a secure context policy. |
| FastAPI | Authentication, validation, persistence, summaries, upload orchestration, monitoring session coordination | Runs locally; no production deployment configuration is included. |
| SQLite | Local persistence for account, hospital, setting, analysis, and alert records | No production-grade migration, backup, or multi-instance strategy is included. |
| GuardianEye worker | Local pose/temporal inference and event outputs when external files and compatible dependencies are available | Binds to loopback; one shared YOLO tracker limits concurrent analysis sessions. |
| Flutter Android | Sign-in, secure token storage, confirmed fall alert home/history, periodic and pull-to-refresh synchronization | Polling only; no push notification receiver or QR-based dynamic backend setup is implemented. |

### 4.3 Data communication

The web API client uses `VITE_API_URL`, with a source default of `http://127.0.0.1:8000/api`. The mobile API client uses compile-time `API_BASE_URL`; its source default `http://10.0.2.2:8000/api` is intended for an Android emulator. For a physical phone, the build or run command must provide the computer's reachable LAN URL. No QR-based URL discovery is present.

## 5. Technology Stack

| Layer | Technologies found in source/configuration | Use in this implementation |
|---|---|---|
| Web | React 19, React Router 7, Vite 8, Axios, Recharts, lucide-react | UI, routing, HTTP requests, charts/visual summaries, icons |
| API | Python, FastAPI, Uvicorn, Pydantic | HTTP API, validation, lifecycle and dependency injection |
| Persistence | SQLAlchemy 2, SQLite | ORM models, queries, local data store |
| Authentication | PyJWT, `pwdlib[argon2]` | HS256 access tokens and recommended Argon2 password hashing |
| Video | OpenCV | Upload metadata and representative preview extraction; JPEG decode for camera frames |
| AI runtime | External GuardianEye modules; PyTorch/torchvision, Ultralytics, NumPy, OpenCV listed in runtime setup | Optional pose and video inference integration |
| Mobile | Flutter, Dart, `http`, `flutter_secure_storage`, `intl` | Android UI, API access, encrypted/platform-backed token storage, date formatting |
| Android | Kotlin activity scaffold, Gradle Kotlin DSL | Flutter Android host configuration; manifest Internet permission |
| Tests/tools | Python `unittest`-style tests, Flutter test package, oxlint | Test source and frontend lint tooling exist; actual execution is not asserted here |

## 6. Backend Implementation

### 6.1 Structure

The backend is organized around `backend/app/main.py`, `core/`, `db/`, `models.py`, `repositories.py`, `schemas.py`, `routers/`, and `services/`. The application lifespan creates tables, initializes a bootstrap user/hospital when configured, starts the live monitoring service, and closes it during shutdown.

### 6.2 Authentication and authorization

`POST /api/auth/login` verifies the submitted username and password against the stored hash, then returns an HS256 JWT with subject, username, issued-at, and expiration claims. Protected routes depend on `current_user`, which decodes the bearer token and reloads the active user from SQLite. Invalid or expired tokens return HTTP 401.

Passwords are hashed and verified through `pwdlib`'s recommended password hash configuration (Argon2 dependency). Token duration is configured by `SDAI_JWT_ACCESS_MINUTES`, defaulting to 60 minutes. Development can generate a temporary secret if one is absent; production requires a configured secret with at least 32 characters.

### 6.3 Database access and error handling

SQLAlchemy sessions are provided through a FastAPI dependency and closed after each request. SQLite foreign-key enforcement is enabled at connection time. Startup calls `create_all` and adds the nullable `analysis_history.processing_details` JSON column to older databases if missing. A SQLAlchemy exception handler returns a generic HTTP 503 response and logs the underlying exception.

### 6.4 Video upload and processing

`POST /api/analysis/upload` accepts MP4, AVI, MOV, WebM, or MKV file extensions, streams the upload to a unique temporary path, applies the configured size limit, and rejects empty or undecodable content. OpenCV extracts metadata and a bounded set of representative preview frames. The original video is then sent to the GuardianEye worker if it is available. The uploaded file and extracted temporary JPEGs are removed in `finally` cleanup.

The preview extraction path and inference path are separate: the worker analyzes the original upload on its own temporal sampler. If worker startup or inference fails, the response is `Uncertain` with no model score and does not create a fabricated normal/fall classification. Successful scored outputs are persisted with analysis metadata; non-uncertain fall/normal results can also create alert records according to the `save_history` setting.

### 6.5 Demonstration prediction path

`POST /api/analysis/predict` calls `predict_mock`. It maps a scenario string such as `fall`/`falling` to a fall label and fixed score; other scenario values map to normal. It is a mock demonstration and is not model inference. This endpoint must not be described as an AI model result.

### 6.6 Live monitoring

The browser starts an authenticated monitoring session, captures JPEG frames, and sends one frame at a time to `POST /api/monitoring/frame` with bearer authorization, `X-Monitoring-Session-Id`, and `X-Frame-Timestamp` headers. The API validates MIME type, encoded size, JPEG framing, dimensions, and decodability, then delegates to the live monitoring service and worker. Confirmed temporal events are saved idempotently as live analysis/alert records. A client can stop its session with `DELETE /api/monitoring/sessions/{session_id}`.

The worker reports readiness through `/api/monitoring/status`. A missing runtime or configuration is reported as unavailable. The worker allows only one active camera/model session because the YOLO tracker is shared. No camera frames are intentionally persisted as media; the database stores analysis/event metadata.

### 6.7 Settings

`GET` and `PUT /api/settings` read/write threshold, temporal verification seconds, `alerts_enabled`, and `save_history`. The detection threshold and verification period are passed to live and upload inference. `save_history` controls persistence. The `alerts_enabled` value is stored and returned, but current inference and alert retrieval code does not consult it; it is therefore not an enforced alert suppression control. The General and Detection web tabs expose the same settings; Camera, Profile, and Hospital tabs are informational placeholders.

## 7. Frontend Implementation

### 7.1 Architecture and authentication

`frontend/src/main.jsx` mounts `App` with React Strict Mode. `App.jsx` defines protected routes and a shared layout. `AuthContext.jsx` restores a session with `/auth/me`, stores the access token in browser `localStorage`, and clears it on logout or an authentication-expiry event. The API service adds the bearer token to requests and maps common HTTP failures to user-facing messages.

### 7.2 Pages

| Page | Implemented behavior | Status notes |
|---|---|---|
| Login | Username/password form; calls `/auth/login`; displays API errors | A demo default is shown in the current UI/source; these are development-only credentials and must not be used for deployment. |
| Dashboard | Reads `/analysis/summary` and recent `/alerts`; presents totals, local-day counts, actions, and recent alert rows | Summary data comes from stored analysis history. Quick-action copy accurately identifies mock scenarios. |
| Video Analysis | Offers illustrated mock scenarios and local file selection/upload; displays processing metadata, sampled preview frames, and inference result | Illustrated entries are not actual video files. Demo scenario uses mock prediction; file upload uses the AI upload route. |
| Live Monitoring | Requests browser camera access; JPEG capture/transmission; displays pose, branch, cadence, timing, and event states; stop/reset controls | Requires external AI runtime to process live frames. Scores are prototype outputs. |
| Alert History | Filters alert records by event type/date and displays source/time/confidence | Reads authenticated API results. A UI note describes events as in-memory even though the backend model persists records in SQLite; that note is stale. |
| Settings | Displays detection threshold, verification time, alerts toggle, save-history toggle; informational tabs | `alerts_enabled` is persisted but not enforced by the current backend alert flow. Camera/profile/hospital settings are not implemented as editable integrations. |

### 7.3 Camera request workflow

The live page calls `navigator.mediaDevices.getUserMedia` only after the user starts monitoring. It draws/captures JPEG frames, sends them sequentially, handles retry/error state, and asks the API to stop the session on cleanup/logout. Browser permission, secure-origin, camera availability, and network reachability remain environmental requirements.

## 8. Mobile Application Implementation

### 8.1 Flutter architecture

The Flutter source is under `mobile_app/lib/`: `main.dart` starts `ElderGuardApp`; `app.dart` restores a stored token and chooses splash, login, or authenticated shell; `services/api_service.dart` handles HTTP; `TokenStore` wraps `flutter_secure_storage`; `AlertFeedController` owns data refresh; and Home/History screens present the feed.

### 8.2 Sign-in and token handling

The app posts credentials to `/api/auth/login`, stores the returned bearer token with `flutter_secure_storage`, and checks the stored token with `/api/auth/me` on startup. A 401 clears the token and returns the user to sign-in. Other startup network failures keep the token and let the authenticated screen show an API error when it refreshes.

### 8.3 Alert synchronization and UI

The feed requests `GET /api/alerts?confirmed_only=true&limit=100`, filters `Fall Detected` again on-device, deduplicates by alert ID, and sorts newest first. It refreshes immediately when the shell starts and every 30 seconds thereafter. The Home and History screens support pull-to-refresh and show loading, empty, and error states.

The Home screen shows the latest event's time and whether it came from live monitoring or video analysis. History rows show the event and timestamp; their chevron is decorative and there is no separate alert-detail screen.

### 8.4 Connectivity and Android configuration

The Android main manifest declares `android.permission.INTERNET`. Main manifest cleartext HTTP is disabled, while the debug manifest overrides it to permit cleartext for development. The Flutter client composes its API URL from compile-time `API_BASE_URL`; no runtime QR configuration or persisted editable server address is implemented. The default `10.0.2.2` address is an emulator convenience, not a physical-phone LAN address.

### 8.5 Notification limitation

The mobile app uses authenticated in-app polling. There is no Firebase Cloud Messaging integration, push receiver, background notification handling, or hospital/emergency dispatch implementation. A visible alert appears after the app polls and receives it.

## 9. AI-Based Fall Detection Implementation

### 9.1 Integration boundary and model components

The tracked `ai_runtime/worker.py` imports modules from an external GuardianEye checkout. The repository's local runtime YAML names a YOLO11n pose checkpoint, a skeleton pose GRU checkpoint, a temporal video CNN-LSTM checkpoint, and an optional fusion metadata file. The local file is an environment-specific ignored configuration; model weights and GuardianEye source are not tracked here. The worker code defines integration/orchestration and payload behavior, not the complete neural network implementations or training pipeline.

The worker loads the pose adapter and GRU as required components. It attempts to load the video classifier and records an explicit error if that optional branch cannot load. The configured fusion combines available branch scores using weights or an optional meta-model. Exact trained architectures, training data, checkpoint provenance, and independent accuracy are not verifiable from the tracked project source alone.

### 9.2 Input processing and sequence handling

For live input, FastAPI validates and decodes each JPEG. The worker runs pose inference, generates frame features, updates a session-scoped pose window and sequence scorer, and feeds the optional video classifier. The repository configuration targets 16 sampled frames per second for pose and configures a 16-frame video clip over two seconds with a four-sampled-frame stride. These are configuration values, not guarantees of achieved throughput.

The worker checks monotonically increasing timestamps and cadence. Invalid gaps reset temporal buffers instead of allowing a GRU score to bridge discontinuous evidence. Upload analysis samples the original video, tracks whether a person and valid pose evidence are available, requires a valid temporal segment/score, and can return Uncertain when input evidence is insufficient.

### 9.3 Event decision and persistence

Branch outputs are fused when available and passed through a temporal event engine. A persistent candidate, configured thresholds, release behavior, and cooldown govern event confirmation. Repetition detection can hold a candidate during repetitive motion. A single high score does not by itself create a confirmed fall. On confirmation, the worker returns an event identifier; FastAPI persists the event idempotently and associates it with an analysis record and, when history saving is enabled, an alert record.

### 9.4 AI workflow diagram

<svg xmlns="http://www.w3.org/2000/svg" width="900" height="190" viewBox="0 0 900 190" role="img" aria-label="AI fall detection workflow">
 <defs><marker id="b" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#315a82"/></marker></defs><rect width="900" height="190" fill="#f7faff"/>
 <g font-family="Arial,sans-serif" text-anchor="middle" fill="#12304a"><rect x="15" y="52" width="140" height="76" rx="10" fill="#e5f1ff" stroke="#5b8fbd"/><text x="85" y="83">Video or JPEG</text><text x="85" y="106" font-size="12">validated input</text>
 <rect x="190" y="52" width="145" height="76" rx="10" fill="#e5f1ff" stroke="#5b8fbd"/><text x="262" y="83">YOLO pose</text><text x="262" y="106" font-size="12">person / keypoints</text>
 <rect x="370" y="52" width="145" height="76" rx="10" fill="#f1eaff" stroke="#8a6db0"/><text x="442" y="83">Temporal branches</text><text x="442" y="106" font-size="12">GRU + optional CNN-LSTM</text>
 <rect x="550" y="52" width="145" height="76" rx="10" fill="#fff2dc" stroke="#b98b42"/><text x="622" y="83">Fusion + event logic</text><text x="622" y="106" font-size="12">cadence / persistence</text>
 <rect x="730" y="52" width="155" height="76" rx="10" fill="#eaf7f1" stroke="#64a587"/><text x="807" y="83">Result</text><text x="807" y="106" font-size="12">Fall / Normal / Uncertain</text></g>
 <g stroke="#315a82" stroke-width="2.3" marker-end="url(#b)"><path d="M155 90 H185"/><path d="M335 90 H365"/><path d="M515 90 H545"/><path d="M695 90 H725"/></g>
</svg>

### 9.5 Current AI limitations

- External GuardianEye code and checkpoints must be installed and compatible; repository presence alone does not prove local availability or successful loading.
- The runtime configuration is local and ignored; values can differ between installations.
- The model branches are not trained or defined by this repository, and there is no source-grounded generalization or accuracy result.
- CPU capacity and camera cadence vary. Stale cadence or insufficient person/pose evidence can reset processing or yield Uncertain.
- A shared YOLO tracker allows one active model session at a time; concurrent upload and live inference may conflict.
- Outputs are prototype scores, not clinical probabilities, diagnoses, or a sole safety mechanism.

## 10. Database Design

The ORM models are defined in `backend/app/models.py`. The database defaults to `backend/data/sookshma_dharshini.db` and can be redirected with `SDAI_DATABASE_PATH`. SQLite foreign keys are enabled. Database files are local runtime data and are not included in the report.

| Table | Main fields | Relationships and purpose |
|---|---|---|
| `hospitals` | `id`, unique `name`, `created_at` | One hospital can be referenced by users, alerts, and analysis rows; references are nullable and use `SET NULL` on deletion. |
| `users` | `id`, unique `username`, `password_hash`, `display_name`, `role`, `is_active`, nullable `hospital_id`, `created_at` | Parent of alerts, analysis history, and user settings; dependent rows cascade on user deletion. |
| `alerts` | `id`, `user_id`, nullable `hospital_id`, `event_type`, `detection_status`, `confidence`, `created_at`, nullable `source_reference`, `alert_status` | User-owned event record; checks confidence range and `fall`/`normal` status; indexed by user/time and event. |
| `analysis_history` | `id`, `user_id`, nullable `hospital_id`, `source_filename`, `analysis_type`, `prediction_result`, `confidence`, `processing_status`, `model_name`, nullable JSON `processing_details`, `created_at` | User-owned analysis output with metadata and processing details; checks confidence and processing status. |
| `user_settings` | `id`, `user_id`, `category`, JSON `values_json`, `created_at`, `updated_at` | Per-user setting-category rows; unique `(user_id, category)` and a constrained category set. |

<svg xmlns="http://www.w3.org/2000/svg" width="900" height="330" viewBox="0 0 900 330" role="img" aria-label="SQLite entity relationship diagram">
 <rect width="900" height="330" fill="#f7faff"/><g font-family="Arial,sans-serif" fill="#12304a">
 <g><rect x="35" y="30" width="220" height="120" rx="8" fill="#fff" stroke="#477ba9"/><rect x="35" y="30" width="220" height="30" rx="8" fill="#dcecff" stroke="#477ba9"/><text x="145" y="51" text-anchor="middle" font-weight="bold">hospitals</text><text x="50" y="82" font-size="13">PK id</text><text x="50" y="103" font-size="13">UQ name</text><text x="50" y="124" font-size="13">created_at</text></g>
 <g><rect x="335" y="30" width="235" height="140" rx="8" fill="#fff" stroke="#477ba9"/><rect x="335" y="30" width="235" height="30" rx="8" fill="#dcecff" stroke="#477ba9"/><text x="452" y="51" text-anchor="middle" font-weight="bold">users</text><text x="350" y="82" font-size="13">PK id, UQ username</text><text x="350" y="103" font-size="13">password_hash, role, active</text><text x="350" y="124" font-size="13">FK hospital_id (nullable)</text><text x="350" y="145" font-size="13">display_name, created_at</text></g>
 <g><rect x="660" y="20" width="210" height="130" rx="8" fill="#fff" stroke="#64a587"/><rect x="660" y="20" width="210" height="30" rx="8" fill="#eaf7f1" stroke="#64a587"/><text x="765" y="41" text-anchor="middle" font-weight="bold">alerts</text><text x="675" y="72" font-size="13">PK id, FK user_id</text><text x="675" y="93" font-size="13">event / detection status</text><text x="675" y="114" font-size="13">confidence, source, time</text><text x="675" y="135" font-size="13">alert_status, hospital_id</text></g>
 <g><rect x="335" y="215" width="235" height="100" rx="8" fill="#fff" stroke="#b98b42"/><rect x="335" y="215" width="235" height="30" rx="8" fill="#fff2dc" stroke="#b98b42"/><text x="452" y="236" text-anchor="middle" font-weight="bold">analysis_history</text><text x="350" y="267" font-size="13">PK id, FK user_id</text><text x="350" y="288" font-size="13">result, model, confidence</text><text x="350" y="307" font-size="13">processing_details, source, time</text></g>
 <g><rect x="660" y="200" width="210" height="100" rx="8" fill="#fff" stroke="#8a6db0"/><rect x="660" y="200" width="210" height="30" rx="8" fill="#f1eaff" stroke="#8a6db0"/><text x="765" y="221" text-anchor="middle" font-weight="bold">user_settings</text><text x="675" y="252" font-size="13">PK id, FK user_id</text><text x="675" y="273" font-size="13">category, values_json</text><text x="675" y="292" font-size="13">unique user + category</text></g>
 </g><g stroke="#315a82" stroke-width="2" fill="none"><path d="M255 90 H325"/><path d="M570 78 H650"/><path d="M452 170 V205"/><path d="M570 125 C610 150 625 220 650 240"/><path d="M255 100 C290 160 300 230 325 255"/></g><g font-family="Arial" font-size="11" fill="#345"><text x="277" y="82">1 to many</text><text x="586" y="70">1 to many</text><text x="461" y="194">1 to many</text></g>
</svg>

## 11. Application Workflow

### 11.1 Login

1. The client posts username and password to `/api/auth/login`.
2. The backend verifies the account and issues a signed JWT.
3. The browser stores it in local storage; the Android app stores it through `flutter_secure_storage`.
4. Protected API requests send `Authorization: Bearer <token>`; `/api/auth/me` checks restored sessions.

### 11.2 Video upload and alert generation

1. The browser validates extension, non-empty file, MIME type where available, and 100 MiB client-side size.
2. FastAPI repeats server-side extension, size, and content checks and writes a temporary file.
3. OpenCV decodes metadata and representative preview frames; a separate AI call analyzes the original video if the worker is ready.
4. A scored result is written to analysis history. A fall or normal alert record is added when history saving is enabled. Uncertain/no-score results are not stored as a classification.
5. Temporary uploaded media and extracted previews are removed. The browser dashboard and history query persisted records.

### 11.3 Live monitoring

1. The browser asks for camera permission and requests a backend session.
2. It sends authenticated JPEG frames with session ID and monotonically increasing timestamp.
3. FastAPI validates each frame and delegates it to the worker.
4. Worker pose/sequence/video branches report scores, cadence, and temporal event state.
5. A confirmed event is persisted once per event ID; the browser displays status. The camera is stopped and the backend session is closed when monitoring ends.

### 11.4 Mobile alert synchronization

1. The mobile app validates/restores a JWT.
2. It requests only confirmed alerts (`confirmed_only=true`) from the authenticated alert route.
3. The API query restricts results to completed GuardianEye upload/live fall analyses; the app additionally filters fall type and deduplicates IDs.
4. The latest alert and history list update on immediate startup refresh, 30-second polling, or user pull-to-refresh.

## 12. API Documentation

All routes below are prefixed with `/api`. Unless marked public, routes require a bearer JWT. Query/body constraints shown here are derived from router and Pydantic schema source.

| Method and path | Auth | Request | Response and purpose |
|---|---|---|---|
| `GET /api/health` | Public | None | `{status, environment}`; basic process health. |
| `POST /api/auth/login` | Public | JSON `{username, password}` | Access token, token type, and public user object; invalid credentials return 401. |
| `GET /api/auth/me` | Bearer | None | Current user's `username`, `name`, and `role`. |
| `GET /api/alerts` | Bearer | Optional `event_type` (`Fall Detected` or `Normal Activity`), `start`, `end`, `limit` (1-100, default 100), `confirmed_only` | User's newest alert rows with ID, type, score, time, source, and status. `confirmed_only=true` applies GuardianEye completed upload/live criteria. |
| `POST /api/analysis/predict` | Bearer | JSON `{source?: string, scenario?: string}` | Persisted mock demonstration result; source max 255 and scenario max 32 characters. |
| `POST /api/analysis/upload` | Bearer | Multipart file field `file`; supported extension and configured size limit | AI upload result plus OpenCV metadata and representative frames; result may be Uncertain if inference is unavailable/insufficient. |
| `GET /api/analysis/history` | Bearer | `limit` 1-100 (default 50), `offset` >=0 | Paginated user's analysis rows, including processing metadata. |
| `GET /api/analysis/summary` | Bearer | Optional `start` and `end`; both must be present together and `end > start` | Counts: total, falls, normal, and corresponding interval counts. |
| `GET /api/monitoring/status` | Bearer | None | Worker status and available model/branch information. |
| `POST /api/monitoring/sessions` | Bearer | No body; settings loaded for current user | HTTP 201 and session ID/target rate when the worker can start; worker failures map to service error. |
| `DELETE /api/monitoring/sessions/{session_id}` | Bearer | Session ID path parameter | Stops the user's worker session. |
| `POST /api/monitoring/frame` | Bearer | Raw JPEG body; `Content-Type: image/jpeg`, `X-Monitoring-Session-Id`, `X-Frame-Timestamp` | Live pose/score/event response. Rejects invalid type, size, JPEG, dimensions, session, or timestamp. |
| `GET /api/settings` | Bearer | None | Detection threshold, verification seconds, alerts-enabled flag, and history flag. |
| `PUT /api/settings` | Bearer | JSON containing those four setting fields | Validated and persisted settings; threshold 0.4-0.95 and verification 1-5 seconds. |

### 12.1 Example request shapes

Login JSON:

```json
{
  "username": "<configured-user>",
  "password": "<provided-at-runtime>"
}
```

Mock scenario JSON:

```json
{
  "source": "demo",
  "scenario": "normal"
}
```

Settings JSON:

```json
{
  "threshold": 0.7,
  "verification_seconds": 2.5,
  "alerts_enabled": true,
  "save_history": true
}
```

The live frame body is JPEG bytes, not JSON. The worker request contract is internal to the backend/worker integration and is protected by a process-local token.

## 13. Security Implementation

- Passwords are stored as password hashes using `pwdlib`'s recommended Argon2 configuration, not as plaintext.
- JWT access tokens are signed with HS256 and expire after a configurable lifetime. Production startup requires an explicit sufficiently long secret.
- Protected routes parse bearer tokens, reject expired/invalid tokens, and reload the active user from the database.
- The worker binds to `127.0.0.1`; FastAPI supplies a random token and requires it on non-health worker requests.
- Upload and frame paths enforce file size, extension/type, byte length, JPEG structure, and image dimension bounds.
- Uploaded videos and extracted frame files are removed after processing; live frames are processed in memory rather than stored as media.
- CORS allows only the two local Vite origins configured in `backend/app/main.py`; mobile native HTTP calls do not depend on browser CORS.
- Browser tokens are held in `localStorage`, which is accessible to same-origin JavaScript. The mobile token uses `flutter_secure_storage`.
- Development defaults are not deployment credentials. Local HTTP/cleartext debug support and development bootstrap values are not suitable for production.
- No TLS reverse proxy, production identity provider, hospital API authentication, push notification service, or operational secret manager is configured by this repository.

## 14. Testing and Validation

### 14.1 Test files present

The repository includes backend test modules for worker-client behavior, analysis behavior, live monitoring, persistence, and video processing (`backend/tests/`). It also includes `ai_runtime/test_worker.py` for CPU integration/smoke and temporal behavior checks when external GuardianEye data/checkpoints are available, plus `mobile_app/test/fall_alert_test.dart` for the mobile alert model.

### 14.2 Execution evidence and boundaries

No test suite was run as part of preparing this report. The presence of test source files is not evidence that tests currently pass. Historical phase reports and CSV/JSON experiment artifacts exist under `experiments/phase-5.7`, `phase-5.8`, and `phase-5.9`; their statements are not revalidated here and are not presented as current results. No test pass count, model accuracy, performance guarantee, or manual end-to-end result is claimed.

### 14.3 Source-level validation observations

- The FastAPI health endpoint is present and returns a small health object; this report did not call it.
- Backend request schemas constrain inputs and response models document output shapes.
- Source implements upload cleanup, cadence checks, uncertain outcomes, and idempotent confirmed live event persistence.
- The current Alert History UI includes a stale statement that records are in memory even though the backend uses SQLite.
- The settings API stores `alerts_enabled`, but current alert listing and creation paths do not enforce it.
- Live camera, device permissions, phone-to-laptop networking, APK build behavior, and cross-device alert delivery were not exercised during this report task.

## 15. Current Implementation Status

| Feature | Status | Evidence-based description |
|---|---|---|
| Web sign-in and protected routes | Implemented | React auth context and backend JWT dependencies. |
| SQLite persistence | Implemented | SQLAlchemy models and repositories for five tables. |
| Mock scenarios | Implemented as demo | Fixed scenario-based results; not AI inference. |
| Upload decoding and preview | Implemented | OpenCV metadata and bounded preview-frame extraction with cleanup. |
| GuardianEye upload inference | Integration implemented, availability conditional | Requires external source, environment, local YAML, and checkpoints. |
| Browser live monitoring | Integration implemented, availability conditional | Authenticated camera session and sequential JPEG-to-worker processing. |
| Confirmed alert persistence/filtering | Implemented | Upload/live completed GuardianEye fall records are filtered for mobile. |
| Flutter login and alert feed | Implemented | Secure token storage, startup validation, 30-second polling, pull refresh, loading/error/empty states. |
| Dynamic API URL/QR setup | Not implemented | Compile-time API base URL only. |
| Push notifications | Not implemented | App polls while running; no FCM/background receiver. |
| Hospital integration | Not implemented | Protocol/placeholder boundary only; no real external adapter. |
| `alerts_enabled` enforcement | Partially implemented | Persisted and displayed, but not consulted in alert generation/retrieval. |
| Settings Camera/Profile/Hospital management | Not implemented | Current UI panels are informational. |
| Production deployment | Not implemented | No deployed service, TLS proxy configuration, operations, or production validation included. |
| Clinical validation | Not implemented | No clinical study or validated performance claim in repository. |

## 16. Future Enhancements

The following are possible future work and are not described as current functionality:

- Add QR-based dynamic backend URL configuration with safe validation and persistence.
- Add Firebase Cloud Messaging or another push service, including token registration and background handling.
- Implement and test a real hospital or emergency-service adapter against an agreed API contract.
- Establish a documented model dataset, held-out evaluation protocol, calibration study, and clinical review before making performance claims.
- Add database migrations, retention controls, encrypted/protected backups, monitoring, and a production-grade database strategy.
- Add deployment automation, HTTPS termination, managed secrets, access auditing, and account lifecycle management.
- Enforce and clarify the semantics of `alerts_enabled` and finish or remove informational-only settings screens.
- Validate concurrency/resource policies for upload and live sessions, and test the full phone-to-backend workflow on target networks.
- Add accessibility and usability review for browser and mobile interfaces.

## 17. Conclusion

The repository contains a connected prototype spanning a React dashboard, FastAPI service, SQLite persistence, an optional GuardianEye worker integration, and a Flutter Android alert client. The most complete application behavior includes authentication, persisted history and settings, OpenCV upload preparation, authenticated camera-session APIs, temporal inference orchestration, confirmed-alert filtering, and mobile polling.

The implementation also has clear boundaries: scenario results are mock; the GuardianEye source and model artifacts are external; push notifications and hospital delivery are absent; several settings are informational or not enforced; and no current clinical or production validation is established. These distinctions are important when demonstrating or evaluating the project.

## 18. References

### 18.1 Repository source and configuration

- Backend application and routes: `backend/app/main.py`, `backend/app/routers/`, `backend/app/services/`.
- Data model and persistence: `backend/app/models.py`, `backend/app/repositories.py`, `backend/app/db/session.py`.
- Authentication and configuration: `backend/app/core/security.py`, `backend/app/core/config.py`, `backend/.env.example` (example keys only; local secrets omitted).
- AI orchestration: `ai_runtime/worker.py`, `ai_runtime/requirements.txt`, and the ignored local runtime YAML schema/configuration. External GuardianEye implementation and checkpoints are not part of the tracked repository.
- Web client: `frontend/src/App.jsx`, `frontend/src/context/AuthContext.jsx`, `frontend/src/services/api.js`, and `frontend/src/pages/`.
- Mobile client: `mobile_app/lib/`, `mobile_app/pubspec.yaml`, and Android manifest/Gradle configuration under `mobile_app/android/`.
- Test source: `backend/tests/`, `ai_runtime/test_worker.py`, and `mobile_app/test/`.
- Experiment artifacts: `experiments/phase-5.7/`, `experiments/phase-5.8/`, and `experiments/phase-5.9/`; historical outputs were not re-run for this report.

### 18.2 Technology documentation

- [React documentation](https://react.dev/)
- [Vite documentation](https://vite.dev/guide/)
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy ORM documentation](https://docs.sqlalchemy.org/en/20/orm/)
- [SQLite documentation](https://www.sqlite.org/docs.html)
- [Flutter documentation](https://docs.flutter.dev/)
- [Dart documentation](https://dart.dev/guides)
- [Android manifest permissions](https://developer.android.com/guide/topics/manifest/uses-permission-element)
- [PyJWT documentation](https://pyjwt.readthedocs.io/)
- [OpenCV documentation](https://docs.opencv.org/)
- [Ultralytics documentation](https://docs.ultralytics.com/)

These links identify upstream technology references. The report's implementation claims are based primarily on repository source/configuration, not on unverified behavior inferred from upstream documentation.
