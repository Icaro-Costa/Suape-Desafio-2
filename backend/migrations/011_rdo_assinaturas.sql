-- 011_rdo_assinaturas.sql
-- Assinaturas eletrônicas (vinculadas à versão, não ao RDO diretamente) e
-- tabela de idempotência para webhooks D4Sign / Gov.br.

CREATE TABLE rdo_assinaturas (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id              UUID REFERENCES rdos(id) NOT NULL,
  rdo_versao_id       UUID REFERENCES rdo_versoes(id) NOT NULL,
  user_id             UUID REFERENCES public.users(id) NOT NULL,
  mecanismo           TEXT NOT NULL CHECK (mecanismo IN ('govbr', 'd4sign', 'certificado_digital')),
  status              TEXT DEFAULT 'pendente'
                      CHECK (status IN ('pendente', 'assinado', 'invalidado', 'cancelado')),
  assinado_at         TIMESTAMPTZ,
  d4sign_documento_id TEXT,
  d4sign_signer_uuid  TEXT,
  hash_documento      TEXT,
  envelope_assinado   JSONB,
  -- Invalidação (reabertura ou cancelamento D4Sign)
  invalidado_at       TIMESTAMPTZ,
  invalidado_por      UUID REFERENCES public.users(id),
  motivo_invalidacao  TEXT
);

-- Um usuário só pode ter uma assinatura ativa por versão
-- (status='invalidado' ou 'cancelado' são excluídos — permite recriar após reabertura)
CREATE UNIQUE INDEX uq_assinatura_versao_usuario
  ON rdo_assinaturas(rdo_versao_id, user_id)
  WHERE status NOT IN ('invalidado', 'cancelado');

CREATE INDEX idx_assinaturas_versao ON rdo_assinaturas(rdo_versao_id, status);
CREATE INDEX idx_assinaturas_d4sign ON rdo_assinaturas(d4sign_documento_id) WHERE d4sign_documento_id IS NOT NULL;

-- Trigger: valida que rdo_versao_id pertence ao mesmo rdo_id
CREATE OR REPLACE FUNCTION fn_check_assinatura_versao_rdo()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM rdo_versoes WHERE id = NEW.rdo_versao_id AND rdo_id = NEW.rdo_id
  ) THEN
    RAISE EXCEPTION 'rdo_versao_id % não pertence ao rdo_id %', NEW.rdo_versao_id, NEW.rdo_id
      USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER check_assinatura_versao_rdo
  BEFORE INSERT OR UPDATE ON rdo_assinaturas
  FOR EACH ROW EXECUTE FUNCTION fn_check_assinatura_versao_rdo();

-- Idempotência de webhooks — impede reprocessamento do mesmo evento
CREATE TABLE signature_webhook_events (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  provider        TEXT NOT NULL CHECK (provider IN ('d4sign', 'govbr')),
  event_id        TEXT NOT NULL,
  payload_hash    TEXT NOT NULL,
  rdo_versao_id   UUID REFERENCES rdo_versoes(id),
  received_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at    TIMESTAMPTZ,
  status          TEXT DEFAULT 'pendente'
                  CHECK (status IN ('pendente', 'processado', 'erro', 'ignorado')),
  erro_detalhe    TEXT,
  UNIQUE (provider, event_id)
);
