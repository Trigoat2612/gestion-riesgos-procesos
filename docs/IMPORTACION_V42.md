# Reprocesamiento V42

1. Descargar la carpeta oficial, la matriz y el Word V2 sin modificar los archivos. Ejecutar el motor V42 entregado en paquete privado.
2. Generar un manifiesto de metadatos de Drive (no inventar IDs ni fechas): objeto con carpeta_url, matriz_url, riesgos_version y archivos, cada archivo con title, id, url, size, modified_time y bloqueo opcional. Revisar las duplicidades y cambios de identidad.
3. Ejecutar `node scripts/importar-v42.js catalogo.json manifest.json carpeta_bpm` con DATABASE_URL del rol importador. La transacción verifica hashes de bytes, cobertura y literalidad de riesgos; no activa candidatos conflictivos ni sobrescribe versiones activas. El script es un CLI, no una ruta web pública. Los objetivos y equivalencias de nuevas fuentes requieren conciliación aparte.
4. Revisar v42_ejecucion, v42_observacion, v42_fuente_bpm, v42_extraccion y v42_historial. No confundir una extracción correcta con aprobación institucional.
