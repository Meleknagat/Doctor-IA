"""Medical knowledge retrieval: ingestion, chunking, embeddings, hybrid search, attribution, versioning.

Embeddings: "hashing" (dependency-free, deterministic feature hashing of word + char n-grams)
or "ollama" (e.g. nomic-embed-text). Search: hybrid of cosine similarity and BM25.
Storage: knowledge_chunks.embedding (JSON). On PostgreSQL, scripts/pgvector.sql adds a
vector column + HNSW index for large corpora.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import KnowledgeChunk, KnowledgeSource
from ..safety.normalize import normalize

DIM = 512
_TOKEN = re.compile(r"[a-z؀-ۿ]{2,}")
_STOP = set(
    "the a an and or of to in on for with is are be by as at this that it its from your you can may if not "
    "le la les des du de et ou un une est sont pour avec dans sur par".split()
)
SEED_DIR = Path(__file__).parent / "seed"


def tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(normalize(text)) if t not in _STOP]


class HashingEmbedder:
    name = "hashing-v1-512"

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            v = np.zeros(DIM, dtype=np.float32)
            toks = tokens(text)
            for t in toks:
                h = int(hashlib.md5(t.encode()).hexdigest()[:8], 16)
                v[h % DIM] += 1.0 if (h >> 9) & 1 else -1.0
                padded = f"#{t}#"
                for i in range(len(padded) - 3):
                    g = padded[i : i + 4]
                    hg = int(hashlib.md5(g.encode()).hexdigest()[:8], 16)
                    v[hg % DIM] += 0.35 if (hg >> 9) & 1 else -0.35
            n = np.linalg.norm(v)
            out.append((v / n).tolist() if n else v.tolist())
        return out


class OllamaEmbedder:
    def __init__(self, url: str, model: str) -> None:
        self.url, self.model = url.rstrip("/"), model
        self.name = f"ollama:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = httpx.post(f"{self.url}/api/embed", json={"model": self.model, "input": texts}, timeout=60)
        r.raise_for_status()
        return r.json()["embeddings"]


@lru_cache
def get_embedder():
    s = get_settings()
    if s.embeddings_provider == "ollama":
        return OllamaEmbedder(s.ollama_url, s.embeddings_model)
    return HashingEmbedder()


def chunk_text(text: str, target: int = 700, overlap: int = 120) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n|(?<=[.!?])\s{2,}", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if len(cur) + len(p) + 1 <= target:
            cur = f"{cur} {p}".strip()
            continue
        if cur:
            chunks.append(cur)
        if len(p) > target:
            sentences = re.split(r"(?<=[.!?])\s+", p)
            cur = ""
            for s in sentences:
                if len(cur) + len(s) + 1 > target and cur:
                    chunks.append(cur)
                    cur = cur[-overlap:] + " " + s
                else:
                    cur = f"{cur} {s}".strip()
        else:
            cur = (chunks[-1][-overlap:] + " " + p).strip() if chunks else p
    if cur:
        chunks.append(cur)
    return chunks


def ingest_document(db: Session, *, publisher: str, title: str, url: str, license: str, text: str,
                    language: str = "en", retrieved_on: str | None = None) -> tuple[KnowledgeSource, str]:
    """Idempotent ingestion with versioning: unchanged content is skipped, changed content bumps version."""
    content_hash = hashlib.sha256(text.encode()).hexdigest()
    existing = db.scalar(select(KnowledgeSource).where(KnowledgeSource.url == url))
    if existing and existing.content_hash == content_hash:
        return existing, "unchanged"
    embedder = get_embedder()
    chunks = chunk_text(text)
    vectors = embedder.embed([f"{title}. {c}" for c in chunks])
    if existing:
        db.query(KnowledgeChunk).filter(KnowledgeChunk.source_id == existing.id).delete()
        existing.content_hash, existing.version = content_hash, existing.version + 1
        existing.retrieved_on = retrieved_on or date.today().isoformat()
        existing.title, src, status = title, existing, "updated"
    else:
        src = KnowledgeSource(publisher=publisher, title=title, url=url, license=license, language=language,
                              retrieved_on=retrieved_on or date.today().isoformat(), content_hash=content_hash)
        db.add(src)
        db.flush()
        status = "created"
    for i, (c, v) in enumerate(zip(chunks, vectors)):
        db.add(KnowledgeChunk(source_id=src.id, ordinal=i, text=c, embedding=v, embedding_model=embedder.name))
    db.commit()
    _index_cache.clear()
    return src, status


@dataclass
class Hit:
    chunk_id: str
    source_id: str
    title: str
    url: str
    publisher: str
    license: str
    retrieved_on: str
    text: str
    score: float


_index_cache: dict[str, object] = {}


def _load_index(db: Session):
    if "rows" in _index_cache:
        return _index_cache["rows"], _index_cache["matrix"], _index_cache["bm25"]
    rows = db.execute(
        select(KnowledgeChunk, KnowledgeSource).join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
    ).all()
    matrix = np.array([r[0].embedding for r in rows], dtype=np.float32) if rows else np.zeros((0, DIM), dtype=np.float32)
    docs = [Counter(tokens(f"{r[1].title} {r[0].text}")) for r in rows]
    df = Counter(t for d in docs for t in d)
    avgdl = (sum(sum(d.values()) for d in docs) / len(docs)) if docs else 1.0
    bm25 = (docs, df, avgdl)
    _index_cache.update(rows=rows, matrix=matrix, bm25=bm25)
    return rows, matrix, bm25


def _bm25_scores(query_toks: list[str], bm25, k1: float = 1.4, b: float = 0.75) -> np.ndarray:
    docs, df, avgdl = bm25
    n = len(docs)
    scores = np.zeros(n, dtype=np.float32)
    for i, d in enumerate(docs):
        dl = sum(d.values()) or 1
        s = 0.0
        for t in query_toks:
            if t not in d:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            tf = d[t]
            s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avgdl))
        scores[i] = s
    return scores


def search(db: Session, query: str, k: int = 4, min_score: float = 0.08) -> list[Hit]:
    rows, matrix, bm25 = _load_index(db)
    if not rows:
        return []
    q_vec = np.array(get_embedder().embed([query])[0], dtype=np.float32)
    cos = matrix @ q_vec
    bm = _bm25_scores(tokens(query), bm25)
    bm_norm = bm / bm.max() if bm.max() > 0 else bm
    score = 0.5 * np.clip(cos, 0, 1) + 0.5 * bm_norm
    order = np.argsort(-score)
    hits, seen_sources = [], set()
    top = float(score[order[0]]) if len(order) else 0.0
    for idx in order:
        if score[idx] < max(min_score, 0.55 * top) or len(hits) >= k:
            break
        chunk, src = rows[idx]
        if src.id in seen_sources:  # one chunk per source for diversity
            continue
        seen_sources.add(src.id)
        hits.append(Hit(chunk.id, src.id, src.title, src.url, src.publisher, src.license, src.retrieved_on, chunk.text, float(score[idx])))
    return hits


def load_seed(db: Session) -> dict:
    """Load the bundled MedlinePlus seed (public-domain health-topic summaries, attribution kept)."""
    path = SEED_DIR / "medlineplus_topics.json"
    if not path.exists():
        return {"loaded": 0, "reason": "seed file missing; run scripts/fetch_medlineplus.py"}
    data = json.loads(path.read_text(encoding="utf-8"))
    stats = Counter()
    for doc in data["documents"]:
        _, status = ingest_document(
            db, publisher=data["publisher"], title=doc["title"], url=doc["url"], license=data["license"],
            text=doc["summary"], language="en", retrieved_on=data["retrieved_on"],
        )
        stats[status] += 1
    return dict(stats)
