-- 026_permissoes_extra.sql
-- Permite ao super_admin (ou a quem ele delegar via 'gerenciar_permissoes')
-- conceder ou revogar capacidades específicas por usuário, independente do
-- cargo (role) padrão. Valores: true (concede), false (revoga mesmo que o
-- cargo padrão permita), ausente (usa o padrão do cargo).

ALTER TABLE public.users
  ADD COLUMN IF NOT EXISTS permissoes_extra JSONB NOT NULL DEFAULT '{}'::jsonb;
