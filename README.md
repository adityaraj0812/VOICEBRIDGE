# VOICEBRIDGE — From Conversations to Clarity

VOICEBRIDGE is a privacy-first, AI-powered audio intelligence web application that transforms lengthy English audio recordings into structured, timestamped, searchable, and verifiable information inside a single private workspace—without ever asking users what they are using the platform for.

**Live Application:** https://voicebridge-qrlt.onrender.com/ *(hosted on Render Free tier; allow ~30–60s on first load if spun down)*

---

## Core Capabilities

1. **Audio Upload & Validation**
   - Accepts **MP3**, **WAV**, and **M4A** recordings (up to `MAX_UPLOAD_SIZE_MB`, default `200 MB`).
   - Validates file extension, MIME type, file size, and container **magic bytes** on the backend while extracting duration, sample rate, and channel metadata.
   - Displays live upload progress (`XMLHttpRequest`), background processing stages (`queued` → `chunking` → `transcribing` → `analyzing` → `completed`), clear error messages, and retry controls.

2. **Chunked Transcription & Editable Transcript**
   - Splits long recordings into overlapping audio segments (`AUDIO_CHUNK_SECONDS=480`, `AUDIO_OVERLAP_SECONDS=15`) while preserving the original uploaded audio untouched.
   - Maps chunk-local timestamps to global recording timestamps and deduplicates boundary overlap passages.
   - Assigns generic speaker labels (`Speaker 1`, `Speaker 2`, …) without fabricating identities or confidence scores, and supports custom speaker renaming and inline transcript corrections.

3. **Unified Structured Analysis (Source Claims vs. AI Interpretations)**
   - Generates an executive summary, discussion topics, chronological timeline, important passages, decisions, action items (strictly marking unstated owners or deadlines as `"Not explicitly stated"`), unresolved questions, and uncertainty indicators.
   - Explicitly separates verbatim **Source Claims** (tied to segment IDs and timestamps) from **AI Interpretations** (marked as drafts pending human verification).

4. **Intelligent Natural-Language Search**
   - Supports natural-language queries across a single recording or all accessible recordings using Google Gemini structured search.
   - Preserves deterministic keyword matching as a fallback whenever Gemini is unconfigured or encounters an API error, and surfaces clear error details alongside fallback results rather than failing silently.
   - Every search result links directly to its speaker label and playable timestamp in the original audio player.

5. **Objective Inconsistency Detection**
   - Surfaces potentially conflicting statements side by side (**Passage A** vs. **Passage B**) with timestamps and surrounding context.
   - Explains objectively why statements may differ and lists plausible non-malicious alternative explanations. Never determines truthfulness, guilt, credibility, or deception.

6. **Editable Reports & PDF Export**
   - Generates versioned reports (`v1`, `v2`, …) with editable executive summaries, notes, and human-review sign-off status (`draft_ai`, `in_review`, `reviewed_approved`).
   - Exports formatted institutional PDF documents (via ReportLab) containing metadata, review status banners, findings, action items, and a verbatim timestamped transcript appendix.

7. **Security, Privacy & Gmail OTP Password Reset**
   - JWT authentication with `bcrypt` password hashing, role-based access control, private recording scoping, retention policy settings, and immutable audit logging.
   - Self-service **Forgot Password** using a registered Gmail ID (`@gmail.com` / `@googlemail.com`) and a 6-digit one-time verification code (OTP) with salted SHA-256 hashing, 10-minute expiration, 5-attempt limit, 30-second resend cooldown, and single-use consumption.
   - Optional Fernet encryption-at-rest helper (`ENCRYPTION_KEY`) and `StorageProvider` abstraction (`LocalStorageProvider` + S3/GCS adapter path).

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, TypeScript, Vite 6, Tailwind CSS v4, Lucide Icons |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 |
| **AI Integration** | Official Google GenAI SDK (`google-genai`, default model `gemini-3.5-flash-lite`, backend-only) |
| **Audio & PDF** | Python `wave`, Mutagen, macOS `afconvert` / `ffmpeg` (chunking), ReportLab (PDF) |
| **Database & Storage** | SQLite (MVP, PostgreSQL-ready URLs), Local filesystem storage (`StorageProvider` interface) |
| **Testing** | Pytest, FastAPI `TestClient`, TypeScript (`tsc -b`) + Vite production build |

---

## Project Structure

