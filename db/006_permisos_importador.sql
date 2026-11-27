-- Crear el rol LOGIN riesgos_importador con credencial gestionada fuera del repositorio.
-- Permisos acotados a este esquema; no conceder DELETE ni acceso a otros esquemas.
GRANT CONNECT ON DATABASE neondb TO riesgos_importador;
GRANT USAGE ON SCHEMA ejenp_riesgos_procesos TO riesgos_importador;
GRANT SELECT ON ALL TABLES IN SCHEMA ejenp_riesgos_procesos TO riesgos_importador;
GRANT INSERT ON ejenp_riesgos_procesos.proceso,ejenp_riesgos_procesos.v42_proceso_config,ejenp_riesgos_procesos.v42_proceso_oei,ejenp_riesgos_procesos.v42_ejecucion,ejenp_riesgos_procesos.v42_ejecucion_modelo,ejenp_riesgos_procesos.v42_fuente_bpm,ejenp_riesgos_procesos.v42_extraccion,ejenp_riesgos_procesos.v42_entrada,ejenp_riesgos_procesos.v42_producto,ejenp_riesgos_procesos.v42_participante,ejenp_riesgos_procesos.v42_entrada_proveedor,ejenp_riesgos_procesos.v42_producto_receptor,ejenp_riesgos_procesos.v42_registro,ejenp_riesgos_procesos.v42_rol,ejenp_riesgos_procesos.v42_trazabilidad,ejenp_riesgos_procesos.v42_observacion,ejenp_riesgos_procesos.v42_historial,ejenp_riesgos_procesos.v42_archivo_bpm TO riesgos_importador;
GRANT UPDATE (extraccion_activa,estado,actualizado_en) ON ejenp_riesgos_procesos.v42_proceso_config TO riesgos_importador;
GRANT UPDATE (estado) ON ejenp_riesgos_procesos.v42_fuente_bpm TO riesgos_importador;
GRANT UPDATE (fecha_fin,estado,resumen) ON ejenp_riesgos_procesos.v42_ejecucion TO riesgos_importador;
GRANT UPDATE (evidencia) ON ejenp_riesgos_procesos.v42_entrada_proveedor,ejenp_riesgos_procesos.v42_producto_receptor TO riesgos_importador;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA ejenp_riesgos_procesos TO riesgos_importador;
GRANT EXECUTE ON FUNCTION ejenp_riesgos_procesos.v42_importar_modelo(jsonb,jsonb,bigint,text,text,text) TO riesgos_importador;
