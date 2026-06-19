-- 027_ajustes_notificacoes.sql
-- Alinha as tabelas de notificacoes com as colunas usadas em notificacoes/service.py
-- (escrito em sessão posterior à migration 019, com nomes diferentes).

ALTER TABLE dispositivos_push RENAME COLUMN fcm_token TO token_fcm;
ALTER TABLE dispositivos_push RENAME COLUMN dispositivo TO dispositivo_id;
ALTER TABLE dispositivos_push RENAME COLUMN atualizado_at TO updated_at;
ALTER TABLE dispositivos_push ADD COLUMN IF NOT EXISTS plataforma TEXT DEFAULT 'android';
ALTER TABLE dispositivos_push ADD COLUMN IF NOT EXISTS ativo BOOLEAN DEFAULT true;
ALTER TABLE dispositivos_push ADD CONSTRAINT dispositivos_push_dispositivo_id_key UNIQUE (dispositivo_id);

ALTER TABLE notificacoes_log ALTER COLUMN canal DROP NOT NULL;
ALTER TABLE notificacoes_log ALTER COLUMN canal SET DEFAULT 'push';
ALTER TABLE notificacoes_log RENAME COLUMN enviado_at TO created_at;
ALTER TABLE notificacoes_log ADD COLUMN IF NOT EXISTS referencia_id TEXT;
ALTER TABLE notificacoes_log ADD COLUMN IF NOT EXISTS lida_em TIMESTAMP;
