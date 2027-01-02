# Security Guidance

This document describes security controls visible in the inspected source and deployment configuration. It is not a penetration-test report or a claim that the application is free from vulnerabilities.

## Authentication and authorization

- Application API routes for analysis, Gmail, and report access use the current-user dependency.
- Login accepts JSON or form-encoded credentials.
- Application access is represented by a JWT bearer token.
- Password hashing is implemented by the backend authentication/security layer; verify the current password-hashing configuration when changing that layer.
- Report lookups and deletion are scoped to the authenticated user's ID.

## Gmail OAuth and tokens

- The inspected Gmail scope is `https://www.googleapis.com/auth/gmail.readonly`.
- OAuth uses a random state value associated with the initiating user and a 600-second pending-flow lifetime.
- The application includes a Fernet-based token-encryption service for stored OAuth credentials.
- Keep the Fernet key stable, secret, and backed up in a secure secrets system.
- The pending OAuth flow store is process-local. Use a shared state store before running multiple workers or replicas.

## Input validation and middleware

The application includes:

- Pydantic validation for email analysis inputs.
- Limits on body length, URL count/length, attachment count/filename length, and header fields.
- Rejection of newline characters in selected header and URL fields.
- Request-size limiting middleware.
- Rate-limiting middleware, including login brute-force protection.
- Security response headers.
- Trusted-host validation.
- Explicit CORS origin configuration.

Review the implementation and tests whenever validation or middleware changes.

## Report file handling

The report API scopes report records to the authenticated user. The PDF download path validator rejects parent traversal, paths outside the configured reports directory, symbolic links in path components, non-PDF paths, and non-regular file targets. Generated PDFs should remain in the configured reports directory.

The analysis service's PDF cleanup helper also restricts deletion to PDF files directly inside the configured reports directory. Database/PDF consistency checks should be part of release testing.

## Docker hardening

The inspected Compose and Dockerfile settings include:

- Non-root runtime account (`appuser`).
- Read-only container root filesystem.
- Data and reports mounted as the writable persistence locations.
- All Linux capabilities dropped.
- `no-new-privileges:true`.
- A restricted `/tmp` tmpfs using `noexec`, `nosuid`, and `nodev`.
- CPU, memory, and PID limits.
- Rotating JSON-file logs.
- Loopback-only host port binding (`127.0.0.1:8010:8000`).

The loopback-only binding is suitable for local access. A remote deployment should use a properly configured TLS reverse proxy and should not expose the development Vite server directly.

## Frontend token storage

The React application stores the bearer token in `localStorage`. Any successful cross-site scripting attack in the frontend origin could potentially access tokens available to JavaScript. Apply a restrictive content security policy, avoid unsafe HTML insertion, keep frontend dependencies updated, and assess an HttpOnly, Secure, SameSite cookie architecture according to the deployment threat model.

## Secrets and repository hygiene

Never commit:

- `backend/.env` or other real environment files.
- Google OAuth client secrets.
- JWT signing secrets or Fernet keys.
- SQLite databases or backups.
- Generated email reports or PDFs.
- Access tokens or raw email samples containing private information.

The repository's `.gitignore` and `backend/.dockerignore` exclude several of these categories. Verify both ignore rules and the Docker build context before every release. A `.gitignore` rule does not remove a secret that was already committed to Git history.

## Outstanding dependency exception

The repository includes `docs/SECURITY_EXCEPTIONS.md`, which records an open Pillow advisory exception (CVE-2026-137940 in the current register). The register states that the issue is unresolved and should be reviewed when a verified fix becomes available or when the dependency tree changes. Re-run dependency auditing and update the register before deployment; do not describe this exception as fixed without evidence.

## Release security checklist

- [ ] Review the current security exception register.
- [ ] Run backend tests and frontend production build.
- [ ] Run dependency audit and container/image scanning.
- [ ] Verify real secrets, databases, backups, reports, and tokens are not staged.
- [ ] Confirm production host allow-list and HTTPS CORS configuration.
- [ ] Confirm Google OAuth redirect URI and consent configuration.
- [ ] Confirm Docker volumes are backed up and recovery has been tested.
- [ ] Confirm TLS termination and reverse-proxy settings for remote access.
- [ ] Revisit the process-local OAuth state limitation before scaling out.