```text
VOICEBRIDGE/
├── README.md
├── .gitignore
├── backend/
│   ├── .env.example                 # Environment variable template (never commit .env)
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, CORS, lifespan startup migration
│   │   ├── core/
│   │   │   ├── config.py            # Environment settings (Gemini, JWT, DB, Storage, SMTP)
│   │   │   ├── logging.py           # Structured application logger
│   │   │   ├── security.py          # bcrypt, JWT tokens, Fernet encryption abstraction
│   │   │   └── storage.py           # StorageProvider (Local + Cloud stub)
│   │   ├── db/
│   │   │   ├── base.py              # SQLAlchemy DeclarativeBase
│   │   │   ├── session.py           # Engine (SQLite WAL / PostgreSQL) & SessionLocal
│   │   │   └── seed.py              # Single unified workspace initialization & cleanup
│   │   ├── models/
│   │   │   └── domain.py            # User, PasswordResetOTP, Workspace, Recording, Speaker,
│   │   │                            # TranscriptSegment, AnalysisResult, Finding,
│   │   │                            # SourceReference, ActionItem, Report, AuditLog
│   │   ├── schemas/                 # Pydantic schemas & Gemini JSON output validation
│   │   ├── services/
│   │   │   ├── audio_processor.py   # Validation, metadata extraction, overlapping WAV chunks
│   │   │   ├── transcript_processor.py # Global timestamps, overlap deduplication, speakers
│   │   │   ├── gemini_service.py    # google-genai wrapper, timeouts, smart retry/fail-fast
│   │   │   ├── search_service.py    # Gemini semantic search + lexical fallback
│   │   │   ├── report_service.py    # Report structuring & ReportLab PDF export
│   │   │   ├── email_service.py     # Gmail validation, OTP hashing & Gmail SMTP sender
│   │   │   ├── audit_service.py     # Audit log persistence
│   │   │   ├── analysis_helper.py   # Re-analyze edited transcripts
│   │   │   └── pipeline.py          # Background chunk -> transcribe -> merge -> analyze -> report
│   │   └── api/
│   │       ├── deps.py              # Auth, RBAC, private recording access enforcement
│   │       └── routes/              # auth, workspaces, recordings, transcripts, analysis,
│   │                                # search, reports, settings
│   └── tests/                       # Upload, timestamping, transcript merge, schema/retry,
│                                    # PDF export & end-to-end API integration tests
└── frontend/
    ├── index.html
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts               # Dev proxy /api -> http://127.0.0.1:8000
    └── src/
        ├── App.tsx
        ├── index.css
        ├── api/client.ts            # Typed fetch + XHR upload progress client
        ├── context/AuthContext.tsx
        ├── types/index.ts
        ├── utils/format.ts
        ├── components/              # Layout, AudioPlayer, TranscriptViewer, FindingsPanel,
        │                            # ConfirmDialog, StatusBadge
        └── pages/                   # LoginPage (incl. Gmail OTP reset), DashboardPage,
                                     # UploadPage, AnalysisWorkspacePage, SearchPage,
                                     # ReportEditorPage, SettingsPage
```

---

## Setup Instructions

### Prerequisites
- **Python 3.11+** (tested with Python 3.14)
- **Node.js 18+** and **npm**
- **Audio chunking for long MP3/M4A files**: macOS includes `afconvert` built in; on Linux, install `ffmpeg` (`sudo apt install ffmpeg`).

### 1. Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and configure your backend-only environment variables (secrets are never exposed to frontend code):

```env
GEMINI_API_KEY="your_google_gemini_api_key_here"
GEMINI_MODEL="gemini-3.5-flash-lite"
JWT_SECRET_KEY="replace-with-a-long-random-secret"

# Optional Gmail SMTP for Forgot Password OTP emails (use a 16-char Gmail App Password)
SMTP_HOST="smtp.gmail.com"
SMTP_PORT=587
SMTP_USER="yourname@gmail.com"
SMTP_PASSWORD="your_gmail_app_password"
SMTP_FROM_EMAIL="yourname@gmail.com"
```

> **Development OTP behavior:** When `SMTP_USER` and `SMTP_PASSWORD` are left blank while `APP_ENV="development"`, requesting a password-reset OTP returns `delivery_mode: "development_preview"` with a `dev_otp` preview so you can test the reset flow locally without pretending an email was sent. Configure `SMTP_USER` and `SMTP_PASSWORD` (Gmail App Password) for live Gmail delivery.

