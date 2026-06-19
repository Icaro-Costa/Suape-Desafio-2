-- 014_audit.sql
-- Trilha de auditoria: tabela append-only e trigger automático.
-- ⚠️ audit_lgpd_solicitacoes NÃO está aqui — lgpd_solicitacoes é criada em 022_lgpd.sql.
--    O trigger é criado no final de 022_lgpd.sql, após o CREATE TABLE lgpd_solicitacoes.

CREATE TABLE audit_log (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at    TIMESTAMPTZ DEFAULT now(),
  user_id       UUID REFERENCES public.users(id),   -- NULL para eventos de sistema
  user_role     user_role,
  action        TEXT NOT NULL,
  table_name    TEXT NOT NULL,
  record_id     UUID,
  old_data      JSONB,
  new_data      JSONB,
  ip_address    TEXT,
  user_agent    TEXT
);

CREATE INDEX idx_audit_log_created_at ON audit_log(created_at DESC);
CREATE INDEX idx_audit_log_user_id    ON audit_log(user_id);
CREATE INDEX idx_audit_log_record_id  ON audit_log(record_id);
CREATE INDEX idx_audit_log_action     ON audit_log(action);

-- Trigger automático para todas as tabelas críticas.
-- SECURITY DEFINER SET search_path: impede search_path hijacking.
-- Remove PII (password_hash, mfa_secret, cpf) de old_data/new_data na tabela users.
CREATE OR REPLACE FUNCTION fn_audit_trigger()
RETURNS TRIGGER AS $$
DECLARE
  v_user_id   UUID;
  v_user_role user_role;
BEGIN
  BEGIN
    v_user_id   := current_setting('request.jwt.claim.sub', true)::uuid;
    v_user_role := current_setting('request.jwt.claim.app_role', true)::user_role;
  EXCEPTION WHEN OTHERS THEN
    v_user_id   := NULL;
    v_user_role := NULL;
  END;

  PERFORM set_config('app.audit_allowed', 'true', true);

  INSERT INTO audit_log (user_id, user_role, action, table_name, record_id, old_data, new_data)
  VALUES (
    v_user_id,
    v_user_role,
    TG_OP,
    TG_TABLE_NAME,
    COALESCE(NEW.id, OLD.id),
    CASE
      WHEN TG_OP = 'INSERT' THEN NULL
      WHEN TG_TABLE_NAME = 'users'
        THEN (to_jsonb(OLD) - 'password_hash' - 'mfa_secret' - 'cpf')
      ELSE to_jsonb(OLD)
    END,
    CASE
      WHEN TG_OP = 'DELETE' THEN NULL
      WHEN TG_TABLE_NAME = 'users'
        THEN (to_jsonb(NEW) - 'password_hash' - 'mfa_secret' - 'cpf')
      ELSE to_jsonb(NEW)
    END
  );

  PERFORM set_config('app.audit_allowed', 'false', true);

  RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_catalog;

-- Aplica trigger em todas as tabelas que requerem rastreabilidade
CREATE TRIGGER audit_rdos
  AFTER INSERT OR UPDATE ON rdos
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_obras
  AFTER INSERT OR UPDATE ON obras
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_users
  AFTER INSERT OR UPDATE ON public.users
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_permissoes
  AFTER INSERT OR UPDATE ON user_obra_permissao
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_assinaturas
  AFTER INSERT OR UPDATE ON rdo_assinaturas
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_midias
  AFTER INSERT OR UPDATE ON rdo_midias
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_comentarios
  AFTER INSERT ON rdo_comentarios
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_delegacoes
  AFTER INSERT OR UPDATE ON delegacoes_aprovacao
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_admin_escopo
  AFTER INSERT OR UPDATE ON admin_escopo
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_art_rrt
  AFTER INSERT OR UPDATE ON obra_art_rrt
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_ordens_servico
  AFTER INSERT OR UPDATE ON obra_ordens_servico
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER audit_participantes
  AFTER INSERT OR UPDATE ON obra_participantes
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- audit_lgpd_solicitacoes: criado em 022_lgpd.sql após CREATE TABLE lgpd_solicitacoes
