-- 028_ajustes_lgpd.sql
-- Alinha lgpd_solicitacoes com as colunas usadas em lgpd/service.py,
-- lgpd/router.py e workers/tasks_lgpd.py (escritos com nomes diferentes
-- dos da migration 022).

ALTER TABLE lgpd_solicitacoes DROP CONSTRAINT IF EXISTS lgpd_solicitacoes_tipo_check;
ALTER TABLE lgpd_solicitacoes RENAME COLUMN tipo TO tipo_solicitacao;
ALTER TABLE lgpd_solicitacoes ADD CONSTRAINT lgpd_solicitacoes_tipo_solicitacao_check
  CHECK (tipo_solicitacao IN ('exclusao', 'portabilidade', 'retificacao', 'oposicao'));

ALTER TABLE lgpd_solicitacoes RENAME COLUMN descricao TO justificativa;
ALTER TABLE lgpd_solicitacoes ALTER COLUMN email_solicitante DROP NOT NULL;
ALTER TABLE lgpd_solicitacoes ADD COLUMN IF NOT EXISTS dados_exportados JSONB;
ALTER TABLE lgpd_solicitacoes ADD COLUMN IF NOT EXISTS concluido_em TIMESTAMP;
