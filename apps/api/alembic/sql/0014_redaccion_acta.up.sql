-- =============================================================================
-- 0014 · Redacción del acta desde la grabación de la asamblea
--
-- La asamblea cerrada es inmutable (quórum, asistencia y votos no cambian). El texto
-- del acta —desarrollo de cada punto, conclusiones, proposiciones y varios— se redacta
-- DESPUÉS, a partir de la grabación transcrita, y se revisa a mano. Vive en esta tabla
-- aparte, editable hasta que el acta se guarda en Documentos; desde ese momento queda fija.
-- Las cifras oficiales (quórum, resultados) nunca salen de aquí: las pone el sistema.
-- =============================================================================

CREATE TABLE asamblea_redacciones (
  asamblea_id            uuid PRIMARY KEY,
  tenant_id              uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  grabacion_document_id  uuid NOT NULL,
  estado                 text NOT NULL DEFAULT 'GENERANDO' CHECK (estado IN ('GENERANDO', 'LISTA', 'ERROR')),
  error                  text,
  -- [{punto_id, desarrollo, conclusion, inicio_segundos}] en el orden del día
  puntos                 jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(puntos) = 'array'),
  proposiciones          text,
  observaciones          text,
  -- Puntos a revisar que detectó la IA (cifras dudosas, puntos no encontrados en el audio…)
  avisos                 jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(avisos) = 'array'),
  modelo                 text,
  generada_at            timestamptz,
  editada_at             timestamptz,
  editada_por_id         uuid REFERENCES users(id) ON DELETE SET NULL,
  created_at             timestamptz NOT NULL DEFAULT now(),
  updated_at             timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, asamblea_id) REFERENCES asambleas(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, grabacion_document_id) REFERENCES documents(tenant_id, id)
);

-- Solo con la asamblea cerrada y mientras el acta no esté guardada en Documentos
CREATE FUNCTION trg_redaccion_acta() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_estado text; v_acta uuid;
BEGIN
  SELECT estado::text, acta_document_id INTO v_estado, v_acta FROM asambleas WHERE id = NEW.asamblea_id;
  IF v_estado IS DISTINCT FROM 'CERRADA' THEN
    RAISE EXCEPTION 'El acta se redacta cuando la asamblea está cerrada' USING ERRCODE = 'check_violation';
  END IF;
  IF v_acta IS NOT NULL THEN
    RAISE EXCEPTION 'El acta ya se guardó en Documentos: su redacción no cambia' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF TG_OP = 'UPDATE' AND NEW.asamblea_id <> OLD.asamblea_id THEN
    RAISE EXCEPTION 'No se cambia la asamblea de una redacción' USING ERRCODE = 'check_violation';
  END IF;
  NEW.updated_at := now();
  RETURN NEW;
END $$;

CREATE TRIGGER redaccion_acta BEFORE INSERT OR UPDATE ON asamblea_redacciones
  FOR EACH ROW EXECUTE FUNCTION trg_redaccion_acta();

-- Privilegios y RLS: un borrador interno de la administración (el acta final es de todos)
REVOKE DELETE ON asamblea_redacciones FROM app_user;
ALTER TABLE asamblea_redacciones ENABLE ROW LEVEL SECURITY;
ALTER TABLE asamblea_redacciones FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON asamblea_redacciones
  USING (tenant_id = app_tenant_id()) WITH CHECK (tenant_id = app_tenant_id());
CREATE POLICY rbac_leer ON asamblea_redacciones AS RESTRICTIVE FOR SELECT
  USING (app_role() IN ('ADMIN', 'CONSEJO', 'SYSTEM'));
CREATE POLICY rbac_crear ON asamblea_redacciones AS RESTRICTIVE FOR INSERT
  WITH CHECK (app_role() IN ('ADMIN', 'SYSTEM'));
CREATE POLICY rbac_editar ON asamblea_redacciones AS RESTRICTIVE FOR UPDATE
  USING (app_role() IN ('ADMIN', 'SYSTEM'));
