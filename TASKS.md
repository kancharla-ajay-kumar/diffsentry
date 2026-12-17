# DiffSentry — Master Task Checklist

## Phase 1 — Inspection and Initialization
- [x] Verify `D:\diffsentry` does not exist / contains no unrelated files
- [x] Confirm `D:\codepilot` remains untouched and isolated
- [x] Inspect local tooling, Python/Node versions, GitHub CLI, Vercel CLI, Render availability
- [x] Initialize fresh Git repository in `D:\diffsentry` (`main` branch)
- [x] Create `README.md`, `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md`, `TASKS.md`, `SECURITY.md`, `.gitignore`, `.env.example`
- [ ] Push initial commit once GitHub authentication & remote `kancharla-ajay-kumar/diffsentry` are authorized

## Phase 2 — Project Setup
- [ ] Initialize Next.js frontend (JavaScript/JSX only, Tailwind CSS, TanStack Query, Lucide, Recharts, React Hook Form)
- [ ] Initialize FastAPI backend (Pydantic, SQLAlchemy, Alembic, Celery, Redis)
- [ ] Create `docker-compose.yml` with PostgreSQL (`pgvector`), Redis, Backend, Celery Worker, Frontend
- [ ] Create initial Alembic configuration & baseline migration
- [ ] Verify frontend <-> backend health & readiness communication

## Phase 3 — Authentication & Organizations
- [ ] Implement User registration, login, logout, password hashing, JWT + HttpOnly cookies
- [ ] Implement GitHub OAuth 2.0 flow with CSRF state validation and Fernet token encryption
- [ ] Implement Organization creation, membership, teams, and 4-role RBAC enforcement
- [ ] Write and pass authentication & RBAC Pytest suite

## Phase 4 — Frontend UI & All 26 Pages
- [ ] Build dark-first developer design system, theme toggle, responsive sidebar/header, toast & dialog primitives
- [ ] Implement public pages: Landing, Features, Pricing, Login, Register, GitHub Auth
- [ ] Implement workspace pages: Dashboard, Repositories, Repository Details, Pull Requests, Pull Request Details, Code Review Viewer
- [ ] Implement intelligence pages: Security Dashboard, Vulnerability Details, Bug Prediction, Test Generation, Change Impact Graph, Repository Architecture, Dependency Intelligence
- [ ] Implement governance & settings pages: Team Analytics, AI Usage Analytics, Notifications, Organization Management, User Profile, Settings, Audit Logs

## Phase 5 — Backend & Database
- [ ] Implement all 27 normalized SQLAlchemy models with indexes, FKs, and cascade rules
- [ ] Generate and verify Alembic database migrations
- [ ] Implement REST API v1 endpoints with service/repository separation, pagination, and audit logs

## Phase 6 — GitHub Integration
- [ ] Implement GitHub REST API client (repos, branches, commits, PRs, diffs, review comments, check runs)
- [ ] Implement signed webhook handler (`X-Hub-Signature-256`) with event deduplication & retries
- [ ] Implement repository sync, import, and disconnection

## Phase 7 — AI Code Review Engine
- [ ] Implement Tree-sitter AST parsing & incremental repository indexing with pgvector embeddings
- [ ] Implement Groq / OpenAI-compatible LLM provider with fallback & structured JSON parsing
- [ ] Implement prompt-injection guardrails, evidence & diff-line validation, and deduplication
- [ ] Implement Celery PR review orchestration and GitHub comment publishing

## Phase 8 — Security Intelligence
- [ ] Implement Semgrep, Bandit, and ESLint security scanner wrappers
- [ ] Implement entropy/pattern secret scanner and OWASP security checks
- [ ] Implement OSV vulnerability scanner & SBOM generator

## Phase 9 — AI Test Generation
- [ ] Implement unit, integration, negative, and regression test generation
- [ ] Implement coverage gap analysis and isolated container execution runner

## Phase 10 — Bug Prediction & Change Impact
- [ ] Implement explainable bug & regression risk scoring engine
- [ ] Implement cross-file dependency graph and PR change impact analyzer

## Phase 11 — Analytics, Feedback & Quality Gates
- [ ] Implement review finding feedback loop and precision/acceptance evaluation metrics
- [ ] Implement configurable quality gates & GitHub check-run enforcement
- [ ] Implement team analytics and LLM observability metrics

## Phase 12 — Testing & Optimization
- [ ] Run backend Pytest suite (unit, API, DB, auth, webhook, AI validation, security, worker, failure modes)
- [ ] Run frontend Jest + React Testing Library tests
- [ ] Run Playwright E2E tests and production build verification
- [ ] Verify GitHub Actions CI workflow

## Phase 13 — Deployment
- [ ] Create GitHub repository `kancharla-ajay-kumar/diffsentry` and push full history
- [ ] Deploy frontend to Vercel (`ajay-21a4`)
- [ ] Deploy FastAPI backend, Celery worker, Managed PostgreSQL, Managed Redis to Render
- [ ] Configure all production environment variables & OAuth callbacks

## Phase 14 — Production Verification
- [ ] Verify live frontend, backend `/health` & `/ready`, DB, Redis, Celery worker
- [ ] Verify live auth, GitHub sync, webhook processing, AI review, and analytics

## Phase 15 — Final Delivery
- [ ] Complete final delivery report with live URLs, verification evidence, and setup guide
