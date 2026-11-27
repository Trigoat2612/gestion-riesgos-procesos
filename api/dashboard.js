const db=require('../lib/db');
const q=require('../lib/queries');
const {handler,send}=require('../lib/auth');
module.exports=handler(async(req,res)=>{
  const url=new URL(req.url,'http://localhost');
  const all=(await db.query(q.versions)).rows;
  const version=url.searchParams.get('version')||all[0]?.version;
  if(!version)return send(res,200,{version:null,versiones:[],procesos:[]});
  if(!q.validVersion(version)||!all.some(x=>x.version===version))return send(res,400,{error:'Versión no válida'});
  const procesos=(await db.query(q.summary,[version])).rows;
  return send(res,200,{version,versiones:all,procesos,consultado:new Date().toISOString()});
});
