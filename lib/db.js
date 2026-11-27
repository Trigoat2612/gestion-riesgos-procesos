const {Pool}=require('pg');
let pool,writePool;
function getPool(){
  if(!process.env.DATABASE_URL)throw new Error('DATABASE_URL no configurada');
  if(!pool){
    const connectionString=process.env.DATABASE_URL;
    if(!/^postgres(?:ql)?:\/\//.test(connectionString))throw new Error('DATABASE_URL inválida');
    pool=new Pool({connectionString,max:4,idleTimeoutMillis:10000,connectionTimeoutMillis:8000,statement_timeout:15000,application_name:'gestion-riesgos-procesos'});
    pool.on('error',e=>console.error('Pool:',e.code||e.name));
  }
  return pool;
}
function getWritePool(){
  if(!process.env.DATABASE_WRITE_URL)throw new Error('DATABASE_WRITE_URL no configurada');
  if(!writePool){writePool=new Pool({connectionString:process.env.DATABASE_WRITE_URL,max:2,idleTimeoutMillis:10000,connectionTimeoutMillis:8000,statement_timeout:20000,application_name:'gestion-riesgos-editor'});writePool.on('error',e=>console.error('Editor pool:',e.code||e.name));}
  return writePool;
}
module.exports={query:(text,values=[])=>getPool().query(text,values),write:(text,values=[])=>getWritePool().query(text,values)};
