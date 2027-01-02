# EmailShieldAI

EmailShieldAI is a full-stack email security application that analyzes email content and metadata, combines rule-based security checks with machine-learning spam prediction, and produces downloadable PDF reports. It includes Gmail read-only integration, a React dashboard, JWT-protected APIs, SQLite persistence, and a hardened Docker deployment.

> **Project status:** The repository has been exercised locally. The current maintainer test run reported 177 passing backend tests. This is not a third-party security audit or a guarantee that the application is vulnerability-free.

## Features

- **Email analysis API:** Accepts sender/header information, message body, URLs, and attachment names for analysis.
- **Security analyzers:** Inspects email headers, URLs, body content, attachment metadata, and authentication results.
- **Spam prediction:** Adds a machine-learning spam prediction signal to the overall risk assessment.
- **Risk assessment:** Combines analyzer outputs into a risk score and verdict.
- **Gmail integration:** Uses Google OAuth 2.0 with the Gmail `gmail.readonly` scope to list, retrieve, and analyze messages. The app does not need Gmail modify or send permissions for the documented workflow.
- **Dashboard:** Shows analyzed messages and Safe, Suspicious, Dangerous/Phishing, and Spam summary counts.
- **PDF reports:** Generates PDF reports and serves them through authenticated report endpoints.
- **Report reuse:** Caches Gmail analysis by user, Gmail account, and Gmail message identity to avoid creating a new report for repeated requests.
- **Persistent storage:** Uses SQLite for application data and Docker volumes for the database and generated reports.
- **Hardened container:** Runs as a non-root user with a read-only root filesystem and additional container restrictions.

## Architecture

```text
React + Vite frontend
        |
        | /api/* (Vite development proxy)
        v
FastAPI application
  |         |             |
  |         |             +--> Gmail OAuth / Gmail API (read-only)
  |         |
  |         +--> Email analysis pipeline
  |                 |--> Header analyzer
  |                 |--> URL analyzer
  |                 |--> Body analyzer
  |                 |--> Attachment analyzer
  |                 |--> Authentication analyzer
  |                 |--> ML spam predictor
  |                 +--> Risk engine
  |
  +--> SQLAlchemy + SQLite
  +--> PDF generator --> persistent reports volume
```

See [Architecture](docs/ARCHITECTURE.md) for component and data-flow details.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite 7 |
| Backend | Python 3.14, FastAPI, Uvicorn, Pydantic |
| Persistence | SQLite, SQLAlchemy |
| Gmail | Google OAuth 2.0, Google API Python client |
| Security and analysis | Rule-based analyzers, scikit-learn spam predictor, JWT, Fernet token encryption |
| PDF | ReportLab |
| Runtime | Docker, Docker Compose |
| Tests | pytest |

## Quick start with Docker

### 1. Prerequisites

- Docker Engine
- Docker Compose plugin
- A configured Google OAuth web application if Gmail integration is required

### 2. Configure environment

From the repository root:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and set the required application, security, and OAuth values. Generate a strong JWT signing secret and a Fernet key; do not reuse the same value for both. Keep the real `.env` file private and do not commit it.

The configuration keys are documented in [Installation](docs/INSTALLATION.md) and [Gmail OAuth](docs/GMAIL_OAUTH.md).

### 3. Build and start the backend

```bash
docker compose build emailshieldai
docker compose up -d emailshieldai
docker compose ps
```

The Compose configuration maps the API to `http://127.0.0.1:8010` on the host and port `8000` inside the container.

Check health:

```bash
curl -i http://127.0.0.1:8010/health
```

Expected response body:

```json
{"status":"healthy"}
```

### 4. Run the frontend in development

In another terminal:

