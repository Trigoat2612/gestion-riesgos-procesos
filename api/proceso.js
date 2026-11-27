const db=require('../lib/db');
const q=require('../lib/queries');
const {handler,send}=require('../lib/auth');
module.exports=handler(async(req,res)=>{
  const url=new URL(req.url,'http://localhost'),codigo=url.searchParams.get('codigo'),version=url.searchParams.get('version');
  if(!q.validCode(codigo)||!q.validVersion(version))return send(res,400,{error:'Código o versión inválidos'});
  const r=await db.query(q.detail,[codigo,version]);
  if(!r.rows.length)return send(res,404,{error:'Proceso no encontrado para esa versión'});
  return send(res,200,r.rows[0]);
});
