# DiffSentry — Security Architecture & Policy

## 1. Authentication & Session Security
- Passwords are hashed using `bcrypt` / `argon2` with per-user salts; plaintext passwords are never stored or logged.
- Sessions use short-lived signed JWT access tokens paired with HttpOnly, SameSite-configured cookies and refresh tokens.
- GitHub OAuth 2.0 validates cryptographically random `state` parameters stored server-side/signed with short TTL to prevent CSRF.
- OAuth access tokens and installation secrets are encrypted at rest using Fernet (`TOKEN_ENCRYPTION_KEY`) before database storage.

## 2. Multi-Tenant & RBAC Isolation
- Every repository, pull request, finding, metric, notification, and audit log belongs to an `organization_id`.
- API dependencies enforce both authentication and organization membership + role permissions (`owner`, `admin`, `developer`, `viewer`) on every endpoint.
- Cross-organization resource IDs return `403` / `404` without leaking existence.

## 3. GitHub Webhook Integrity
- All incoming webhook payloads must include `X-Hub-Signature-256`.
- Signatures are verified against the raw request body using `hmac.compare_digest` with `GITHUB_WEBHOOK_SECRET`.
- `X-GitHub-Delivery` IDs are persisted in `webhook_events` to guarantee idempotency and prevent replay processing.

## 4. Prompt Injection & Untrusted Code Defense
- Source files, PR titles, PR descriptions, commit messages, and inline comments are treated as untrusted user input.
- LLM prompts strictly separate system instructions from untrusted code blocks (`<untrusted_source_code>`), explicitly instructing models to ignore directives embedded inside code or comments.
- All LLM responses undergo strict Pydantic schema validation and line/evidence verification against real repository diffs before storage or publishing.
- Generated code/tests/patches are never auto-committed or auto-merged without explicit human approval.

## 5. Untrusted Code Execution Isolation
- Repository code is never executed directly on the API server or Celery worker host.
- When sandboxed test execution is enabled, tests run inside ephemeral, resource-capped, network-disabled containers (`--network none`, read-only root filesystem, timeout limit).

## 6. API Hardening & Secret Management
- Strict CORS allowlist (`CORS_ORIGINS`), Pydantic input validation, SQLAlchemy parameterized queries (preventing SQL injection), React automatic output escaping + CSP-friendly headers (preventing XSS), and Redis-backed rate limiting.
- All secrets are injected via environment variables or Render/Vercel secret stores. Zero secrets are committed to Git.
- Security-relevant events (login, OAuth link, role changes, policy edits, token rotation, repo disconnect) are recorded in `audit_logs`.
