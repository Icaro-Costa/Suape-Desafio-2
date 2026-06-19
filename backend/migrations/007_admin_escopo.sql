-- 007_admin_escopo.sql
-- Define quais obras cada admin pode gerenciar (atribuído pelo super_admin).
-- Índice parcial (WHERE revoked_at IS NULL) em vez de UNIQUE simples —
-- permite revogar e recriar o vínculo sem conflito.

CREATE TABLE admin_escopo (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  admin_id      UUID REFERENCES public.users(id) NOT NULL,
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  granted_by    UUID REFERENCES public.users(id) NOT NULL,
  granted_at    TIMESTAMP DEFAULT now(),
  revoked_at    TIMESTAMP DEFAULT NULL
);

-- Garante que um admin só tem um escopo ativo por obra (revogado pode ser recriado)
CREATE UNIQUE INDEX uq_admin_escopo_ativo
  ON admin_escopo(admin_id, obra_id)
  WHERE revoked_at IS NULL;
