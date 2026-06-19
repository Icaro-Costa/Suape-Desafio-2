-- 017_rls.sql
-- Row Level Security: role suape_api, funções auxiliares e todas as policies.
-- suape_api é o role da aplicação — não é superusuário, não bypassa RLS.
-- FORCE ROW LEVEL SECURITY força o owner da tabela a obedecer as policies.
--
-- ⚠️ NUNCA versione senha do role em migration.
--    Após rodar esta migration, defina a senha externamente:
--    psql $DATABASE_URL -c "ALTER ROLE suape_api PASSWORD '$SUAPE_API_PASSWORD'"

CREATE ROLE suape_api NOINHERIT LOGIN;
GRANT CONNECT ON DATABASE postgres TO suape_api;
GRANT USAGE ON SCHEMA public TO suape_api;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO suape_api;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO suape_api;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE ON TABLES TO suape_api;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO suape_api;

-- ─────────────────────────────────────────────────────────────────────────────
-- Habilita e força RLS em todas as tabelas protegidas
-- ─────────────────────────────────────────────────────────────────────────────
ALTER TABLE public.users             ENABLE ROW LEVEL SECURITY;
ALTER TABLE obras                    ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdos                     ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_midias               ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_comentarios          ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_assinaturas          ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_versoes              ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_etapas               ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log                ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_obra_permissao      ENABLE ROW LEVEL SECURITY;
ALTER TABLE admin_escopo             ENABLE ROW LEVEL SECURITY;
ALTER TABLE delegacoes_aprovacao     ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.users             FORCE ROW LEVEL SECURITY;
ALTER TABLE obras                    FORCE ROW LEVEL SECURITY;
ALTER TABLE rdos                     FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_midias               FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_comentarios          FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_assinaturas          FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_versoes              FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_etapas               FORCE ROW LEVEL SECURITY;
ALTER TABLE audit_log                FORCE ROW LEVEL SECURITY;
ALTER TABLE user_obra_permissao      FORCE ROW LEVEL SECURITY;
ALTER TABLE admin_escopo             FORCE ROW LEVEL SECURITY;
ALTER TABLE delegacoes_aprovacao     FORCE ROW LEVEL SECURITY;

-- ─────────────────────────────────────────────────────────────────────────────
-- Funções auxiliares de autorização
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION usuario_tem_acesso_obra(p_obra_id UUID)
RETURNS BOOLEAN AS $$
  SELECT EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id   = auth.uid()
      AND uop.obra_id   = p_obra_id
      AND uop.revoked_at IS NULL
      AND (
        uop.role != 'participante'
        OR EXISTS (
          SELECT 1 FROM obra_participantes op
          WHERE op.obra_id        = p_obra_id
            AND op.user_id        = auth.uid()
            AND op.pode_visualizar = true
            AND op.revoked_at     IS NULL
        )
      )
  );
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_catalog;

CREATE OR REPLACE FUNCTION usuario_e_admin_global()
RETURNS BOOLEAN AS $$
  SELECT COALESCE(auth.jwt() ->> 'app_role', '') = 'super_admin';
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION usuario_e_admin_na_obra(p_obra_id UUID)
RETURNS BOOLEAN AS $$
  SELECT EXISTS (
    SELECT 1 FROM admin_escopo
    WHERE admin_id  = auth.uid()
      AND obra_id   = p_obra_id
      AND revoked_at IS NULL
  ) AND COALESCE(auth.jwt() ->> 'app_role', '') = 'admin';
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_catalog;

CREATE OR REPLACE FUNCTION usuario_pode_na_obra(p_obra_id UUID, p_poder TEXT)
RETURNS BOOLEAN AS $$
  SELECT CASE
    WHEN usuario_e_admin_global() THEN true
    WHEN EXISTS (
      SELECT 1 FROM user_obra_permissao uop
      WHERE uop.user_id   = auth.uid()
        AND uop.obra_id   = p_obra_id
        AND uop.revoked_at IS NULL
        AND uop.role      != 'participante'
    ) THEN true
    WHEN EXISTS (
      SELECT 1 FROM obra_participantes op
      WHERE op.obra_id    = p_obra_id
        AND op.user_id    = auth.uid()
        AND op.revoked_at IS NULL
        AND CASE p_poder
          WHEN 'pode_visualizar'  THEN op.pode_visualizar
          WHEN 'pode_comentar'    THEN op.pode_comentar
          WHEN 'pode_aprovar'     THEN op.pode_aprovar
          WHEN 'pode_baixar_pdf'  THEN op.pode_baixar_pdf
          WHEN 'pode_ver_midias'  THEN op.pode_ver_midias
          ELSE false
        END = true
    ) THEN true
    ELSE false
  END
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_catalog;

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: public.users
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY users_select ON public.users FOR SELECT USING (
  id = auth.uid()
  OR (
    (auth.jwt() ->> 'app_role') = 'admin'
    AND EXISTS (
      SELECT 1 FROM user_obra_permissao uop
      JOIN admin_escopo ae ON ae.obra_id = uop.obra_id
      WHERE uop.user_id = public.users.id
        AND ae.admin_id = auth.uid()
        AND ae.revoked_at IS NULL
    )
  )
  OR (auth.jwt() ->> 'app_role') = 'super_admin'
);

