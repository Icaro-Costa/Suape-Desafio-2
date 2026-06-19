-- 003_enums.sql
-- Tipos enumerados do sistema

CREATE TYPE user_role AS ENUM (
  'super_admin',
  'admin',
  'gestor',
  'fiscal_suape',
  'fiscal_externo',
  'participante',
  'fornecedor',
  'consulta',
  'auditor'
);

CREATE TYPE rdo_status AS ENUM (
  'rascunho',
  'em_revisao_externo',
  'em_aprovacao_suape',
  'bloqueado',
  'em_assinatura',
  'finalizado',
  'reaberto'
);
