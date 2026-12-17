# DiffSentry — System Architecture

## 1. High-Level Architecture

DiffSentry follows a modular, multi-tenant, event-driven SaaS architecture with strict organization-level isolation:

```text
+-------------------+       HTTPS / REST       +------------------------+
|   Next.js (JSX)   | <----------------------> |   FastAPI Backend      |
|  Vercel Frontend  |   Cookies / Bearer JWT   |   (Render Web Service) |
+-------------------+                          +-----------+------------+
                                                           |
          +------------------------------------------------+-----------------------------------+
          |                                                |                                   |
          v                                                v                                   v
+-------------------+                          +------------------------+          +-------------------+
|  PostgreSQL +     |                          |   Redis Broker &       |          |  GitHub API &     |
|  pgvector         |                          |   Rate-Limit / Cache   |          |  Signed Webhooks  |
+-------------------+                          +-----------+------------+          +-------------------+
                                                           |
                                                           v
                                               +------------------------+
                                               |   Celery Workers       |
                                               |  - PR AI Review        |
                                               |  - Security Scan       |
                                               |  - Repo Indexing       |
                                               |  - Prediction & Impact |
                                               |  - OSV & SBOM Sync     |
                                               +-----------+------------+
                                                           |
                                    +----------------------+----------------------+
                                    |                                             |
                                    v                                             v
                        +------------------------+                    +------------------------+
                        |  Static & AST Engines  |                    |  LLM Provider Layer    |
                        |  Tree-sitter, Semgrep, |                    |  Groq / OpenAI-compat  |
                        |  Bandit, Secrets, OSV  |                    |  Strict JSON + Retry   |
                        +------------------------+                    +------------------------+
```

---

## 2. Multi-Tenant Data & Authorization Model

Every domain object (repositories, pull requests, findings, predictions, policies, analytics, audit logs) is scoped to an `Organization`.

- **RBAC Roles:**
  - `owner`: Full organization control, billing/settings, member/team management, repository connections, policy configuration, destructive deletes.
  - `admin`: Team & member management (excluding owner transfer), repository connections, policy updates, review execution, triage.
  - `developer`: Trigger reviews, inspect code/security findings, generate tests/patches, submit finding feedback.
  - `viewer`: Read-only access to dashboards, findings, analytics, and reports.
- **Database Isolation:** All queries filter by `organization_id` validated against `OrganizationMember` membership for the authenticated `User`.
- **Credential Protection:** GitHub OAuth access tokens and installation tokens are encrypted at rest using Fernet symmetric encryption (`TOKEN_ENCRYPTION_KEY`) before persistence.

---

## 3. Core Processing Pipelines

### 3.1 Pull Request AI Review Pipeline
1. **Webhook Ingestion (`POST /api/v1/webhooks/github`):** Verifies `X-Hub-Signature-256` using constant-time HMAC comparison (`hmac.compare_digest`), checks `X-GitHub-Delivery` for idempotent deduplication in `webhook_events`, and enqueues a Celery job.
2. **Context Assembly:** Fetches PR metadata, commits, changed files, unified diff patches, surrounding lines, and Tree-sitter AST symbols; queries `code_embeddings` (pgvector cosine similarity) for related cross-file functions.
3. **Deterministic Static & Security Pre-Pass:** Runs Semgrep, Bandit, ESLint checks, secret scanning, and OSV dependency scanning on changed files and manifests. Findings from deterministic tools are tagged `source_type="static_analysis"` or `"security_scanner"`.
4. **Prompt-Injection-Hardened LLM Review:** Untrusted repository code, commit messages, and PR bodies are wrapped in strict XML-delimited untrusted data blocks with explicit system instructions ignoring directives inside code. Requests structured JSON output via Groq/OpenAI-compatible client with retry & fallback model handling.
5. **Evidence & Line Validation:** Every LLM finding is verified against the actual PR diff hunks and file contents. Unverified line numbers or mismatched code evidence are flagged/adjusted or dropped rather than fabricated. Static and AI findings are deduplicated.
6. **Persistence & Publishing:** Saves `Review` + `ReviewFinding` + `SecurityFinding` + `AIUsageMetric` records, evaluates `QualityGatePolicy` rules, optionally posts validated inline GitHub review comments and check run status, and creates `Notification` events.

### 3.2 Repository Intelligence & Incremental Indexing
- Files are hashed (`sha256`). Unchanged files are skipped during incremental re-indexing.
- Tree-sitter parses functions, classes, imports, and call/dependency edges (`FileMetric`, dependency graph edges).
- Code chunks are embedded into `CodeEmbedding` (`pgvector` `Vector(384)`) for fast semantic retrieval.

### 3.3 Explainable Bug & Regression Prediction
- Computes file-level and PR-level risk scores `[0, 100]` using weighted, inspectable signals:
  - Code churn (additions + deletions), commit frequency, author dispersion, cyclomatic/AST complexity, historical bug-fix commit ratio, and dependency fan-in/fan-out.
- Returns per-factor contribution breakdowns so every risk score is transparent and explainable.

### 3.4 Isolated Test Execution Policy
- Untrusted repository tests are never executed directly on the API or worker host without sandbox isolation.
- When `ENABLE_SANDBOXED_TEST_EXECUTION=true` and container runtime is available, execution runs inside ephemeral, network-disabled, memory/CPU-capped containers (`--network none --read-only`). Otherwise, DiffSentry generates and validates test syntax/preview safely without executing untrusted code on host.

---

## 4. Database Schema Overview

Normalized SQLAlchemy models managed via Alembic migrations:
- Identity & Access: `users`, `organizations`, `organization_members`, `teams`, `audit_logs`
- GitHub & Codebase: `repository_connections`, `repositories`, `pull_requests`, `pull_request_commits`, `changed_files`, `code_embeddings`, `file_metrics`, `repository_metrics`
- Analysis & Intelligence: `reviews`, `review_findings`, `security_findings`, `generated_tests`, `bug_predictions`, `dependency_records`, `sbom_records`
- Governance & Observability: `review_feedback`, `quality_gate_policies`, `notifications`, `webhook_events`, `background_jobs`, `ai_usage_metrics`, `model_evaluation_records`
