# Release Checklist

Use this checklist before creating a public or production release.

## Code and tests

- [ ] Review every changed source file.
- [ ] Run `cd backend && python -m pytest -q`.
- [ ] Run `python -m compileall -q app ml` from `backend/`.
- [ ] Run `cd frontend && npm ci && npm run build`.
- [ ] Run `git diff --check`.
- [ ] Run Gmail sequential-repeat and concurrent-repeat tests.
- [ ] Verify dashboard responses and report PDF downloads.
- [ ] Verify database integrity, report count, PDF count, missing PDFs, orphan PDFs, and duplicate Gmail identities.

## Secrets and repository contents

- [ ] Run `git status --short` and inspect all staged files.
- [ ] Run `git check-ignore -v` on `.env`, databases, PDFs, backups, and local source backups.
- [ ] Run a secret scanner against tracked files and the proposed diff.
- [ ] Review Git history for previously committed credentials; rotate any exposed credential.
- [ ] Confirm `backend/.dockerignore` excludes `.env`, database files, PDFs, test artifacts, and backup archives.
- [ ] Confirm local data and backups are not staged.

## Runtime and operations

- [ ] Verify the deployment starts and `/health` returns HTTP 200.
- [ ] Verify production `APP_ENV`, allowed hosts, CORS origins, JWT secret, Fernet key, and OAuth redirect URI.
- [ ] Verify Docker runs non-root with its intended restrictions.
- [ ] Create and verify database and report backups.
- [ ] Test restoration into an isolated environment.
- [ ] Review the security exception register and dependency audit results.
- [ ] Confirm TLS reverse proxy and secure external exposure before remote deployment.

## Repository release metadata

- [ ] Add a project-approved `LICENSE` file or explicitly keep the repository private/unlicensed.
- [ ] Review README claims and supported platform/dependency versions.
- [ ] Add screenshots only after removing email addresses, message content, tokens, and other private data.
- [ ] Create a reviewed commit and tag only after all checks pass.
