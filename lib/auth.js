const {timingSafeEqual,createHash}=require('node:crypto');
const hash=s=>createHash('sha256').update(s).digest();
function authorize(req,secret=process.env.APP_ACCESS_TOKEN){
  if(typeof secret!=='string'||secret.length<24)return 503;
  const header=req.headers.authorization||'';
  if(typeof header!=='string'||!header.startsWith('Bearer '))return 401;
  return timingSafeEqual(hash(header.slice(7)),hash(secret))?200:401;
}
function send(res,status,body){
  res.statusCode=status;
  res.setHeader('Content-Type','application/json; charset=utf-8');
  res.setHeader('Cache-Control','private, no-store');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.end(JSON.stringify(body));
}
function handler(fn){return async(req,res)=>{
  if(req.method!=='GET'){res.setHeader('Allow','GET');return send(res,405,{error:'Método no permitido'});}
  const auth=authorize(req);
  if(auth!==200)return send(res,auth,{error:auth===401?'Credencial incorrecta o ausente.':'Acceso aún no configurado.'});
  try{return await fn(req,res);}catch(e){console.error('API:',e.code||e.name);return send(res,500,{error:'No se pudo consultar la información. Revise la configuración o vuelva a intentar.'});}
};}
module.exports={authorize,send,handler};
