# API Reference

This document summarizes the API routes identified in the application source. Unless an endpoint is explicitly described as public, assume it requires an authenticated application user.

## Base URL

For the inspected local Docker Compose deployment:

```text
http://127.0.0.1:8010
```

For local backend development, the default Vite proxy target is `http://127.0.0.1:8000`.

## Authentication

Protected API calls use a bearer token:

```http
Authorization: Bearer <access_token>
```

### `POST /auth/register`

Registers an application user. The registration route accepts a `UserRegister` schema. Consult `backend/app/schemas/user_schema.py` for the exact current fields and validators.

### `POST /auth/login`

Accepts JSON or `application/x-www-form-urlencoded` credentials. JSON example:

```http
POST /auth/login
Content-Type: application/json
```

```json
{
  "username": "your-username-or-email",
  "password": "your-password"
}
```

Form submissions use fields named `username` and `password`.

Successful login returns a token response containing `access_token` and `token_type`. The frontend currently stores the access token in browser `localStorage`.

## Service endpoints

### `GET /`

Returns the service root response.

### `GET /health`

Health-check endpoint. A healthy response currently uses HTTP 200 and a JSON body such as:

```json
{"status":"healthy"}
```

## Google OAuth

### `GET /auth/google/login`

Starts the Google authorization flow for the authenticated application user and returns an authorization URL for the frontend to open.

### `GET /auth/google/callback`

Google OAuth callback. The backend validates the returned state and exchanges the authorization code. This route is reached by Google using the configured `GOOGLE_REDIRECT_URI`.

## Manual email analysis

### `POST /analyze`

Analyzes a supplied email payload for the authenticated user.

The `EmailRequest` schema currently supports:

| Field | Type | Notes |
|---|---|---|
| `from` | string | Optional; maximum 320 characters |
| `message_id` | string or null | Optional; maximum 512 characters |
| `reply_to` | string or null | Optional; maximum 320 characters |
| `authentication_results` | string or null | Optional; maximum 4,096 characters |
| `received_spf` | string or null | Optional; maximum 1,024 characters |
| `dkim_signature` | string or null | Optional; maximum 8,192 characters |
| `body` | string | Optional; maximum 100,000 characters |
| `urls` | array of strings | Up to 100 URLs; each URL maximum 2,048 characters |
| `attachments` | array of strings | Up to 50 filenames; each filename maximum 255 characters |

The schema rejects extra fields and validates header newlines, URL newlines, and invalid attachment filename characters.

Example:

```http
POST /analyze
Authorization: Bearer <access_token>
Content-Type: application/json
```

```json
{
  "from": "sender@example.com",
  "message_id": "<example-message-id@example.com>",
  "reply_to": null,
  "authentication_results": "spf=pass; dkim=pass; dmarc=pass",
  "received_spf": "pass",
  "dkim_signature": null,
  "body": "Example email body for analysis.",
  "urls": ["https://example.com/"],
  "attachments": []
}
```

The response contains analyzer results for headers, URLs, body, attachments and authentication, a spam prediction, risk details, a risk level, a total score, and a report ID when persisted.

## Gmail endpoints

All Gmail endpoints below require application authentication.

### `GET /gmail/messages`

Lists Gmail messages. Query parameter:

- `max_results`: integer from 1 to 50; default 10.

Response includes `count` and `messages`.

### `GET /gmail/messages/{message_id}`

Retrieves and parses a Gmail message. The parsed response includes sender/header metadata, body text, extracted URLs, and attachment information.

### `POST /gmail/analyze/{message_id}`

Retrieves a Gmail message, validates the parsed fields, runs the analysis pipeline or reuses a cached result, and returns the analysis result including its report ID.

### `GET /gmail/dashboard`

Builds the Gmail security dashboard. Query parameter:

- `max_results`: integer from 1 to 50; default 10.

The response includes account information, processed-message count, failed-message count, and dashboard message entries. Each successful entry includes risk and spam information and a report ID.

## Reports

All report endpoints are scoped to the authenticated user.

### `GET /reports`

Lists the current user's report summaries.

### `GET /reports/{report_id}`

Returns a single report's metadata, sender, message ID, body, risk level, and total score.

### `GET /reports/{report_id}/pdf`

Returns the report PDF with content type `application/pdf`. The route validates that the stored path is within the configured reports directory, rejects invalid path traversal and symbolic-link components, and checks that the file exists.

### `DELETE /reports/{report_id}`

Deletes a report belonging to the authenticated user and then removes its associated PDF after the database deletion succeeds.

## Interactive API docs

When `APP_ENV` is not `production`, FastAPI serves `/docs`, `/redoc`, and `/openapi.json`. These routes are disabled when `APP_ENV=production` in the inspected application factory.
