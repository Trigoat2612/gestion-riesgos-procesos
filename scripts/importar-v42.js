// Uso: DATABASE_URL=... node scripts/importar-v42.js catalogo.json manifest.json carpeta_bpm
// El manifiesto debe provenir de la carpeta Drive verificada. Nunca versionar datos ni credenciales.
const fs=require('node:fs/promises'),path=require('node:path'),crypto=require('node:crypto'),{Pool}=require('pg');
const S='ejenp_riesgos_procesos';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const normalize=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toUpperCase().replace(/\s+/g,' ').trim();
async function main(){
 const [catalogFile,manifestFile,folder]=process.argv.slice(2);
 if(!catalogFile||!manifestFile||!folder||!process.env.DATABASE_URL)throw new Error('Requiere catálogo, manifiesto, carpeta BPM y DATABASE_URL de importador');
 const catalog=JSON.parse(await fs.readFile(catalogFile,'utf8')), manifest=JSON.parse(await fs.readFile(manifestFile,'utf8'));
 if(catalog.regla!=='V42'||catalog.errores?.length||!catalog.modelos?.length)throw new Error('Catálogo inválido o con errores');
 const versions=manifest.riesgos_version||'V2_BPMN';
 if(!manifest.carpeta_url||!manifest.matriz_url||!Array.isArray(manifest.archivos))throw new Error('Manifiesto incompleto');
 const byName=new Map(manifest.archivos.map(m=>[m.title,m]));
 if(byName.size!==manifest.archivos.length)throw new Error('Nombres repetidos en manifiesto');
 const codes=new Map();for(const m of catalog.modelos)codes.set(m.codigo,(codes.get(m.codigo)||0)+1);
 for(const m of catalog.modelos){
  if(path.basename(m.archivo)!==m.archivo)throw new Error('Nombre de archivo inválido');
  const bytes=await fs.readFile(path.join(folder,m.archivo)),meta=byName.get(m.archivo);
  if(!meta?.id||!meta.url||!meta.modified_time||String(meta.size)!==String(bytes.length)||sha(bytes)!==m.sha256||bytes.length!==m.bytes)throw new Error('Hash o metadatos no coinciden: '+m.archivo);
  if(!Array.isArray(m.entradas)||!Array.isArray(m.productos)||!Array.isArray(m.registros))throw new Error('Modelo incompleto');
 }
 const pool=new Pool({connectionString:process.env.DATABASE_URL,statement_timeout:60000});
 const c=await pool.connect();let started=false;
 try{
  await c.query('BEGIN');started=true;
  // Serializar importaciones para evitar activar una versión equivocada.
  await c.query("SELECT pg_advisory_xact_lock(hashtext('v42_importar_modelo'))");
  const risk=(await c.query('SELECT * FROM '+S+'.fuente_documental WHERE version=$1',[versions])).rows[0];
  if(!risk||risk.sha256!==catalog.riesgos_sha256)throw new Error('La fuente de riesgos no corresponde al catálogo; se requiere conciliación separada');
  const risks=(await c.query('SELECT p.codigo_normalizado,r.tipo,r.numero,r.enunciado FROM '+S+'.riesgo r JOIN '+S+'.proceso p ON p.codigo=r.codigo WHERE r.version=$1',[versions])).rows;
  for(const r of risks){const value=catalog.riesgos?.[r.codigo_normalizado]?.[r.tipo==='DESEMPENO'?'desempeno':'integridad']?.[Number(r.numero)-1];if(value!==r.enunciado)throw new Error('Riesgo no literal: '+r.codigo_normalizado+'/'+r.numero);}
  if(risks.length!==Object.values(catalog.riesgos).reduce((n,r)=>n+r.desempeno.length+r.integridad.length,0))throw new Error('Cobertura de riesgos distinta');
  const key='V42:'+sha(JSON.stringify({files:catalog.modelos.map(m=>[m.archivo,m.sha256]).sort(),matriz:catalog.matriz_sha256,riesgos:versions}));
  await c.query('INSERT INTO '+S+'.v42_ejecucion(clave,regla,carpeta_url,matriz_url,matriz_sha256,riesgos_version) VALUES($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING',[key,'V42',manifest.carpeta_url,manifest.matriz_url,catalog.matriz_sha256,versions]);
  const id=(await c.query('SELECT id FROM '+S+'.v42_ejecucion WHERE clave=$1',[key])).rows[0].id;
  for(const m of catalog.modelos){
   const meta={...byName.get(m.archivo),carpeta_url:manifest.carpeta_url};
   const p=(await c.query('SELECT nombre FROM '+S+'.proceso WHERE codigo_normalizado=$1',[m.codigo])).rows[0];
   if(!p)throw new Error('Proceso fuera del universo: '+m.codigo);
   if(codes.get(m.codigo)>1)meta.bloqueo='MULTIPLES_FUENTES_MISMO_CODIGO';
   else if(m.codigo!==m.codigo_archivo||normalize(m.nombre)!==normalize(p.nombre))meta.bloqueo=meta.bloqueo||'IDENTIDAD_PENDIENTE_CONCILIACION';
   await c.query('SELECT '+S+'.v42_importar_modelo($1::jsonb,$2::jsonb,$3,$4,$5,$6)',[JSON.stringify(m),JSON.stringify(meta),id,'V42',catalog.matriz_sha256,versions]);
  }
  const count=(await c.query('SELECT count(*)::int n FROM '+S+'.v42_ejecucion_modelo WHERE ejecucion_id=$1',[id])).rows[0].n;
  await c.query('UPDATE '+S+'.v42_ejecucion SET fecha_fin=now(),estado=$2,resumen=resumen||$3::jsonb WHERE id=$1',[id,'COMPLETADO_CON_OBSERVACIONES',JSON.stringify({modelos:count,riesgos_verificados_literalmente:risks.length})]);
  await c.query('COMMIT');started=false;console.log(JSON.stringify({ejecucion:id,modelos:count,riesgos:risks.length}));
 }catch(e){if(started)await c.query('ROLLBACK');throw e;}finally{c.release();await pool.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
