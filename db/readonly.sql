-- Ejecutar como administrador en neondb. Cree antes un rol LOGIN dedicado
-- (p. ej. desde Neon), con contraseña fuerte. No guardar la contraseña aquí.
-- Cambie el nombre del rol si usa otro.
GRANT CONNECT ON DATABASE neondb TO riesgos_lector;
GRANT USAGE ON SCHEMA ejenp_riesgos_procesos TO riesgos_lector;
GRANT SELECT ON ejenp_riesgos_procesos.proceso,
 ejenp_riesgos_procesos.fuente_documental,
 ejenp_riesgos_procesos.rol_proceso,
 ejenp_riesgos_procesos.producto_proceso,
 ejenp_riesgos_procesos.riesgo,
 ejenp_riesgos_procesos.ficha_proceso,
 ejenp_riesgos_procesos.vw_resumen_procesos TO riesgos_lector;
-- Revisar que el rol no pertenezca a roles con permisos de escritura.
