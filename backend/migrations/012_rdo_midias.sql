-- 012_rdo_midias.sql
-- As tabelas rdo_midias, rdo_comentarios e delegacoes_aprovacao já foram criadas
-- em 009_rdos.sql (fazem parte do domínio do RDO base).
-- Esta migration é reservada para índices adicionais ou extensões futuras.
-- Mantida na sequência para não quebrar a numeração.

-- Índice adicional para consultas de mídia por RDO e tipo
CREATE INDEX IF NOT EXISTS idx_midias_rdo_tipo
  ON rdo_midias(rdo_id, tipo)
  WHERE deleted_at IS NULL;

-- Índice para delegações ativas por obra
CREATE INDEX IF NOT EXISTS idx_delegacoes_obra_ativa
  ON delegacoes_aprovacao(obra_id)
  WHERE ativa = true AND revogada_at IS NULL;
