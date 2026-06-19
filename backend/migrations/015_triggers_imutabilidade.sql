-- 015_triggers_imutabilidade.sql
-- Triggers que garantem imutabilidade de conteúdo após aprovação e
-- bloqueio de operações em obras com vigência expirada.

-- ─────────────────────────────────────────────────────────────────────────────
-- Trigger principal do RDO: valida imutabilidade de conteúdo e transições de status.
-- Espelha TRANSICOES_VALIDAS do Python — qualquer transição inválida é rejeitada.
-- current_version_id só pode ser alterado em dois momentos:
--   a) em_aprovacao_suape → bloqueado (novo bloqueio, ponteiro preenchido)
--   b) reaberto → rascunho (reabertura, ponteiro zerado para NULL)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bloquear_edicao_rdo()
RETURNS TRIGGER AS $$
DECLARE
  v_conteudo_alterado BOOLEAN;
BEGIN
  v_conteudo_alterado := (
    OLD.obra_id               IS DISTINCT FROM NEW.obra_id               OR
    OLD.data_referencia       IS DISTINCT FROM NEW.data_referencia        OR
    OLD.atividades_executadas IS DISTINCT FROM NEW.atividades_executadas  OR
    OLD.condicao_climatica    IS DISTINCT FROM NEW.condicao_climatica     OR
    OLD.clima_automatico      IS DISTINCT FROM NEW.clima_automatico       OR
    OLD.efetivo               IS DISTINCT FROM NEW.efetivo                OR
    OLD.equipamentos          IS DISTINCT FROM NEW.equipamentos           OR
    OLD.ocorrencias           IS DISTINCT FROM NEW.ocorrencias            OR
    OLD.paralisacoes          IS DISTINCT FROM NEW.paralisacoes           OR
    OLD.nao_conformidades     IS DISTINCT FROM NEW.nao_conformidades      OR
    OLD.comentarios           IS DISTINCT FROM NEW.comentarios            OR
    OLD.campos_extras         IS DISTINCT FROM NEW.campos_extras          OR
    OLD.latitude              IS DISTINCT FROM NEW.latitude               OR
    OLD.longitude             IS DISTINCT FROM NEW.longitude
  );

  IF v_conteudo_alterado AND OLD.status NOT IN ('rascunho') THEN
    RAISE EXCEPTION
      'Campos de conteúdo do RDO são imutáveis no status "%". '
      'Apenas o status pode ser avançado pela máquina de estados.',
      OLD.status
      USING ERRCODE = 'P0001';
  END IF;

  IF NEW.status IS DISTINCT FROM OLD.status THEN
    IF NOT (
      (OLD.status = 'rascunho'           AND NEW.status IN ('em_revisao_externo', 'em_aprovacao_suape')) OR
      (OLD.status = 'em_revisao_externo' AND NEW.status IN ('em_aprovacao_suape', 'rascunho'))           OR
      (OLD.status = 'em_aprovacao_suape' AND NEW.status IN ('bloqueado', 'rascunho'))                    OR
      (OLD.status = 'bloqueado'          AND NEW.status = 'em_assinatura')                               OR
      (OLD.status = 'em_assinatura'      AND NEW.status = 'finalizado')                                  OR
      (OLD.status = 'finalizado'         AND NEW.status = 'reaberto')                                    OR
      (OLD.status = 'reaberto'           AND NEW.status = 'rascunho')
    ) THEN
      RAISE EXCEPTION
        'Transição de status inválida: "%" → "%"', OLD.status, NEW.status
        USING ERRCODE = 'P0001';
    END IF;
  END IF;

  IF OLD.current_version_id IS DISTINCT FROM NEW.current_version_id THEN
    IF NOT (
      (OLD.status = 'em_aprovacao_suape' AND NEW.status = 'bloqueado')
      OR
      (OLD.status = 'reaberto' AND NEW.status = 'rascunho' AND NEW.current_version_id IS NULL)
    ) THEN
      RAISE EXCEPTION
        'current_version_id só pode ser alterado em: (a) em_aprovacao_suape→bloqueado ou (b) reaberto→rascunho.'
        USING ERRCODE = 'P0001';
    END IF;
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_bloquear_rdo
  BEFORE UPDATE ON rdos
  FOR EACH ROW EXECUTE FUNCTION bloquear_edicao_rdo();

-- ─────────────────────────────────────────────────────────────────────────────
-- Bloqueia remoção (soft delete via UPDATE deleted_at) de mídias fora do rascunho
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bloquear_update_midia_finalizada()
RETURNS TRIGGER AS $$
DECLARE v_status TEXT;
BEGIN
  SELECT status INTO v_status FROM rdos WHERE id = NEW.rdo_id;
  IF v_status NOT IN ('rascunho') AND OLD.deleted_at IS NULL AND NEW.deleted_at IS NOT NULL THEN
    RAISE EXCEPTION
      'Não é possível remover mídias de um RDO em status "%"', v_status
      USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_bloquear_delete_midia
  BEFORE UPDATE ON rdo_midias
  FOR EACH ROW EXECUTE FUNCTION bloquear_update_midia_finalizada();

-- ─────────────────────────────────────────────────────────────────────────────
-- audit_log APPEND-ONLY — UPDATE e DELETE proibidos
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bloquear_alteracao_audit_log()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'audit_log é imutável — UPDATE e DELETE são proibidos.'
    USING ERRCODE = 'P0001';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_audit_log_imutavel_update
  BEFORE UPDATE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_audit_log();

CREATE TRIGGER tg_audit_log_imutavel_delete
  BEFORE DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_audit_log();

-- ─────────────────────────────────────────────────────────────────────────────
-- Bloqueia operações em obras com vigência expirada para perfis não-admin
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bloquear_obra_expirada()
RETURNS TRIGGER AS $$
DECLARE
  v_obra_vigencia TEXT;
  v_user_role     TEXT;
BEGIN
  SELECT vigencia_status INTO v_obra_vigencia
  FROM obras WHERE id = COALESCE(NEW.obra_id, OLD.obra_id);

  v_user_role := current_setting('request.jwt.claim.app_role', true);

  IF v_user_role IN ('super_admin', 'admin') THEN
    RETURN NEW;
  END IF;

  IF v_obra_vigencia = 'expirada' THEN
    RAISE EXCEPTION
      'Obra com vigência expirada. Apenas o administrador pode realizar ações. Contate o administrador da obra.'
      USING ERRCODE = 'P0001';
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_bloquear_rdos_expirados
  BEFORE INSERT OR UPDATE ON rdos
  FOR EACH ROW EXECUTE FUNCTION bloquear_obra_expirada();

CREATE TRIGGER tg_bloquear_midias_expiradas
  BEFORE INSERT ON rdo_midias
  FOR EACH ROW EXECUTE FUNCTION bloquear_obra_expirada();

-- ─────────────────────────────────────────────────────────────────────────────
-- Marca RDO como atrasado se data_referencia < current_date
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION marcar_rdo_atrasado()
RETURNS TRIGGER AS $$
BEGIN
  IF NEW.data_referencia < current_date THEN
    NEW.is_atrasado := true;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_rdo_atrasado
  BEFORE INSERT ON rdos
  FOR EACH ROW EXECUTE FUNCTION marcar_rdo_atrasado();
