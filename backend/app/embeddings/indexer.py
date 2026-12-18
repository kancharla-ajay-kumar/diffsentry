import hashlib
import math
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.intelligence import CodeEmbedding, FileMetric, RepositoryMetric
from app.services.ast_analyzer import analyze_source_code

EMBED_DIM = 384


def compute_text_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    """
    Deterministic normalized 384-dim semantic embedding using token & character-trigram feature hashing.
    Enables zero-dependency local semantic search with pgvector cosine similarity.
    """
    vec = [0.0] * dim
    tokens = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{1,}", text.lower())
    if not tokens:
        return vec

    features: list[str] = []
    for tok in tokens[:500]:
        features.append(tok)
        # Split camelCase / snake_case parts for better semantic recall
        for part in re.split(r"_|(?=[A-Z])", tok):
            if len(part) >= 2:
                features.append(part.lower())

    for feat in features:
        h = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if (h[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [round(x / norm, 6) for x in vec]
    return vec


def cosine_similarity(a: Any, b: Any) -> float:
    if a is None or b is None:
        return 0.0
    if len(a) == 0 or len(b) == 0 or len(a) != len(b):
        return 0.0
    dot = sum(float(x) * float(y) for x, y in zip(a, b))
    na = math.sqrt(sum(float(x) * float(x) for x in a))
    nb = math.sqrt(sum(float(y) * float(y) for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def index_repository_files(
    db: Session,
    *,
    organization_id: str,
    repository_id: str,
    files: dict[str, str],
) -> dict[str, int]:
    """Incrementally index repository source files into CodeEmbedding and FileMetric."""
    indexed_files = 0
    skipped_files = 0
    chunks_created = 0
    total_loc = 0

    for file_path, content in files.items():
        if not content or len(content) > 250_000:
            continue

        analysis = analyze_source_code(file_path, content)
        total_loc += analysis.loc

        existing_metric = (
            db.query(FileMetric)
            .filter(
                FileMetric.repository_id == repository_id,
                FileMetric.file_path == file_path,
            )
            .first()
        )
        if existing_metric and existing_metric.content_sha256 == analysis.content_sha256:
            skipped_files += 1
            continue

        if existing_metric:
            existing_metric.language = analysis.language
            existing_metric.loc = analysis.loc
            existing_metric.complexity_score = analysis.complexity_score
            existing_metric.dependencies_json = analysis.dependencies
            existing_metric.symbols_json = [
                {"name": s.name, "type": s.symbol_type, "start_line": s.start_line, "end_line": s.end_line}
                for s in analysis.symbols
            ]
            existing_metric.content_sha256 = analysis.content_sha256
        else:
            db.add(
                FileMetric(
                    organization_id=organization_id,
                    repository_id=repository_id,
                    file_path=file_path,
                    language=analysis.language,
                    loc=analysis.loc,
                    complexity_score=analysis.complexity_score,
                    dependencies_json=analysis.dependencies,
                    symbols_json=[
                        {"name": s.name, "type": s.symbol_type, "start_line": s.start_line, "end_line": s.end_line}
                        for s in analysis.symbols
                    ],
                    content_sha256=analysis.content_sha256,
                )
            )

        # Replace embeddings only for changed file
        db.query(CodeEmbedding).filter(
            CodeEmbedding.repository_id == repository_id,
            CodeEmbedding.file_path == file_path,
        ).delete()

        if analysis.symbols:
            for sym in analysis.symbols[:30]:
                emb = compute_text_embedding(f"{file_path} {sym.name}\n{sym.code}")
                db.add(
                    CodeEmbedding(
                        organization_id=organization_id,
                        repository_id=repository_id,
                        file_path=file_path,
                        symbol_name=sym.name,
                        symbol_type=sym.symbol_type,
                        start_line=sym.start_line,
                        end_line=sym.end_line,
                        content_sha256=analysis.content_sha256,
                        content=sym.code[:4000],
                        embedding=emb,
                    )
                )
                chunks_created += 1
        else:
            lines = content.splitlines()
            for idx in range(0, min(len(lines), 600), 60):
                chunk_text = "\n".join(lines[idx : idx + 60])
                emb = compute_text_embedding(f"{file_path}\n{chunk_text}")
                db.add(
                    CodeEmbedding(
                        organization_id=organization_id,
                        repository_id=repository_id,
                        file_path=file_path,
                        symbol_name=None,
                        symbol_type="chunk",
                        start_line=idx + 1,
                        end_line=min(len(lines), idx + 60),
                        content_sha256=analysis.content_sha256,
                        content=chunk_text[:4000],
                        embedding=emb,
                    )
                )
                chunks_created += 1

        indexed_files += 1

    # Update repository summary metrics
    all_metrics = db.query(FileMetric).filter(FileMetric.repository_id == repository_id).all()
    repo_metric = db.query(RepositoryMetric).filter(RepositoryMetric.repository_id == repository_id).first()
    langs = {}
    for fm in all_metrics:
        if fm.language:
            langs[fm.language] = langs.get(fm.language, 0) + 1
    top_langs = ", ".join(f"{k} ({v})" for k, v in sorted(langs.items(), key=lambda x: -x[1])[:4]) or "unknown"
    summary = (
        f"Indexed {len(all_metrics)} source files ({sum(f.loc for f in all_metrics)} LOC). "
        f"Primary languages: {top_langs}."
    )
    if repo_metric:
        repo_metric.total_files = len(all_metrics)
        repo_metric.total_loc = sum(f.loc for f in all_metrics)
        repo_metric.architecture_summary = summary
    else:
        db.add(
            RepositoryMetric(
                organization_id=organization_id,
                repository_id=repository_id,
                total_files=len(all_metrics),
                total_loc=sum(f.loc for f in all_metrics),
                architecture_summary=summary,
            )
        )

    db.commit()
    return {
        "indexed_files": indexed_files,
        "skipped_files": skipped_files,
        "chunks_created": chunks_created,
    }


def semantic_search_code(
    db: Session,
    *,
    organization_id: str,
    repository_id: Optional[str],
    query: str,
    limit: int = 8,
    exclude_files: Optional[set[str]] = None,
) -> list[dict]:
    query_vec = compute_text_embedding(query)
    q = db.query(CodeEmbedding).filter(CodeEmbedding.organization_id == organization_id)
    if repository_id:
        q = q.filter(CodeEmbedding.repository_id == repository_id)

    dialect_name = db.bind.dialect.name if db.bind else ""
    if dialect_name == "postgresql":
        try:
            import sqlalchemy as sa
            from pgvector.sqlalchemy import Vector
            rows = (
                q.order_by(sa.cast(CodeEmbedding.embedding, Vector(EMBED_DIM)).cosine_distance(query_vec))
                .limit(max(limit * 4, 32))
                .all()
            )
        except Exception:
            db.rollback()
            rows = q.limit(600).all()
    else:
        rows = q.limit(600).all()

    scored = []
    for row in rows:
        if exclude_files and row.file_path in exclude_files:
            continue
        emb = [] if row.embedding is None else row.embedding
        score = cosine_similarity(query_vec, emb)
        scored.append(
            {
                "id": row.id,
                "file_path": row.file_path,
                "symbol_name": row.symbol_name,
                "symbol_type": row.symbol_type,
                "start_line": row.start_line,
                "end_line": row.end_line,
                "score": round(score, 4),
                "content": row.content[:1200],
            }
        )
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:limit]
