# DiffSentry — Development Plan

This plan defines the 15 autonomous engineering phases for building, testing, deploying, and verifying DiffSentry independently from any pre-existing workspace project.

## Phase Breakdown

1. **Phase 1 — Inspection & Initialization:** Verify clean directory (`D:\diffsentry`), confirm isolation from `D:\codepilot`, audit CLI/service availability, initialize fresh Git history, author core docs (`README.md`, `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md`, `TASKS.md`, `SECURITY.md`, `.gitignore`, `.env.example`).
2. **Phase 2 — Project Setup:** Scaffold Next.js (JavaScript/JSX only) in `frontend/` and FastAPI + SQLAlchemy + Alembic + Celery in `backend/`. Configure `docker-compose.yml` (Postgres+pgvector, Redis, Backend, Worker, Frontend) and verify local health communication.
3. **Phase 3 — Authentication & Organizations:** Implement registration, login, logout, password hashing (Argon2/bcrypt), JWT + HttpOnly cookie session flow, GitHub OAuth 2.0 state validation, encrypted token storage, organizations, teams, RBAC (`owner`, `admin`, `developer`, `viewer`), and auth tests.
4. **Phase 4 — Frontend Design System & Pages:** Implement Linear/Vercel/Sentry-inspired dark-first UI with optional light theme, responsive shell, reusable primitives, and all 26 required pages wired to live API hooks/services with zero dead buttons.
5. **Phase 5 — Backend Models & Core APIs:** Complete all 27 database models, Alembic migrations, repository/service layer separation, pagination, rate limiting, structured logging, audit logging, and API verification tests.
6. **Phase 6 — GitHub Integration:** Implement OAuth repository listing/import, branch/commit/PR/diff sync, signed HMAC-SHA256 webhook endpoint, delivery deduplication, retry handling, and repository disconnection.
7. **Phase 7 — AI Code Review Engine:** Implement Tree-sitter AST chunking, pgvector semantic retrieval, Groq/OpenAI-compatible LLM orchestration, prompt-injection hardening, strict JSON validation, diff-line evidence validation, deduplication, and GitHub comment publishing.
8. **Phase 8 — Security Intelligence Engine:** Integrate Semgrep, Bandit, ESLint security analysis, entropy/pattern secret scanning, OWASP checks, and OSV dependency scanning with verified test fixtures.
9. **Phase 9 — AI Test Generation:** Implement unit/integration/negative/regression test synthesis, coverage gap detection, interactive test editor/export, and sandboxed container runner abstraction.
10. **Phase 10 — Bug Prediction & Change Impact:** Implement explainable churn/complexity/history risk scoring, Tree-sitter cross-file dependency graph extraction, and interactive change-impact visualization.
11. **Phase 11 — Analytics, Feedback & Quality Gates:** Implement finding feedback loop (precision/acceptance metrics), configurable PR quality gates + GitHub check runs, team analytics, LLM observability (tokens, latency, cost, fallback), and notifications.
12. **Phase 12 — Full Testing & Optimization:** Execute Pytest suite, Jest + RTL frontend tests, Playwright E2E flows, production build checks, failure-mode tests (Redis/DB/LLM errors), and secret/security checks.
13. **Phase 13 — Production Deployment:** Configure and deploy Frontend to Vercel and Backend + Celery Worker + Managed Postgres + Managed Redis on Render using verified free/authorized tiers and environment secrets.
14. **Phase 14 — Production Verification:** Verify live HTTPS endpoints, DB/Redis/worker health, OAuth, repo sync, webhook delivery, live AI review, finding persistence, and production logs.
15. **Phase 15 — Final Delivery:** Compile final URLs, architecture/database summary, observed test & verification reports, known limitations, and maintenance guide.
