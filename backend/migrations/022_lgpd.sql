-- 022_lgpd.sql
-- Conformidade LGPD: consentimentos, solicitações de titulares, incidentes,
-- configuração de retenção e tabela de identidade separada do audit_log.
-- Ao final: trigger audit_lgpd_solicitacoes (não pode estar em 014 — tabela não existia).

-- Separação de identidade do audit_log para anonimização sem tocar no log imutável
CREATE TABLE audit_identity (
  audit_log_id   UUID PRIMARY KEY REFERENCES audit_log(id),
  user_id        UUID,
  user_nome      TEXT,
  user_email     TEXT,
  ip_address     TEXT,
  user_agent     TEXT,
  anonimizado    BOOLEAN DEFAULT false,
  anonimizado_at TIMESTAMP
);

-- Trigger: popula audit_identity automaticamente ao inserir em audit_log
CREATE OR REPLACE FUNCTION fn_audit_identity_trigger()
RETURNS TRIGGER AS $$
DECLARE
  v_user_id UUID;
  v_nome    TEXT;
  v_email   TEXT;
BEGIN
  BEGIN
    v_user_id := current_setting('request.jwt.claim.sub', true)::uuid;
    SELECT nome, email INTO v_nome, v_email
    FROM public.users WHERE id = v_user_id;
  EXCEPTION WHEN OTHERS THEN
    v_user_id := NULL; v_nome := NULL; v_email := NULL;
  END;

  INSERT INTO audit_identity
    (audit_log_id, user_id, user_nome, user_email, ip_address, user_agent)
  VALUES (
    NEW.id,
    v_user_id,
    v_nome,
    v_email,
    current_setting('app.request_ip', true),
    current_setting('app.request_ua', true)
  ) ON CONFLICT DO NOTHING;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_catalog;

CREATE TRIGGER audit_identity_auto
  AFTER INSERT ON audit_log
  FOR EACH ROW EXECUTE FUNCTION fn_audit_identity_trigger();

-- Consentimentos dos titulares (para finalidades que exigem consentimento)
CREATE TABLE lgpd_consentimentos (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID REFERENCES public.users(id) NOT NULL,
  finalidade  TEXT NOT NULL,
  consentido  BOOLEAN NOT NULL,
  ip_address  TEXT,
  user_agent  TEXT,
  created_at  TIMESTAMP DEFAULT now(),
  revogado_at TIMESTAMP DEFAULT NULL
);

-- Solicitações de direitos dos titulares (Art. 18 LGPD)
CREATE TABLE lgpd_solicitacoes (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id             UUID REFERENCES public.users(id),
  email_solicitante   TEXT NOT NULL,
  tipo                TEXT NOT NULL CHECK (tipo IN (
                        'acesso',
                        'correcao',
                        'anonimizacao',
                        'portabilidade',
                        'eliminacao',
                        'revogacao_consentimento',
                        'informacao_compartilhamento'
                      )),
  descricao           TEXT,
  status              TEXT DEFAULT 'pendente'
                      CHECK (status IN ('pendente', 'em_andamento', 'concluido', 'indeferido')),
  resposta            TEXT,
  respondido_por      UUID REFERENCES public.users(id),
  respondido_at       TIMESTAMP,
  created_at          TIMESTAMP DEFAULT now(),
  -- Prazo automático de 15 dias (LGPD Art. 18 §5º)
  prazo_resposta      TIMESTAMP GENERATED ALWAYS AS (created_at + INTERVAL '15 days') STORED
);

-- Registro de incidentes de segurança (Art. 48 LGPD)
CREATE TABLE lgpd_incidentes (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  descricao             TEXT NOT NULL,
  dados_afetados        TEXT NOT NULL,
  titulares_afetados    INTEGER,
  data_descoberta       TIMESTAMP NOT NULL,
  notificado_anpd       BOOLEAN DEFAULT false,
  notificado_anpd_at    TIMESTAMP,
  notificado_titulares  BOOLEAN DEFAULT false,
  medidas_tomadas       TEXT,
  created_by            UUID REFERENCES public.users(id),
  created_at            TIMESTAMP DEFAULT now()
);

-- Configuração de retenção por tabela
CREATE TABLE lgpd_retencao_config (
  tabela          TEXT PRIMARY KEY,
  campo_data      TEXT NOT NULL,
  retencao_dias   INTEGER NOT NULL,
  justificativa   TEXT NOT NULL
);

INSERT INTO lgpd_retencao_config VALUES
  ('users',             'deleted_at',     1825, 'Prazo prescricional trabalhista — 5 anos (CLT Art. 11)'),
  ('rdos',              'finalizado_at',  1825, 'Exigência de fiscalização de obras — 5 anos'),
  ('audit_log',         'created_at',     1825, 'Rastreabilidade legal de obras — 5 anos'),
  ('rdo_assinaturas',   'assinado_at',    1825, 'Validade de documentos assinados — 5 anos'),
  ('rdo_midias',        'capturado_em',   1825, 'Evidência técnica de obras — 5 anos'),
  ('lgpd_solicitacoes', 'created_at',     1825, 'Registro de atendimento a titulares — 5 anos');

-- Trigger de audit para lgpd_solicitacoes
-- Criado aqui (não em 014_audit.sql) pois a tabela não existia naquele ponto
CREATE TRIGGER audit_lgpd_solicitacoes
  AFTER INSERT OR UPDATE ON lgpd_solicitacoes
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