```bash
cd frontend
npm ci
VITE_API_PROXY_TARGET=http://127.0.0.1:8010 npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Open the local URL printed by Vite. The development proxy forwards `/api/*` to the FastAPI service and removes the `/api` prefix.

For a locally running backend on `127.0.0.1:8000`, omit `VITE_API_PROXY_TARGET` and use the default proxy target.

More complete setup instructions are in [Installation](docs/INSTALLATION.md).

## Gmail connection

1. Create or select a Google Cloud project.
2. Enable the Gmail API.
3. Configure an OAuth client of type **Web application**.
4. Add the exact value configured as `GOOGLE_REDIRECT_URI` to the OAuth client's authorized redirect URIs.
5. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `backend/.env`.
6. Sign in to EmailShieldAI and select **Connect Gmail**.
7. Complete Google's consent flow.

EmailShieldAI requests the `https://www.googleapis.com/auth/gmail.readonly` scope. See [Gmail OAuth setup](docs/GMAIL_OAUTH.md).

## API overview

The backend exposes the following main endpoint groups:

| Group | Endpoints |
|---|---|
| Service | `GET /`, `GET /health` |
| User auth | `POST /auth/register`, `POST /auth/login` |
| Google OAuth | `GET /auth/google/login`, `GET /auth/google/callback` |
| Manual analysis | `POST /analyze` |
| Gmail | `GET /gmail/messages`, `GET /gmail/messages/{message_id}` |
| Gmail analysis | `POST /gmail/analyze/{message_id}`, `GET /gmail/dashboard` |
| Reports | `GET /reports`, `GET /reports/{report_id}`, `GET /reports/{report_id}/pdf`, `DELETE /reports/{report_id}` |

Protected endpoints require `Authorization: Bearer <access_token>`. See [API reference](docs/API.md) for request examples and response notes.

In non-production environments, FastAPI interactive documentation is available at `/docs` and the OpenAPI schema at `/openapi.json`. The application disables these documentation endpoints when `APP_ENV=production`.

## Tests

Backend tests:

```bash
cd backend
python -m pytest -q
python -m compileall -q app ml
```

Frontend production build:

```bash
cd frontend
npm ci
npm run build
```

The maintainer's recorded local backend test run completed with **177 passed**. Run the suite in your own environment before making a release.

## Security notes

- Keep `backend/.env`, OAuth client secrets, JWT signing secrets, Fernet keys, databases, backups, and generated email reports out of Git.
- Gmail access is read-only for the integration described here.
- API routes for user data and reports are authenticated; report access is scoped to the current user.
- The backend includes request-size, rate-limit, security-header, and trusted-host middleware.
- The Docker service uses a non-root account, a read-only root filesystem, dropped Linux capabilities, `no-new-privileges`, restricted temporary storage, resource limits, and log rotation.
- The browser frontend stores the access token in `localStorage`. This has XSS-related exposure; deploy only with an appropriate browser security posture and review whether an HttpOnly-cookie architecture is required for your threat model.
- The OAuth flow's pending state is held in process memory with a finite lifetime. The current design should be treated as a single-process/single-instance flow unless the state store is moved to shared storage.
- The repository contains a maintained [security exception register](docs/SECURITY_EXCEPTIONS.md). It currently documents an open Pillow dependency advisory. Review the register and run dependency/security scans before deployment.

See [Security](docs/SECURITY.md) and [Security exceptions](docs/SECURITY_EXCEPTIONS.md).

## Repository layout

```text
.
├── backend/
│   ├── app/
│   │   ├── analyzers/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── database/
│   │   ├── middleware/
│   │   ├── models/
│   │   ├── parsers/
│   │   ├── schemas/
│   │   ├── security/
│   │   ├── services/
│   │   └── utils/
│   ├── ml/
│   ├── tests/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── docs/
│   └── SECURITY_EXCEPTIONS.md
└── docker-compose.yml
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Installation and configuration](docs/INSTALLATION.md)
- [Gmail OAuth setup](docs/GMAIL_OAUTH.md)
- [API reference](docs/API.md)
- [Security guidance](docs/SECURITY.md)
- [Security exception register](docs/SECURITY_EXCEPTIONS.md)

## License

No root-level `LICENSE` file was present when this documentation was prepared. Until a license is added, do not assume that the source is licensed for redistribution or reuse. Add a license only after the project owner chooses the intended terms.
