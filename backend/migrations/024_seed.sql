-- 024_seed.sql
-- Dados iniciais para o sistema.
-- ⚠️  A senha abaixo é apenas um placeholder para desenvolvimento local.
--    Em produção, use uma senha forte gerada externamente e nunca a versione aqui.
--    Senha de exemplo (bcrypt rounds=12 de 'admin@suape2026'):
--    Gere com: python3 -c "from passlib.context import CryptContext; print(CryptContext(['bcrypt'],bcrypt__rounds=12).hash('admin@suape2026'))"

-- Super admin inicial (is_active=true — único usuário que começa ativo)
-- Substitua o password_hash pelo hash gerado com passlib antes de usar em produção.
INSERT INTO public.users (
  id,
  password_hash,
  nome,
  email,
  role,
  is_active
) VALUES (
  gen_random_uuid(),
  '$2b$12$placeholder_substitua_pelo_hash_real_gerado_com_passlib',
  'Administrador SUAPE',
  'admin@suape.gov.br',
  'super_admin',
  true
) ON CONFLICT (email) DO NOTHING;

-- Configurações padrão de notificação não são inseridas aqui —
-- são criadas automaticamente pelo endpoint de login na primeira sessão.
