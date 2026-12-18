# DiffSentry — Master Task Checklist

## Phase 1 — Inspection and Initialization
- [x] Verify `D:\diffsentry` does not exist / contains no unrelated files
- [x] Confirm `D:\codepilot` remains untouched and isolated
- [x] Inspect local tooling, Python/Node versions, GitHub CLI, Vercel CLI, Render availability
- [x] Initialize fresh Git repository in `D:\diffsentry` (`main` branch)
- [x] Create `README.md`, `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md`, `TASKS.md`, `SECURITY.md`, `.gitignore`, `.env.example`
- [x] Push initial commits to `https://github.com/kancharla-ajay-kumar/diffsentry`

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
- [x] Implement Celery / FastAPI PR review orchestration and GitHub comment publishing

## Phase 8 — Security Intelligence
- [x] Implement Semgrep (offline rules + auto), Bandit, and OWASP static security scanner wrappers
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
- [x] Run backend Pytest suite (11/11 passing across auth, webhooks, AI, security, pgvector, and failure modes)
- [x] Run frontend Jest + React Testing Library tests (2 suites, 5/5 passing), ESLint (`eslint src`), and Next.js `16.5.3` production build
- [x] Configure GitHub Actions CI workflow, Render blueprint (`render.yaml`), and Vercel config

## Phase 13 — Deployment
- [x] Create GitHub repository `kancharla-ajay-kumar/diffsentry` and push full history
- [x] Deploy frontend to Vercel (`https://diffsentry.vercel.app`)
- [x] Deploy FastAPI backend (`https://diffsentry-api.onrender.com`), Managed PostgreSQL 16, and Managed Key Value (Redis) to Render (Free Tier with in-process background task execution)
- [x] Configure production URLs, CORS origins, and encrypted secrets

## Phase 14 — Production Verification
- [x] Verify live frontend, backend `/health` & `/ready`, PostgreSQL (`pgvector`), and Redis connectivity
- [x] Verify live registration, GitHub repository import/sync, semantic search, change impact graph, SAST scan, dependency SBOM, test generation, team analytics, and audit logs

## Phase 15 — Final Delivery
- [x] Complete final delivery report with live URLs, verification evidence, known limitations, and setup guide
