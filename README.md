# DiffSentry — AI-Powered Code Intelligence, Security & Bug Prediction Platform

DiffSentry is an enterprise-grade SaaS platform that analyzes software repositories and pull requests before code reaches production. It combines deterministic static analysis, AST/Tree-sitter structural parsing, pgvector semantic retrieval, OSV supply-chain intelligence, explainable bug/regression prediction, and context-aware LLM reviews with strict evidence validation.

---

## Key Capabilities

1. **Authentication, Organizations & RBAC** — Email/password + GitHub OAuth 2.0, encrypted credential storage, organization isolation, teams, and 4-tier RBAC (`Owner`, `Admin`, `Developer`, `Viewer`).
2. **GitHub Integration & Webhooks** — Repository connection, branch/commit/PR synchronization, signed HMAC-SHA256 webhook verification, event deduplication, and GitHub inline review/check-run publishing.
3. **AI Code Review Engine** — Context-aware PR analysis combining Tree-sitter AST context, pgvector semantic code retrieval, deterministic static analysis, and structured LLM outputs with line-level diff verification (no fabricated lines).
4. **Repository Intelligence** — Incremental AST-aware code chunking, pgvector semantic search, cross-file dependency graphs, and architecture summaries.
5. **Security Intelligence** — Semgrep, Bandit, ESLint security rules, secret scanning, and OSV vulnerability database checks with OWASP mapping and CVE references.
6. **AI Test Generation** — Unit, integration, negative, and regression test generation with interactive editor, export, and isolated container execution support.
7. **Bug & Regression Prediction** — Explainable risk scoring based on git churn, change frequency, complexity, contributor count, historical defects, and dependency coupling.
8. **Change Impact Analysis** — Interactive dependency graph identifying affected modules, functions, APIs, and tests for every pull request.
9. **AI Fix Assistant** — Side-by-side patch previews, alternative fix generation, and safe user-approved export (never auto-merged).
10. **Dependency & Supply-Chain Intelligence** — Manifest parsing, OSV vulnerability matching, license reporting, outdated checks, and CycloneDX/SPDX-compatible SBOM generation.
11. **Review Feedback Loop & Quality Gates** — Developer triage (`Accepted`, `Rejected`, `Fixed`, `False Positive`, `Duplicate`), precision/acceptance metrics, and configurable merge policy gates.
12. **Team Analytics & LLM Observability** — Engineering health trends, token usage, latency, cost estimation, provider fallback, and audit logging.

---

## Technology Stack

- **Frontend:** Next.js (App Router, JavaScript & JSX only — zero TypeScript), React, Tailwind CSS, shadcn/ui-style accessible components, Lucide icons, Recharts, TanStack Query, React Hook Form.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic, REST API (`/api/v1`).
- **Database:** PostgreSQL + `pgvector`.
- **Background Processing:** Redis + Celery.
- **AI & Code Intelligence:** Groq API (OpenAI-compatible client with model fallback), Tree-sitter, Semgrep, Bandit, ESLint, OSV API, entropy/pattern secret scanner.
- **Testing:** Pytest, Jest, React Testing Library, Playwright.
- **Deployment:** Vercel (Frontend), Render (FastAPI API, Celery Worker, Managed PostgreSQL, Managed Redis).

---

## Project Structure

```text
diffsentry/
├── frontend/               # Next.js (JavaScript/JSX) web application
├── backend/                # FastAPI, SQLAlchemy, Alembic, Celery, AI/Security engines
├── .github/workflows/      # CI/CD pipelines
├── docker-compose.yml      # Local full-stack orchestration (Postgres+pgvector, Redis, API, Worker, Web)
├── ARCHITECTURE.md         # Detailed system & database architecture
├── DEVELOPMENT_PLAN.md     # Phased engineering execution plan
├── TASKS.md                # Live milestone and task checklist
├── SECURITY.md             # Security controls, threat model, and reporting policy
└── .env.example            # Environment configuration template
```

---

## Local Setup (Quick Start)

1. Copy `.env.example` to `.env` and populate required secrets.
2. Start infrastructure & services via Docker Compose (recommended) or run backend & frontend locally:
   ```bash
   docker compose up --build
   ```
3. Or run manually:
   - **Backend:**
     ```bash
     cd backend
     python -m venv .venv
     .venv/Scripts/activate   # Windows
     pip install -r requirements.txt
     alembic upgrade head
     uvicorn app.main:app --reload --port 8000
     ```
   - **Celery Worker:**
     ```bash
     cd backend
     celery -A app.workers.celery_app worker --loglevel=info
     ```
   - **Frontend:**
     ```bash
     cd frontend
     npm install
     npm run dev
     ```

See [ARCHITECTURE.md](./ARCHITECTURE.md) and [SECURITY.md](./SECURITY.md) for full details.