CREATE POLICY users_insert ON public.users FOR INSERT WITH CHECK (
  usuario_e_admin_global()
);

CREATE POLICY users_update_self ON public.users FOR UPDATE USING (
  id = auth.uid()
) WITH CHECK (
  id = auth.uid()
  AND role        = (SELECT role        FROM public.users WHERE id = auth.uid())
  AND is_active   = (SELECT is_active   FROM public.users WHERE id = auth.uid())
  AND deleted_at  = (SELECT deleted_at  FROM public.users WHERE id = auth.uid())
);

CREATE POLICY users_no_delete ON public.users FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: obras
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY obras_select ON obras FOR SELECT USING (
  (deleted_at IS NULL AND usuario_tem_acesso_obra(id))
  OR usuario_e_admin_global()
  OR (deleted_at IS NULL AND usuario_e_admin_na_obra(id))
);

CREATE POLICY obras_insert ON obras FOR INSERT WITH CHECK (
  usuario_e_admin_global()
  OR COALESCE(auth.jwt() ->> 'app_role', '') = 'admin'
);

CREATE POLICY obras_update ON obras FOR UPDATE USING (
  usuario_e_admin_global()
  OR usuario_e_admin_na_obra(obras.id)
);

CREATE POLICY obras_no_delete ON obras FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: rdos
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY rdos_select ON rdos FOR SELECT USING (
  deleted_at IS NULL
  AND (
    usuario_tem_acesso_obra(obra_id)
    OR usuario_e_admin_global()
    OR usuario_e_admin_na_obra(obra_id)
  )
);

CREATE POLICY rdos_insert ON rdos FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM user_obra_permissao
    WHERE user_id  = auth.uid()
      AND obra_id  = rdos.obra_id
      AND role     IN ('fornecedor', 'fiscal_suape')
      AND revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY rdos_update ON rdos FOR UPDATE USING (
  EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id   = auth.uid()
      AND uop.obra_id   = rdos.obra_id
      AND uop.role      IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
  OR usuario_e_admin_na_obra(rdos.obra_id)
) WITH CHECK (
  EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id   = auth.uid()
      AND uop.obra_id   = rdos.obra_id
      AND uop.role      IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
  OR usuario_e_admin_na_obra(rdos.obra_id)
);

CREATE POLICY rdos_delete ON rdos FOR DELETE USING (
  deleted_at IS NULL
  AND status NOT IN ('em_assinatura', 'finalizado')
  AND (
    usuario_e_admin_global()
    OR usuario_e_admin_na_obra(obra_id)
    OR EXISTS (
      SELECT 1 FROM user_obra_permissao uop
      WHERE uop.user_id = auth.uid() AND uop.obra_id = rdos.obra_id
        AND uop.role = 'fiscal_suape' AND uop.revoked_at IS NULL
    )
  )
);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: rdo_midias
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY midias_select ON rdo_midias FOR SELECT USING (
  deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_midias.rdo_id
      AND usuario_pode_na_obra(r.obra_id, 'pode_ver_midias')
  )
);

CREATE POLICY midias_insert ON rdo_midias FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_midias.rdo_id
      AND usuario_tem_acesso_obra(r.obra_id)
      AND r.status IN ('rascunho')
      AND r.deleted_at IS NULL
  )
);

CREATE POLICY midias_no_delete ON rdo_midias FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: audit_log (append-only)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY audit_select ON audit_log FOR SELECT USING (
  CASE (auth.jwt() ->> 'app_role')
    WHEN 'super_admin' THEN true
    WHEN 'admin' THEN (
      EXISTS (
        SELECT 1 FROM admin_escopo ae
        WHERE ae.admin_id = auth.uid()
          AND ae.revoked_at IS NULL
          AND (
            ae.obra_id = audit_log.record_id
            OR EXISTS (
              SELECT 1 FROM rdos r
              WHERE r.obra_id = ae.obra_id AND r.id = audit_log.record_id
            )
            OR EXISTS (
              SELECT 1 FROM user_obra_permissao uop
              WHERE uop.obra_id  = ae.obra_id
                AND uop.user_id  = audit_log.record_id
                AND uop.revoked_at IS NULL
            )
          )
      )
    )
    WHEN 'auditor' THEN date_trunc('month', created_at) = date_trunc('month', now())
    ELSE false
  END
);

