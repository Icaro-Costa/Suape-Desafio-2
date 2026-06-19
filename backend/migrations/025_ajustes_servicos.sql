-- 025_ajustes_servicos.sql
-- Colunas adicionais requeridas pelos módulos de assinaturas e mídias.

-- d4sign_doc_uuid em rdos (para lookup via webhook)
ALTER TABLE rdos
  ADD COLUMN IF NOT EXISTS d4sign_doc_uuid TEXT;

CREATE INDEX IF NOT EXISTS idx_rdos_d4sign ON rdos(d4sign_doc_uuid)
  WHERE d4sign_doc_uuid IS NOT NULL;

-- descricao em rdo_midias (label livre da foto)
ALTER TABLE rdo_midias
  ADD COLUMN IF NOT EXISTS descricao TEXT;

-- pdf_gerado_em em rdo_versoes (timestamp de quando o PDF foi gerado)
ALTER TABLE rdo_versoes
  ADD COLUMN IF NOT EXISTS pdf_gerado_em TIMESTAMPTZ;
