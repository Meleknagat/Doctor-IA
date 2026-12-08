-- pgvector for MEDVERSE knowledge retrieval (PostgreSQL 15+ with the pgvector extension).
-- Mounted into the db container's init directory: on first start only the extension is created
-- (the tables do not exist yet). Run it again after the API has started once to add the column
-- and index:   docker compose exec db psql -U medverse -d medverse -f /docker-entrypoint-initdb.d/10-pgvector.sql
-- Idempotent.
--
-- Status: the API's search (app/rag/core.py) still ranks chunks in-process (cosine + BM25 over all
-- rows), which is fast for the bundled corpus (hundreds of chunks). This column and HNSW index are the
-- prepared path for large corpora; the SQL-side query is not wired in yet (see docs/KNOWN_LIMITATIONS.md).

CREATE EXTENSION IF NOT EXISTS vector;

DO $$
BEGIN
  IF to_regclass('public.knowledge_chunks') IS NOT NULL THEN
    -- 512 = dimension of the built-in "hashing-v1-512" embedder; change if EMBEDDINGS_PROVIDER differs
    ALTER TABLE knowledge_chunks ADD COLUMN IF NOT EXISTS embedding_vec vector(512);
    UPDATE knowledge_chunks
       SET embedding_vec = embedding::vector
     WHERE embedding_vec IS NULL AND embedding_model = 'hashing-v1-512';
    CREATE INDEX IF NOT EXISTS knowledge_chunks_embedding_hnsw
      ON knowledge_chunks USING hnsw (embedding_vec vector_cosine_ops);
  END IF;
END $$;
