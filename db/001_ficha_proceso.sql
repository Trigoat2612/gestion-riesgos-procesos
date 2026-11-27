-- Migración aditiva, no elimina ni modifica datos existentes.
CREATE TABLE IF NOT EXISTS ejenp_riesgos_procesos.ficha_proceso (
 codigo text PRIMARY KEY REFERENCES ejenp_riesgos_procesos.proceso(codigo),
 version text NOT NULL, archivo text NOT NULL, url text NOT NULL,
 dueno text, nivel text, objetivo text, tipo text,
 estrategicos jsonb NOT NULL DEFAULT '[]', relaciones jsonb NOT NULL DEFAULT '[]',
 entradas_pendientes jsonb NOT NULL DEFAULT '[]', salidas_pendientes jsonb NOT NULL DEFAULT '[]',
 registros jsonb NOT NULL DEFAULT '[]', relacion_estado text NOT NULL,
 texto_fuente text NOT NULL, fecha_registro timestamptz NOT NULL DEFAULT now()
);
