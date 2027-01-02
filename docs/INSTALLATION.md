# Installation and Configuration

This guide covers the inspected Docker Compose deployment and local development workflows.

## 1. Prerequisites

- Git
- Docker Engine and Docker Compose plugin for the container deployment
- Python 3.14 for backend local development (the inspected Dockerfile uses `python:3.14-slim`)
- Node.js and npm compatible with the frontend lockfile and Vite 7
- A Google Cloud project and OAuth web client if Gmail integration is required

## 2. Clone and configure

```bash
git clone <YOUR_REPOSITORY_URL>
cd EmailshieldAI
cp backend/.env.example backend/.env
```

Edit `backend/.env` locally. Never commit the real file.

### Environment variables

The example configuration contains these keys:

| Variable | Purpose |
|---|---|
| `APP_NAME` | Application display/name setting |
| `APP_ENV` | Application environment; accepted values in configuration are `development`, `test`, and `production` |
| `ALLOWED_HOSTS` | Comma-separated allowed host names |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins |
| `JWT_SECRET_KEY` | Secret used to sign application access tokens; use a strong unique value |
| `JWT_ALGORITHM` | JWT signing algorithm setting |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime in minutes |
| `FERNET_KEY` | Fernet key used for encryption of stored OAuth tokens |
| `GOOGLE_CLIENT_ID` | Google OAuth web client ID |
| `GOOGLE_CLIENT_SECRET` | Google OAuth web client secret |
| `GOOGLE_REDIRECT_URI` | Exact backend OAuth callback URI registered in Google Cloud |
| `REPORTS_DIR` | PDF report storage directory |

Generate independent secrets; do not reuse the JWT key as the Fernet key:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

For production, configure explicit allowed hosts and HTTPS CORS origins. The application validates these settings at startup.

## 3. Docker Compose deployment

The Compose file builds from `backend/` and loads `backend/.env`:

```bash
docker compose build emailshieldai
docker compose up -d emailshieldai
docker compose ps
docker compose logs --tail=60 emailshieldai
```

The API is bound to `127.0.0.1:8010` on the host and port `8000` inside the container.

Health check:

```bash
curl -i http://127.0.0.1:8010/health
```

Expected body:

```json
{"status":"healthy"}
```

Persistent Docker volumes:

- `emailshield_data` mounted at `/app/data`.
- `emailshield_reports` mounted at `/app/reports`.

Do not use `docker compose down -v` for routine restarts; the `-v` option removes named volumes and can delete persistent application data.

## 4. Backend local development

```bash
cd backend
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` (the command above is run from `backend/`, so the copied file is `.env`). Configure the database URL and required settings for your local environment. Then start the API:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

The app's startup lifespan validates configuration, initializes database tables, and applies the SQLite report migration.

## 5. Frontend local development

In a separate terminal:

```bash
cd frontend
npm ci
```

If the backend is running locally on port 8000:

```bash
npm run dev
```

If the backend is running through the supplied Docker Compose mapping on port 8010:

```bash
VITE_API_PROXY_TARGET=http://127.0.0.1:8010 npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

The Vite config defaults to `http://127.0.0.1:8000` and accepts `VITE_API_PROXY_TARGET` as an override. The proxy forwards `/api/*` and strips the `/api` prefix before forwarding.

Open the local URL printed by Vite.

## 6. Frontend production build

```bash
cd frontend
npm ci
npm run build
```

The production build is emitted to `frontend/dist`. The inspected Compose file runs only the backend; it does not include a frontend production server or reverse proxy. Configure a separate static hosting service or reverse proxy to serve the frontend and route `/api` to the backend for a production full-stack deployment.

## 7. Backend tests

```bash
cd backend
python -m pytest -q
python -m compileall -q app ml
```

The maintainer's test run at the time this guide was prepared reported 177 passing tests. Re-run tests after modifying dependencies or source code.

## 8. Troubleshooting

### API health check fails

```bash
docker compose ps
docker compose logs --tail=100 emailshieldai
curl -i http://127.0.0.1:8010/health
```

Check `backend/.env`, startup configuration validation, and Docker volume permissions.

### Frontend API requests fail

Check the backend is reachable and set the Vite proxy target to the correct host port:

```bash
VITE_API_PROXY_TARGET=http://127.0.0.1:8010 npm run dev
```

If port 5173 is in use, choose another port and open the URL Vite prints.

### Gmail OAuth redirect error

The redirect URI in `backend/.env` must exactly match an authorized redirect URI in the Google Cloud OAuth web client, including scheme, hostname, port, path, and trailing-slash behavior.

### Authentication returns 401

Sign in again to obtain a fresh access token. Access tokens expire according to `ACCESS_TOKEN_EXPIRE_MINUTES`.
