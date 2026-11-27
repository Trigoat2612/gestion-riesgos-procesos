
BEGIN;
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_archivo_bpm (fuente_id bigint PRIMARY KEY REFERENCES ejenp_riesgos_procesos.v42_fuente_bpm(id), contenido bytea NOT NULL, sha256 text NOT NULL CHECK(sha256=encode(sha256(contenido),'hex')), registrado_en timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.v42_plantilla_word (clave text PRIMARY KEY, archivo text NOT NULL, fuente_url text NOT NULL, contenido bytea NOT NULL, sha256 text NOT NULL CHECK(sha256=encode(sha256(contenido),'hex')), registrado_en timestamptz NOT NULL DEFAULT now());
INSERT INTO ejenp_riesgos_procesos.migracion_v42(version,descripcion) VALUES('005_GENERACION_WORD','Copias verificadas de fuentes BPMN y plantilla para generar documentos desde Neon') ON CONFLICT DO NOTHING;
COMMIT;
-- Conceder SELECT sólo al rol lector que usa DATABASE_URL en el despliegue.
-- No incorporar copias BPMN o plantillas institucionales al repositorio público.
