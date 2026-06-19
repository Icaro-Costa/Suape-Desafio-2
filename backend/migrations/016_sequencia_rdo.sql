-- 016_sequencia_rdo.sql
-- Sequência por obra para numeração legível dos RDOs.
-- proximo_numero_rdo() usa INSERT ... ON CONFLICT DO UPDATE com RETURNING
-- para garantir atomicidade e thread-safety sem lock explícito.

CREATE TABLE obra_rdo_sequencia (
  obra_id   UUID PRIMARY KEY REFERENCES obras(id),
  ultimo    INTEGER DEFAULT 0
);

CREATE OR REPLACE FUNCTION proximo_numero_rdo(p_obra_id UUID)
RETURNS INTEGER AS $$
DECLARE
  v_numero INTEGER;
BEGIN
  INSERT INTO obra_rdo_sequencia (obra_id, ultimo) VALUES (p_obra_id, 1)
  ON CONFLICT (obra_id) DO UPDATE
    SET ultimo = obra_rdo_sequencia.ultimo + 1
  RETURNING ultimo INTO v_numero;
  RETURN v_numero;
END;
$$ LANGUAGE plpgsql;
