const db=require('../lib/db');
const q=require('../lib/queries');
const {detailV42}=require('../lib/v42');
const {handler,send}=require('../lib/auth');
module.exports=handler(async(req,res)=>{
  const url=new URL(req.url,'http://localhost'),codigo=url.searchParams.get('codigo'),version=url.searchParams.get('version');
  if(!q.validCode(codigo)||!q.validVersion(version))return send(res,400,{error:'Código o versión inválidos'});
  const r=await db.query(q.detail,[codigo,version]);
  if(!r.rows.length)return send(res,404,{error:'Proceso no encontrado para esa versión'});
  const p=r.rows[0];
  const v=(await db.query(detailV42,[p.codigo])).rows[0];
  const revision=(await db.query("SELECT ejenp_riesgos_procesos.v42_revision_detalle(id) AS ficha FROM ejenp_riesgos_procesos.v42_revision_actual WHERE codigo=$1 AND version_riesgos=$2",[p.codigo,version])).rows[0]?.ficha||null;
  return send(res,200,{...p,v42:v||null,revision_manual:revision});
});
