const {Pool}=require('pg');
let pool;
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
module.exports={query:(text,values=[])=>getPool().query(text,values)};