Start the FastAPI backend:

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser. Vite proxies all `/api/*` requests to `http://127.0.0.1:8000`.

1. Click **Create account** on the sign-in screen (use a `@gmail.com` address to enable Gmail OTP password reset).
2. Upload an MP3, WAV, or M4A recording from **Upload Audio** (if `GEMINI_API_KEY` is not yet configured, the UI shows a clear configuration banner and allows retrying once set).
3. Open the recording in the **Analysis Workspace** to play/seek original audio, rename speakers, correct transcript text, review findings & inconsistencies, run **Intelligent Search**, and edit/export PDF reports.

---

## Key API Endpoints

| Method & Path | Description |
| :--- | :--- |
| `GET /api/health` | Health check and backend Gemini configuration status (no secrets exposed) |
| `POST /api/auth/register` / `login` | Account creation and JWT login |
| `POST /api/auth/forgot-password/request-otp` | Generate and send 6-digit OTP to registered Gmail ID |
| `POST /api/auth/forgot-password/verify-otp` | Verify 6-digit OTP |
| `POST /api/auth/forgot-password/reset` | Atomically reset password and consume OTP |
| `GET /api/recordings` | List accessible recordings |
| `POST /api/recordings/upload` | Validate & upload audio and enqueue chunked Gemini pipeline |
| `GET /api/recordings/{id}/audio` | Stream original audio with HTTP `Range` (`206`) seeking |
| `POST /api/recordings/{id}/retry` / `reanalyze` | Retry failed processing or re-analyze edited transcript |
| `PATCH /api/recordings/{id}/speakers/{speaker_id}` | Rename speaker label |
| `PATCH /api/recordings/{id}/segments/{segment_id}` | Correct transcript segment text |
| `POST /api/search` | Natural-language semantic search with keyword fallback |
| `GET /api/reports/{id}/pdf` | Export versioned report as PDF |
| `GET /api/settings/status` / `audit-logs` | Backend status, privacy/retention controls, and audit logs |

---

## Running Tests & Verification

Run the backend unit and integration test suite:

```bash
cd backend
.venv/bin/pytest -v
```

Test coverage includes:
- `test_upload_validation.py` — extension, MIME, size, and magic-byte validation
- `test_timestamp_mapping.py` — overlapping window generation, WAV slicing, global timestamp clamping
- `test_transcript_processing.py` — speaker normalization and overlap boundary deduplication
- `test_structured_validation.py` — Gemini JSON schema validation, fast-fail `404`, transient `429` retry, and search keyword fallback with error surfacing
- `test_report_generation.py` — institutional PDF byte generation
- `test_api_integration.py` — registration, Gmail OTP password reset, mocked Gmail SMTP delivery, upload, HTTP Range audio streaming, speaker/transcript edits, search, report versioning, and PDF export

Type-check and build the frontend:

```bash
cd frontend
npm run build
```

---

## Production Migration & Live Deployment

### Single-URL Docker Deployment (Render / Railway)

The repository includes a multi-stage [Dockerfile](Dockerfile), [render.yaml](render.yaml), and [railway.json](railway.json) that build `frontend/dist` and serve both the React SPA and FastAPI `/api/*` backend (with `ffmpeg`) from a single live HTTPS URL:

1. **Render**: Connect this GitHub repository as a **Blueprint** (`render.yaml`) or **Docker Web Service** and set `GEMINI_API_KEY` (and optional `SMTP_USER` / `SMTP_PASSWORD` for Gmail OTP delivery).
2. **Railway**: Create a new project from this GitHub repository (auto-detects `Dockerfile` and `railway.json`), attach a persistent volume at `/app/backend/storage` if desired, and set `GEMINI_API_KEY`.

### Production Storage & Database Scaling

- **PostgreSQL**: Set `DATABASE_URL="postgresql+psycopg://user:password@host:5432/voicebridge"` in `backend/.env`. All ORM models use portable SQLAlchemy 2.0 column types (`String(36)` UUIDs and `JSON`).
- **Cloud Object Storage**: Implement `CloudObjectStorageProvider` in `backend/app/core/storage.py` (AWS S3 or Google Cloud Storage signed URLs) and set `STORAGE_BACKEND="s3"`.
- **Encryption at Rest**: Set `ENCRYPTION_KEY` (32-byte URL-safe base64 Fernet key) or integrate Cloud KMS inside `EncryptionService` in `backend/app/core/security.py`.
