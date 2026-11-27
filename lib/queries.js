const schema='ejenp_riesgos_procesos';
const versions=`SELECT version,nombre,estado,fecha_registro FROM ${schema}.fuente_documental ORDER BY fecha_registro DESC,version DESC`;
const summary=`SELECT p.codigo,COALESCE(m.codigo_visible,p.codigo_normalizado) AS codigo_normalizado,COALESCE(m.nombre,z.nombre,p.nombre) AS nombre,COALESCE(m.especialidad,p.especialidad) AS especialidad,p.bpm_nombre,
 CASE WHEN m.id IS NOT NULL THEN m.nivel ELSE COALESCE(z.nivel_id,f.nivel) END AS nivel,CASE WHEN m.id IS NOT NULL THEN m.tipo ELSE COALESCE(z.tipo,f.tipo) END AS tipo_proceso,CASE WHEN m.id IS NOT NULL THEN m.dueno ELSE COALESCE(z.dueno,f.dueno) END AS dueno,f.relacion_estado,f.version AS version_ficha,COALESCE(m.estado,z.estado) AS estado_v42,m.id AS revision_manual,z.extraccion_activa,z.fuentes AS fuentes_v42,z.observaciones AS observaciones_v42,
 (m.id IS NOT NULL OR v.codigo IS NOT NULL) AS riesgos_documentados,
 COALESCE(mr.desempeno,v.riesgos_desempeno,0)::int AS desempeno,
 COALESCE(mr.integridad,v.riesgos_integridad,0)::int AS integridad,
 CASE WHEN m.id IS NOT NULL THEN me.roles ELSE COALESCE(v.roles,0)::int END AS roles,CASE WHEN m.id IS NOT NULL THEN me.productos ELSE COALESCE(v.productos,0)::int END AS productos,
 CASE WHEN m.id IS NOT NULL THEN me.registros ELSE COALESCE(jsonb_array_length(f.registros),0) END AS registros,
 COALESCE(jsonb_array_length(f.relaciones),0) AS relaciones,
 CASE WHEN m.id IS NOT NULL THEN COALESCE(mrs.estados,'{}'::jsonb) ELSE COALESCE(r.estados,'{}'::jsonb) END AS estados
 FROM ${schema}.proceso p
 LEFT JOIN ${schema}.vw_resumen_procesos v ON v.codigo=p.codigo AND v.version=$1
 LEFT JOIN ${schema}.ficha_proceso f ON f.codigo=p.codigo
 LEFT JOIN ${schema}.v42_resumen z ON z.codigo=p.codigo
 LEFT JOIN ${schema}.v42_revision_actual m ON m.codigo=p.codigo AND m.version_riesgos=$1
 LEFT JOIN LATERAL (SELECT count(*) FILTER(WHERE tipo='DESEMPENO')::int AS desempeno,count(*) FILTER(WHERE tipo='INTEGRIDAD')::int AS integridad FROM ${schema}.v42_revision_riesgo WHERE revision_id=m.id AND estado<>'DESCARTADO') mr ON m.id IS NOT NULL
 LEFT JOIN LATERAL (SELECT jsonb_object_agg(estado,cantidad) estados FROM (SELECT estado,count(*)::int cantidad FROM ${schema}.v42_revision_riesgo WHERE revision_id=m.id AND estado<>'DESCARTADO' GROUP BY estado) a) mrs ON m.id IS NOT NULL
 LEFT JOIN LATERAL (SELECT count(*) FILTER(WHERE clase='ROL')::int roles,count(*) FILTER(WHERE clase='PRODUCTO')::int productos,count(*) FILTER(WHERE clase='REGISTRO')::int registros FROM ${schema}.v42_revision_elemento WHERE revision_id=m.id) me ON m.id IS NOT NULL
 LEFT JOIN LATERAL (SELECT jsonb_object_agg(estado,cantidad) estados FROM
 (SELECT estado,count(*)::int cantidad FROM ${schema}.riesgo WHERE codigo=p.codigo AND version=$1 GROUP BY estado) x) r ON true
 WHERE v.codigo IS NOT NULL OR z.codigo IS NOT NULL ORDER BY p.codigo`;
const detail=`SELECT p.codigo,p.nombre,p.especialidad,p.bpm_nombre,p.bpm_url,
 f.version AS version_ficha,f.archivo,f.url AS ficha_url,f.dueno,f.nivel,f.tipo AS tipo_proceso,f.objetivo,
 f.estrategicos,f.relaciones,f.entradas_pendientes,f.salidas_pendientes,f.registros,f.relacion_estado,
 d.version AS version_riesgos,d.nombre AS archivo_riesgos,d.carpeta_bpm_url,d.estado AS estado_fuente,d.observacion,
 COALESCE((SELECT jsonb_agg(jsonb_build_object('id',id,'tipo',tipo,'numero',numero,'enunciado',enunciado,'sujeto',sujeto,'estado',estado) ORDER BY tipo,numero) FROM ${schema}.riesgo WHERE codigo=p.codigo AND version=$2),'[]'::jsonb) AS riesgos,
 COALESCE((SELECT jsonb_agg(rotulo ORDER BY orden) FROM ${schema}.rol_proceso WHERE codigo=p.codigo AND version=$2),'[]'::jsonb) AS roles,
 COALESCE((SELECT jsonb_agg(rotulo ORDER BY orden) FROM ${schema}.producto_proceso WHERE codigo=p.codigo AND version=$2),'[]'::jsonb) AS productos
 FROM ${schema}.proceso p LEFT JOIN ${schema}.ficha_proceso f USING(codigo)
 JOIN ${schema}.fuente_documental d ON d.version=$2
 WHERE (p.codigo=$1 OR p.codigo_normalizado=$1)`;
function validCode(v){return typeof v==='string'&&v.length<=80&&/^[\p{L}\d][\p{L}\d._-]*$/u.test(v);}
function validVersion(v){return typeof v==='string'&&v.length<=80&&/^[\p{L}\d._-]+$/u.test(v);}
module.exports={versions,summary,detail,validCode,validVersion};
