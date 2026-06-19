-- 002_auth_functions.sql
-- Redefine auth.uid() e auth.jwt() para funcionar com conexão direta via asyncpg.
-- Sem esta redefinição, auth.uid() e auth.jwt() retornam NULL em conexões diretas
-- (só funcionam automaticamente via Data API / PostgREST do Supabase).
-- O middleware FastAPI seta os valores via set_config() na mesma transação.

CREATE OR REPLACE FUNCTION auth.uid() RETURNS UUID AS $$
  SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION auth.jwt() RETURNS JSONB AS $$
  SELECT NULLIF(current_setting('request.jwt.claims', true), '')::jsonb
$$ LANGUAGE sql STABLE;
