-- 004_users.sql
-- Tabela principal de usuários.
-- FastAPI gerencia autenticação (Opção B) — sem dependência de auth.users.

CREATE TABLE public.users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  password_hash TEXT NOT NULL,
  mfa_secret    TEXT DEFAULT NULL,
  mfa_enabled   BOOLEAN DEFAULT false,
  nome          TEXT NOT NULL,
  email         TEXT UNIQUE NOT NULL,
  cpf           TEXT,                      -- armazenado criptografado (Fernet) — LGPD
  role          user_role NOT NULL,
  is_active     BOOLEAN DEFAULT false,     -- inativo até admin ativar manualmente
  created_by    UUID REFERENCES public.users(id),
  created_at    TIMESTAMP DEFAULT now(),
  deleted_at    TIMESTAMP DEFAULT NULL,
  deleted_by    UUID REFERENCES public.users(id)
);

CREATE INDEX idx_users_email ON public.users(email) WHERE deleted_at IS NULL;
CREATE INDEX idx_users_role  ON public.users(role)  WHERE is_active = true AND deleted_at IS NULL;