CREATE POLICY audit_insert ON audit_log FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR current_setting('app.audit_allowed', true) = 'true'
);

CREATE POLICY audit_no_update ON audit_log FOR UPDATE USING (false);
CREATE POLICY audit_no_delete ON audit_log FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: user_obra_permissao
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY permissao_select ON user_obra_permissao FOR SELECT USING (
  user_id = auth.uid()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id = user_obra_permissao.obra_id
      AND ae.revoked_at IS NULL
  )
  OR (auth.jwt() ->> 'app_role') = 'super_admin'
);

CREATE POLICY permissao_insert ON user_obra_permissao FOR INSERT WITH CHECK (
  usuario_e_admin_global()
  OR usuario_e_admin_na_obra(obra_id)
  OR (
    (auth.jwt() ->> 'app_role') = 'gestor'
    AND usuario_tem_acesso_obra(obra_id)
    AND role = 'participante'
  )
);

CREATE POLICY permissao_no_delete ON user_obra_permissao FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: admin_escopo
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY escopo_select ON admin_escopo FOR SELECT USING (
  admin_id = auth.uid()
  OR COALESCE(auth.jwt() ->> 'app_role', '') = 'super_admin'
);

CREATE POLICY escopo_insert ON admin_escopo FOR INSERT WITH CHECK (
  COALESCE(auth.jwt() ->> 'app_role', '') = 'super_admin'
);

CREATE POLICY escopo_no_delete ON admin_escopo FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: rdo_comentarios (append-only)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY comentarios_select ON rdo_comentarios FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_comentarios.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);

CREATE POLICY comentarios_insert ON rdo_comentarios FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_comentarios.rdo_id
      AND usuario_pode_na_obra(r.obra_id, 'pode_comentar')
      AND r.status NOT IN ('finalizado')
      AND r.deleted_at IS NULL
  )
);

CREATE POLICY comentarios_no_update ON rdo_comentarios FOR UPDATE USING (false);
CREATE POLICY comentarios_no_delete ON rdo_comentarios FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: rdo_versoes
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY versoes_select ON rdo_versoes FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_versoes.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);

CREATE POLICY versoes_insert ON rdo_versoes FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_versoes.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY versoes_update ON rdo_versoes FOR UPDATE USING (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_versoes.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY versoes_no_delete ON rdo_versoes FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: rdo_etapas (append-only)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY etapas_select ON rdo_etapas FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_etapas.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);

CREATE POLICY etapas_insert ON rdo_etapas FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_etapas.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);

CREATE POLICY etapas_no_update ON rdo_etapas FOR UPDATE USING (false);
CREATE POLICY etapas_no_delete ON rdo_etapas FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: rdo_assinaturas
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY assinaturas_select ON rdo_assinaturas FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_assinaturas.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);

CREATE POLICY assinaturas_insert ON rdo_assinaturas FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_assinaturas.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY assinaturas_update ON rdo_assinaturas FOR UPDATE USING (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_assinaturas.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY assinaturas_no_delete ON rdo_assinaturas FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- Policies: delegacoes_aprovacao
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY delegacoes_select ON delegacoes_aprovacao FOR SELECT USING (
  delegante_id = auth.uid()
  OR delegado_id = auth.uid()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id  = delegacoes_aprovacao.obra_id
      AND ae.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY delegacoes_insert ON delegacoes_aprovacao FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id  = auth.uid()
      AND uop.obra_id  = delegacoes_aprovacao.obra_id
      AND uop.role     IN ('fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

CREATE POLICY delegacoes_update ON delegacoes_aprovacao FOR UPDATE USING (
  delegante_id = auth.uid()
  OR usuario_e_admin_global()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id  = delegacoes_aprovacao.obra_id
      AND ae.revoked_at IS NULL
  )
) WITH CHECK (
  delegante_id = auth.uid()
  OR usuario_e_admin_global()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id  = delegacoes_aprovacao.obra_id
      AND ae.revoked_at IS NULL
  )
);

CREATE POLICY delegacoes_no_delete ON delegacoes_aprovacao FOR DELETE USING (false);
