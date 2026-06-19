-- 013_upload.sql
-- Sessões de upload multipart para vídeos grandes.
-- Chunks são gravados em Storage temporário e montados pelo worker Celery.

CREATE TABLE upload_chunks_sessao (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          UUID REFERENCES public.users(id) NOT NULL,
  rdo_id           UUID REFERENCES rdos(id) NOT NULL,
  filename         TEXT NOT NULL,
  total_chunks     INTEGER NOT NULL,
  chunk_size       INTEGER NOT NULL,
  total_bytes      INTEGER NOT NULL,
  chunks_recebidos INTEGER DEFAULT 0,
  storage_temp     TEXT,
  concluido        BOOLEAN DEFAULT false,
  criado_at        TIMESTAMP DEFAULT now(),
  expira_at        TIMESTAMP DEFAULT now() + INTERVAL '24 hours'
);

CREATE INDEX idx_upload_sessao_user ON upload_chunks_sessao(user_id) WHERE NOT concluido;

-- Chunks individuais — UNIQUE (upload_id, numero) garante idempotência de reenvio
CREATE TABLE upload_chunks (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  upload_id   UUID REFERENCES upload_chunks_sessao(id) NOT NULL,
  numero      INTEGER NOT NULL,
  checksum    TEXT,
  recebido_at TIMESTAMP DEFAULT now(),
  UNIQUE (upload_id, numero)
);
