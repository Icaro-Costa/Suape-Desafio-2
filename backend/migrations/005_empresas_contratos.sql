-- 005_empresas_contratos.sql
-- Tabela de empresas (separada de obras — P1 de separação de entidades).
-- Para o MVP do hackathon, empresa_contratada em obras ainda é TEXT.
-- Esta tabela é a base para a separação futura.

CREATE TABLE empresas (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  razao_social    TEXT NOT NULL,
  nome_fantasia   TEXT,
  cnpj            TEXT UNIQUE,
  responsavel     TEXT,
  email_contato   TEXT,
  telefone        TEXT,
  created_by      UUID REFERENCES public.users(id),
  created_at      TIMESTAMP DEFAULT now(),
  deleted_at      TIMESTAMP DEFAULT NULL
);
