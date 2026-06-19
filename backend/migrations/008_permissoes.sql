-- 008_permissoes.sql
-- Vínculos de usuário com obra (user_obra_permissao) e
-- poderes individuais de participantes externos (obra_participantes).
-- Índices parciais em vez de UNIQUE simples — permite revogar e recriar vínculos.

CREATE TABLE user_obra_permissao (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID REFERENCES public.users(id) NOT NULL,
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  role          user_role NOT NULL,
  granted_by    UUID REFERENCES public.users(id) NOT NULL,
  granted_at    TIMESTAMP DEFAULT now(),
  revoked_at    TIMESTAMP DEFAULT NULL
);

-- Garante que um usuário só tem uma permissão ativa por obra
CREATE UNIQUE INDEX uq_user_obra_ativa
  ON user_obra_permissao(user_id, obra_id)
  WHERE revoked_at IS NULL;

CREATE INDEX idx_user_obra_user ON user_obra_permissao(user_id) WHERE revoked_at IS NULL;
CREATE INDEX idx_user_obra_obra ON user_obra_permissao(obra_id) WHERE revoked_at IS NULL;

-- Participantes externos — nasce sem poderes, cada um deve ser concedido explicitamente
CREATE TABLE obra_participantes (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id               UUID REFERENCES obras(id) NOT NULL,
  user_id               UUID REFERENCES public.users(id) NOT NULL,
  empresa               TEXT NOT NULL,
  cargo                 TEXT,
  -- Poderes concedidos individualmente
  pode_visualizar       BOOLEAN DEFAULT false,
  pode_comentar         BOOLEAN DEFAULT false,
  pode_aprovar          BOOLEAN DEFAULT false,
  pode_baixar_pdf       BOOLEAN DEFAULT false,
  pode_ver_midias       BOOLEAN DEFAULT false,
  -- Controle
  granted_by            UUID REFERENCES public.users(id) NOT NULL,
  granted_at            TIMESTAMP DEFAULT now(),
  revoked_at            TIMESTAMP DEFAULT NULL
);

-- Garante que um participante só tem um registro ativo por obra
CREATE UNIQUE INDEX uq_obra_participante_ativo
  ON obra_participantes(obra_id, user_id)
  WHERE revoked_at IS NULL;

-- Função SQL para obter o role de um usuário em uma obra específica
CREATE OR REPLACE FUNCTION get_role_na_obra(p_user_id UUID, p_obra_id UUID)
RETURNS user_role AS $$
DECLARE
  v_role user_role;
BEGIN
  -- super_admin e admin: role global (funções sistêmicas)
  SELECT u.role INTO v_role FROM public.users u
  WHERE u.id = p_user_id AND u.role IN ('super_admin', 'admin');
  IF FOUND THEN RETURN v_role; END IF;

  -- Demais usuários: role do vínculo com a obra
  SELECT uop.role INTO v_role
  FROM user_obra_permissao uop
  WHERE uop.user_id = p_user_id
    AND uop.obra_id = p_obra_id
    AND uop.revoked_at IS NULL;
  RETURN v_role;
END;
$$ LANGUAGE plpgsql STABLE;
