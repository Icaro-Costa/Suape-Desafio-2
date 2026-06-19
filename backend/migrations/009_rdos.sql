-- 009_rdos.sql
-- Tabela principal de RDOs.
-- ⚠️ current_version_id NÃO está aqui — rdo_versoes ainda não existe neste ponto.
--    A FK é adicionada em 010_rdo_versoes.sql via ALTER TABLE.

CREATE TABLE rdos (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id               UUID REFERENCES obras(id) NOT NULL,
  numero_sequencial     INTEGER NOT NULL,
  numero_legivel        TEXT GENERATED ALWAYS AS (lpad(numero_sequencial::text, 3, '0')) STORED,
  data_referencia       DATE NOT NULL,
  status                rdo_status DEFAULT 'rascunho',
  -- Campos padrão do RDO
  atividades_executadas TEXT,
  condicao_climatica    TEXT,
  clima_automatico      JSONB,
  efetivo               JSONB,
  equipamentos          JSONB,
  ocorrencias           TEXT,
  paralisacoes          TEXT,
  nao_conformidades     TEXT,
  comentarios           TEXT,
  campos_extras         JSONB DEFAULT '{}',
  -- Geolocalização (readonly após inserção — bloqueado por trigger)
  latitude              NUMERIC,
  longitude             NUMERIC,
  -- Controle de fluxo
  enviado_revisao_at    TIMESTAMP,
  aprovado_externo_at   TIMESTAMP,
  aprovado_externo_por  UUID REFERENCES public.users(id),
  aprovado_suape_at     TIMESTAMP,
  aprovado_suape_por    UUID REFERENCES public.users(id),
  bloqueado_at          TIMESTAMP,
  finalizado_at         TIMESTAMP,
  reaberto_at           TIMESTAMP,
  reaberto_por          UUID REFERENCES public.users(id),
  justificativa_reabertura TEXT,
  -- Campos adicionais (auto-save, offline, vigência)
  pdf_path              TEXT,
  last_autosave_at      TIMESTAMP,
  autosave_versao       INTEGER DEFAULT 0,
  origem_criacao        TEXT DEFAULT 'online' CHECK (origem_criacao IN ('online', 'offline')),
  is_atrasado           BOOLEAN DEFAULT false,
  -- Constraint: um RDO por dia por obra
  CONSTRAINT unique_rdo_dia UNIQUE (obra_id, data_referencia),
  -- Soft delete
  created_by            UUID REFERENCES public.users(id),
  created_at            TIMESTAMP DEFAULT now(),
  deleted_at            TIMESTAMP DEFAULT NULL,
  deleted_by            UUID REFERENCES public.users(id)
);

CREATE INDEX idx_rdos_obra_status ON rdos(obra_id, status) WHERE deleted_at IS NULL;
CREATE INDEX idx_rdos_data        ON rdos(data_referencia DESC) WHERE deleted_at IS NULL;

-- Comentários e pareceres técnicos
CREATE TABLE rdo_comentarios (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id        UUID REFERENCES rdos(id) NOT NULL,
  user_id       UUID REFERENCES public.users(id) NOT NULL,
  texto         TEXT NOT NULL,
  tipo          TEXT DEFAULT 'comentario'
                CHECK (tipo IN ('comentario', 'parecer_tecnico', 'solicitacao_correcao')),
  created_at    TIMESTAMP DEFAULT now()
);

CREATE INDEX idx_comentarios_rdo ON rdo_comentarios(rdo_id);

-- Mídias do RDO (fotos, vídeos, anexos)
CREATE TABLE rdo_midias (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id        UUID REFERENCES rdos(id) NOT NULL,
  tipo          TEXT NOT NULL CHECK (tipo IN ('foto', 'video', 'anexo')),
  storage_path  TEXT NOT NULL,
  arquivo_hash  TEXT NOT NULL,
  arquivo_size  BIGINT NOT NULL,
  mime_type     TEXT NOT NULL,
  latitude      NUMERIC,
  longitude     NUMERIC,
  capturado_em  TIMESTAMP DEFAULT now(),
  exif_data     JSONB,
  created_by    UUID REFERENCES public.users(id),
  deleted_at    TIMESTAMP DEFAULT NULL,
  deleted_by    UUID REFERENCES public.users(id)
);

CREATE INDEX idx_midias_rdo ON rdo_midias(rdo_id) WHERE deleted_at IS NULL;

-- Delegações de aprovação (por prazo, com justificativa)
CREATE TABLE delegacoes_aprovacao (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  delegante_id    UUID REFERENCES public.users(id) NOT NULL,
  delegado_id     UUID REFERENCES public.users(id) NOT NULL,
  valida_de       TIMESTAMP NOT NULL DEFAULT now(),
  valida_ate      TIMESTAMP NOT NULL,
  motivo          TEXT NOT NULL,
  ativa           BOOLEAN DEFAULT true,
  revogada_at     TIMESTAMP DEFAULT NULL,
  revogada_por    UUID REFERENCES public.users(id),
  created_by      UUID REFERENCES public.users(id) NOT NULL,
  created_at      TIMESTAMP DEFAULT now(),
  UNIQUE (obra_id, delegante_id, delegado_id, valida_de)
);
