const schema='ejenp_riesgos_procesos';
const versions=`SELECT version,nombre,estado,fecha_registro FROM ${schema}.fuente_documental ORDER BY fecha_registro DESC,version DESC`;
const summary=`SELECT p.codigo,p.codigo_normalizado,COALESCE(z.nombre,p.nombre) AS nombre,p.especialidad,p.bpm_nombre,
 COALESCE(z.nivel_id,f.nivel) AS nivel,COALESCE(z.tipo,f.tipo) AS tipo_proceso,COALESCE(z.dueno,f.dueno) AS dueno,f.relacion_estado,f.version AS version_ficha,z.estado AS estado_v42,z.extraccion_activa,z.fuentes AS fuentes_v42,z.observaciones AS observaciones_v42,
 COALESCE(v.riesgos_desempeno,0)::int AS desempeno,
 COALESCE(v.riesgos_integridad,0)::int AS integridad,
 COALESCE(v.roles,0)::int AS roles,COALESCE(v.productos,0)::int AS productos,
 COALESCE(jsonb_array_length(f.registros),0) AS registros,
 COALESCE(jsonb_array_length(f.relaciones),0) AS relaciones,
 COALESCE(r.estados,'{}'::jsonb) AS estados
 FROM ${schema}.proceso p
 LEFT JOIN ${schema}.vw_resumen_procesos v ON v.codigo=p.codigo AND v.version=$1
 LEFT JOIN ${schema}.ficha_proceso f ON f.codigo=p.codigo
 LEFT JOIN ${schema}.v42_resumen z ON z.codigo=p.codigo
 LEFT JOIN LATERAL (SELECT jsonb_object_agg(estado,cantidad) estados FROM
 (SELECT estado,count(*)::int cantidad FROM ${schema}.riesgo WHERE codigo=p.codigo AND version=$1 GROUP BY estado) x) r ON true
 WHERE v.codigo IS NOT NULL ORDER BY p.codigo`;
const detail=`SELECT p.codigo,p.nombre,p.especialidad,p.bpm_nombre,p.bpm_url,
 f.version AS version_ficha,f.archivo,f.url AS ficha_url,f.dueno,f.nivel,f.tipo AS tipo_proceso,f.objetivo,
 f.estrategicos,f.relaciones,f.entradas_pendientes,f.salidas_pendientes,f.registros,f.relacion_estado,
 d.version AS version_riesgos,d.nombre AS archivo_riesgos,d.carpeta_bpm_url,d.estado AS estado_fuente,d.observacion,
 COALESCE((SELECT jsonb_agg(jsonb_build_object('id',id,'tipo',tipo,'numero',numero,'enunciado',enunciado,'sujeto',sujeto,'estado',estado) ORDER BY tipo,numero) FROM ${schema}.riesgo WHERE codigo=p.codigo AND version=$2),'[]'::jsonb) AS riesgos,
 COALESCE((SELECT jsonb_agg(rotulo ORDER BY orden) FROM ${schema}.rol_proceso WHERE codigo=p.codigo AND version=$2),'[]'::jsonb) AS roles,
 COALESCE((SELECT jsonb_agg(rotulo ORDER BY orden) FROM ${schema}.producto_proceso WHERE codigo=p.codigo AND version=$2),'[]'::jsonb) AS productos
 FROM ${schema}.proceso p LEFT JOIN ${schema}.ficha_proceso f USING(codigo)
 JOIN ${schema}.fuente_documental d ON d.version=$2
 WHERE (p.codigo=$1 OR p.codigo_normalizado=$1) AND EXISTS(SELECT 1 FROM ${schema}.riesgo r WHERE r.codigo=p.codigo AND r.version=$2)`;
function validCode(v){return typeof v==='string'&&v.length<=80&&/^[\p{L}\d][\p{L}\d._-]*$/u.test(v);}
function validVersion(v){return typeof v==='string'&&v.length<=80&&/^[\p{L}\d._-]+$/u.test(v);}
module.exports={versions,summary,detail,validCode,validVersion};
