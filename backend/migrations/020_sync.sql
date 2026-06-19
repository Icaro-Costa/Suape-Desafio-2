-- 020_sync.sql
-- Fila de sincronização offline — espelho do IndexedDB local do dispositivo.
-- Índice parcial UNIQUE evita reprocessamento da mesma ação offline.

CREATE TABLE sync_queue (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID REFERENCES public.users(id) NOT NULL,
  dispositivo_id  TEXT NOT NULL,
  local_id        TEXT NOT NULL,
  operacao        TEXT NOT NULL CHECK (operacao IN ('CREATE', 'UPDATE', 'DELETE')),
  tabela          TEXT NOT NULL,
  payload         JSONB NOT NULL,
  criado_local_at TIMESTAMP NOT NULL,
  sincronizado_at TIMESTAMP DEFAULT NULL,
  server_id       UUID,
  status          TEXT DEFAULT 'pendente'
                  CHECK (status IN ('pendente', 'processado', 'conflito', 'erro')),
  erro_detalhe    TEXT
);

-- Garante idempotência: mesma ação offline só entra uma vez
CREATE UNIQUE INDEX uq_sync_queue_local
  ON sync_queue(user_id, dispositivo_id, local_id);

CREATE INDEX idx_sync_queue_user ON sync_queue(user_id, status) WHERE status = 'pendente';
