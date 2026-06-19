-- 010_rdo_versoes.sql
-- Versões imutáveis do RDO (uma por ciclo de aprovação/bloqueio) e
-- histórico de etapas e decisões.
-- Ao final: adiciona current_version_id em rdos (FK para rdo_versoes).

CREATE TABLE rdo_versoes (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id              UUID REFERENCES rdos(id) NOT NULL,
  numero_versao       INTEGER NOT NULL DEFAULT 1,
  snapshot_json       JSONB NOT NULL,
  snapshot_hash       TEXT NOT NULL,
  pdf_base_path       TEXT,
  pdf_base_hash       TEXT,
  pdf_assinado_path   TEXT,
  pdf_assinado_hash   TEXT,
  bloqueado_em        TIMESTAMPTZ NOT NULL DEFAULT now(),
  bloqueado_por       UUID REFERENCES public.users(id) NOT NULL,
  status              TEXT DEFAULT 'em_assinatura'
                      CHECK (status IN ('em_assinatura', 'finalizado', 'invalidado')),
  finalizado_em       TIMESTAMPTZ,
  invalidado_em       TIMESTAMPTZ,
  invalidado_por      UUID REFERENCES public.users(id),
  motivo_invalidacao  TEXT,
  UNIQUE (rdo_id, numero_versao)
);

CREATE INDEX idx_rdo_versoes_rdo_id ON rdo_versoes(rdo_id, numero_versao DESC);

-- Histórico de etapas e decisões do RDO.
-- user_id é nullable para permitir ações de sistema (webhooks, Celery).
-- actor_type distingue ações humanas de eventos sistêmicos.
CREATE TABLE rdo_etapas (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id          UUID REFERENCES rdos(id) NOT NULL,
  rdo_versao_id   UUID REFERENCES rdo_versoes(id),
  etapa           TEXT NOT NULL CHECK (etapa IN (
                    'envio_revisao',
                    'aprovacao_externo',
                    'reprovacao_externo',
                    'aprovacao_suape',
                    'reprovacao_suape',
                    'bloqueio',
                    'assinatura_coletada',
                    'finalizacao',
                    'reabertura',
                    'cancelamento_assinatura',
                    'exclusao'
                  )),
  decisao         TEXT NOT NULL CHECK (decisao IN ('aprovado', 'reprovado', 'pendente', 'concluido', 'cancelado', 'excluido')),
  user_id         UUID REFERENCES public.users(id),  -- NULL para ações de sistema
  role_na_obra    user_role,                          -- NULL para ações de sistema
  actor_type      TEXT DEFAULT 'user' CHECK (actor_type IN ('user', 'system')),
  comentario      TEXT,
  registrado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
  ip_address      TEXT,
  user_agent      TEXT
);

CREATE INDEX idx_rdo_etapas_rdo_id ON rdo_etapas(rdo_id, registrado_em DESC);

-- Adiciona current_version_id em rdos agora que rdo_versoes existe
ALTER TABLE rdos
  ADD COLUMN current_version_id UUID REFERENCES rdo_versoes(id);
