-- 006_obras.sql
-- Obras e entidades relacionadas: aditivos, ART/RRT, ordens de serviço,
-- documentos técnicos e configuração de campos do RDO por obra.

CREATE TABLE obras (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  numero_contrato       TEXT NOT NULL UNIQUE,
  objeto_contratual     TEXT NOT NULL,
  empresa_contratada    TEXT NOT NULL,
  responsavel_empresa   TEXT NOT NULL,
  fiscal_suape_id       UUID REFERENCES public.users(id),
  fiscal_externo_id     UUID REFERENCES public.users(id),
  data_inicio           DATE,
  data_fim              DATE,
  vigencia_prazo        DATE,
  -- Dados técnicos
  art_rrt               TEXT,
  ordem_servico         TEXT,
  -- Vigência
  vigencia_status       TEXT DEFAULT 'ativa'
                        CHECK (vigencia_status IN ('ativa', 'expirada', 'encerrada_manualmente')),
  bloqueada_por         UUID REFERENCES public.users(id),
  bloqueada_at          TIMESTAMP,
  -- Soft delete
  created_by            UUID REFERENCES public.users(id),
  created_at            TIMESTAMP DEFAULT now(),
  deleted_at            TIMESTAMP DEFAULT NULL,
  deleted_by            UUID REFERENCES public.users(id)
);

CREATE INDEX idx_obras_vigencia ON obras(vigencia_status) WHERE deleted_at IS NULL;

-- Aditivos de contrato
CREATE TABLE obra_aditivos (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  descricao     TEXT NOT NULL,
  nova_vigencia DATE,
  valor_aditivo NUMERIC,
  created_by    UUID REFERENCES public.users(id),
  created_at    TIMESTAMP DEFAULT now()
);

-- ART/RRT como entidade estruturada
CREATE TABLE obra_art_rrt (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id             UUID REFERENCES obras(id) NOT NULL,
  tipo                TEXT NOT NULL CHECK (tipo IN ('ART', 'RRT')),
  numero_registro     TEXT NOT NULL,
  engenheiro_nome     TEXT NOT NULL,
  conselho_tipo       TEXT NOT NULL CHECK (conselho_tipo IN ('CREA', 'CAU')),
  conselho_numero     TEXT NOT NULL,
  conselho_uf         CHAR(2) NOT NULL,
  especialidade       TEXT,
  data_emissao        DATE NOT NULL,
  data_validade       DATE,
  storage_path        TEXT,
  created_by          UUID REFERENCES public.users(id),
  created_at          TIMESTAMP DEFAULT now(),
  deleted_at          TIMESTAMP DEFAULT NULL,
  deleted_by          UUID REFERENCES public.users(id)
);

-- Ordens de Serviço
CREATE TABLE obra_ordens_servico (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  numero_os       TEXT NOT NULL,
  descricao       TEXT NOT NULL,
  data_emissao    DATE NOT NULL,
  data_inicio     DATE,
  data_fim        DATE,
  valor           NUMERIC,
  status          TEXT DEFAULT 'ativa' CHECK (status IN ('ativa', 'concluida', 'cancelada')),
  created_by      UUID REFERENCES public.users(id),
  created_at      TIMESTAMP DEFAULT now(),
  deleted_at      TIMESTAMP DEFAULT NULL
);

-- Documentos técnicos vinculados à obra
CREATE TABLE obra_documentos (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  nome          TEXT NOT NULL,
  tipo          TEXT,
  storage_path  TEXT NOT NULL,
  created_by    UUID REFERENCES public.users(id),
  created_at    TIMESTAMP DEFAULT now(),
  deleted_at    TIMESTAMP DEFAULT NULL,
  deleted_by    UUID REFERENCES public.users(id)
);

-- Configuração de campos do RDO por obra
CREATE TABLE obra_campos_config (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  campo_nome      TEXT NOT NULL,
  campo_label     TEXT NOT NULL,
  campo_tipo      TEXT NOT NULL,    -- text, number, select, boolean, foto, video
  obrigatorio     BOOLEAN DEFAULT false,
  visivel         BOOLEAN DEFAULT true,
  ordem           INTEGER DEFAULT 0,
  opcoes          JSONB,
  created_by      UUID REFERENCES public.users(id),
  updated_at      TIMESTAMP DEFAULT now()
);

CREATE INDEX idx_obra_campos_obra ON obra_campos_config(obra_id);
