# DiffSentry — Master Task Checklist

## Phase 1 — Inspection and Initialization
- [x] Verify `D:\diffsentry` does not exist / contains no unrelated files
- [x] Confirm `D:\codepilot` remains untouched and isolated
- [x] Inspect local tooling, Python/Node versions, GitHub CLI, Vercel CLI, Render availability
- [x] Initialize fresh Git repository in `D:\diffsentry` (`main` branch)
- [x] Create `README.md`, `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md`, `TASKS.md`, `SECURITY.md`, `.gitignore`, `.env.example`
- [ ] Push initial commit once GitHub authentication & remote `kancharla-ajay-kumar/diffsentry` are authorized

## Phase 2 — Project Setup
- [x] Initialize Next.js frontend (JavaScript/JSX only, Tailwind CSS, TanStack Query, Lucide, Recharts, React Hook Form)
- [x] Initialize FastAPI backend (Pydantic, SQLAlchemy, Alembic, Celery, Redis)
- [x] Create `docker-compose.yml` with PostgreSQL (`pgvector`), Redis, Backend, Celery Worker, Frontend
- [x] Create initial Alembic configuration & baseline migration
- [x] Verify frontend <-> backend health & readiness communication

## Phase 3 — Authentication & Organizations
- [x] Implement User registration, login, logout, password hashing, JWT + HttpOnly cookies
- [x] Implement GitHub OAuth 2.0 flow with CSRF state validation and Fernet token encryption
- [x] Implement Organization creation, membership, teams, and 4-role RBAC enforcement
- [x] Write and pass authentication & RBAC Pytest suite

## Phase 4 — Frontend UI & All 26 Pages
- [x] Build dark-first developer design system, theme toggle, responsive sidebar/header, toast & dialog primitives
- [x] Implement public pages: Landing, Features, Pricing, Login, Register, GitHub Auth
- [x] Implement workspace pages: Dashboard, Repositories, Repository Details, Pull Requests, Pull Request Details, Code Review Viewer
- [x] Implement intelligence pages: Security Dashboard, Vulnerability Details, Bug Prediction, Test Generation, Change Impact Graph, Repository Architecture, Dependency Intelligence
- [x] Implement governance & settings pages: Team Analytics, AI Usage Analytics, Notifications, Organization Management, User Profile, Settings, Audit Logs

## Phase 5 — Backend & Database
- [x] Implement all 27 normalized SQLAlchemy models with indexes, FKs, and cascade rules
- [x] Generate and verify Alembic database migrations
- [x] Implement REST API v1 endpoints with service/repository separation, pagination, and audit logs

## Phase 6 — GitHub Integration
- [x] Implement GitHub REST API client (repos, branches, commits, PRs, diffs, review comments, check runs)
- [x] Implement signed webhook handler (`X-Hub-Signature-256`) with event deduplication & retries
- [x] Implement repository sync, import, and disconnection

## Phase 7 — AI Code Review Engine
- [x] Implement Tree-sitter AST parsing & incremental repository indexing with pgvector embeddings
- [x] Implement Groq / OpenAI-compatible LLM provider with fallback & structured JSON parsing
- [x] Implement prompt-injection guardrails, evidence & diff-line validation, and deduplication
- [x] Implement Celery PR review orchestration and GitHub comment publishing

## Phase 8 — Security Intelligence
- [x] Implement Semgrep, Bandit, and OWASP static security scanner wrappers
- [x] Implement entropy/pattern secret scanner and OWASP checks
- [x] Implement OSV vulnerability scanner & CycloneDX SBOM generator

## Phase 9 — AI Test Generation
- [x] Implement unit, integration, negative, and regression test generation
- [x] Implement coverage gap analysis and isolated container execution runner

## Phase 10 — Bug Prediction & Change Impact
- [x] Implement explainable bug & regression risk scoring engine
- [x] Implement cross-file dependency graph and PR change impact analyzer

## Phase 11 — Analytics, Feedback & Quality Gates
- [x] Implement review finding feedback loop and precision/acceptance evaluation metrics
- [x] Implement configurable quality gates & GitHub check-run enforcement
- [x] Implement team analytics and LLM observability metrics

## Phase 12 — Testing & Optimization
- [x] Run backend Pytest suite (10/10 passing across auth, webhooks, AI, security, and failure modes)
- [ ] Pass frontend Jest + React Testing Library tests, production build, and Playwright E2E checks
- [x] Configure GitHub Actions CI workflow, Render blueprint (`render.yaml`), and Vercel config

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
