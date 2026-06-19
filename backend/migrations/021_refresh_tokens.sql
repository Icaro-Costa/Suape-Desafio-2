-- 021_refresh_tokens.sql
-- Refresh tokens server-side (rotação — cada token só vale uma vez) e
-- tabela de controle de tentativas de login (brute-force).

CREATE TABLE refresh_tokens (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID REFERENCES public.users(id) NOT NULL,
  token_hash  TEXT NOT NULL UNIQUE,
  dispositivo TEXT,
  criado_at   TIMESTAMP DEFAULT now(),
  expira_at   TIMESTAMP DEFAULT now() + INTERVAL '30 days',
  usado_at    TIMESTAMP,
  revogado_at TIMESTAMP DEFAULT NULL
);

CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id) WHERE revogado_at IS NULL;

-- Controle de tentativas de login (brute-force)
CREATE TABLE login_tentativas (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email       TEXT NOT NULL,
  ip_address  TEXT NOT NULL,
  sucesso     BOOLEAN NOT NULL,
  tentado_at  TIMESTAMP DEFAULT now()
);

CREATE INDEX idx_login_tentativas_email ON login_tentativas(email, tentado_at DESC);
