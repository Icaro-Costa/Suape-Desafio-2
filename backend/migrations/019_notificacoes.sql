-- 019_notificacoes.sql
-- Suporte a notificações push (FCM) e e-mail diário.

-- Tokens FCM dos dispositivos registrados
CREATE TABLE dispositivos_push (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID REFERENCES public.users(id) NOT NULL,
  fcm_token     TEXT NOT NULL,
  dispositivo   TEXT,
  criado_at     TIMESTAMP DEFAULT now(),
  atualizado_at TIMESTAMP DEFAULT now(),
  UNIQUE (user_id, fcm_token)
);

CREATE INDEX idx_dispositivos_user ON dispositivos_push(user_id);

-- Histórico de notificações enviadas (evita reenvio, serve para auditoria)
CREATE TABLE notificacoes_log (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID REFERENCES public.users(id),
  canal       TEXT NOT NULL CHECK (canal IN ('email', 'push')),
  tipo        TEXT NOT NULL,
  titulo      TEXT,
  corpo       TEXT,
  pendencias  JSONB,
  enviado_at  TIMESTAMP DEFAULT now(),
  entregue    BOOLEAN DEFAULT NULL
);

-- Preferências de notificação por usuário
CREATE TABLE notificacoes_config (
  user_id         UUID PRIMARY KEY REFERENCES public.users(id),
  email_diario    BOOLEAN DEFAULT true,
  push_horario    BOOLEAN DEFAULT true,
  silencio_inicio TIME DEFAULT '22:00',
  silencio_fim    TIME DEFAULT '06:00',
  atualizado_at   TIMESTAMP DEFAULT now()
);
