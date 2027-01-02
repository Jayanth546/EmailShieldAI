# Gmail OAuth Setup

EmailShieldAI connects to Gmail using Google OAuth 2.0. The inspected configuration requests the read-only Gmail scope:

```text
https://www.googleapis.com/auth/gmail.readonly
```

The integration uses this permission to list and retrieve messages for analysis. It does not request Gmail send or modify scopes in the inspected configuration.

## 1. Create a Google Cloud project

1. Open the Google Cloud Console.
2. Create a project or select an existing project.
3. Enable the Gmail API for that project.
4. Configure the OAuth consent screen and required audience/test-user settings for the deployment.

Google's console labels and consent-screen requirements may change; follow the current instructions shown in the Cloud Console.

## 2. Create an OAuth client

1. Create an OAuth client ID.
2. Choose **Web application** as the application type.
3. Add the exact redirect URI that will be configured as `GOOGLE_REDIRECT_URI`.
4. Save the client and keep the client secret private.

The callback route inspected in the application is:

```text
/auth/google/callback
```

For example, if the application is reached at `http://localhost:8010`, the redirect URI would be:

```text
http://localhost:8010/auth/google/callback
```

Use the exact URI for your environment; this example is not a production HTTPS recommendation.

## 3. Configure EmailShieldAI

Set these values in `backend/.env`:

```dotenv
GOOGLE_CLIENT_ID=your-google-oauth-client-id
GOOGLE_CLIENT_SECRET=your-google-oauth-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8010/auth/google/callback
```

Do not put real credentials in `.env.example`, source code, screenshots, logs, or Git commits.

The configured scope is controlled by the backend setting and is currently `gmail.readonly`.

## 4. Connect an account

1. Start the backend and frontend.
2. Sign in to EmailShieldAI with an application account.
3. Select **Connect Gmail** in the dashboard.
4. The frontend obtains an authorization URL from the backend and redirects the browser to Google.
5. Complete the Google consent flow.
6. Google redirects to the configured backend callback.
7. The backend exchanges the authorization code and associates the connected account with the initiating application user.

The OAuth service requests offline access and uses a state value to associate the callback with the initiating user. Pending state entries expire after 600 seconds and the in-memory store is capped at 1,000 pending flows.

## 5. Token storage

The application includes a token-encryption service and a configured Fernet key. Keep `FERNET_KEY` stable and backed up securely: changing it without a planned token re-encryption process can make previously encrypted tokens unreadable.

Do not include database files or token backups in a public repository. Treat application database backups as sensitive because they may contain account metadata and encrypted credentials.

## 6. Scope and privacy

The inspected scope is read-only. EmailShieldAI uses it to retrieve messages for display and analysis. The application does not need to send, modify, or delete Gmail messages for the documented workflow.

The email content retrieved from Gmail is processed and stored as analysis/report data according to the application's persistence behavior. Protect the database, generated PDFs, backups, and host access accordingly.

## 7. Deployment considerations

- Use HTTPS for production redirect URIs.
- Register the exact production redirect URI in Google Cloud.
- Set production `ALLOWED_HOSTS` and HTTPS `CORS_ALLOWED_ORIGINS` values.
- Keep OAuth client secrets and Fernet keys outside version control.
- The current OAuth pending-flow store is in process memory. A multi-worker or multi-replica deployment needs a shared state store so that callback processing can retrieve the initiating flow regardless of which worker receives the callback.
