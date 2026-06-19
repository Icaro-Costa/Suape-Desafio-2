-- 023_views.sql
-- Views de suporte: RDOs atrasados, bloqueio de login e log de auditoria completo.

-- Obras com RDO atrasado (falta de RDO em dia útil passado — máx 30 dias)
CREATE OR REPLACE VIEW obras_com_rdo_atrasado AS
SELECT
  o.id              AS obra_id,
  o.numero_contrato,
  o.objeto_contratual,
  o.fiscal_suape_id,
  dias.data_faltante,
  (current_date - dias.data_faltante) AS dias_atraso
FROM obras o
CROSS JOIN LATERAL generate_series(
  GREATEST(o.data_inicio, current_date - INTERVAL '30 days'),
  current_date - INTERVAL '1 day',
  '1 day'::interval
) AS dias(data_faltante)
WHERE o.deleted_at IS NULL
  AND o.data_fim >= current_date
  AND EXTRACT(DOW FROM dias.data_faltante) NOT IN (0, 6)
  AND NOT EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.obra_id = o.id
      AND r.data_referencia = dias.data_faltante::date
      AND r.deleted_at IS NULL
  );

-- Status de bloqueio por tentativas de login (usada pelo serviço de auth)
CREATE OR REPLACE VIEW login_bloqueio_status AS
SELECT
  email,
  COUNT(*) FILTER (WHERE NOT sucesso AND tentado_at > now() - INTERVAL '5 minutes')
    AS falhas_5min,
  COUNT(*) FILTER (WHERE NOT sucesso AND tentado_at > now() - INTERVAL '24 hours')
    AS falhas_24h,
  MAX(tentado_at) FILTER (WHERE NOT sucesso)
    AS ultima_falha
FROM login_tentativas
GROUP BY email;

-- Log de auditoria completo com identidade (respeita anonimização LGPD)
CREATE OR REPLACE VIEW audit_log_completo AS
SELECT
  al.id,
  al.created_at,
  al.action,
  al.table_name,
  al.record_id,
  al.old_data,
  al.new_data,
  al.user_id,
  CASE WHEN ai.anonimizado THEN 'Usuário Anonimizado' ELSE ai.user_nome  END AS user_nome,
  CASE WHEN ai.anonimizado THEN NULL                  ELSE ai.user_email END AS user_email,
  ai.ip_address,
  ai.user_agent,
  ai.anonimizado
FROM audit_log al
LEFT JOIN audit_identity ai ON ai.audit_log_id = al.id;
