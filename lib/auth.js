function send(res,status,body){
  res.statusCode=status;
  res.setHeader('Content-Type','application/json; charset=utf-8');
  res.setHeader('Cache-Control','private, no-store');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.end(JSON.stringify(body));
}
function handler(fn){return async(req,res)=>{
  if(req.method!=='GET'){res.setHeader('Allow','GET');return send(res,405,{error:'Método no permitido'});}
  try{return await fn(req,res);}catch(e){console.error('API:',e.code||e.name);return send(res,500,{error:'No se pudo consultar la información. Revise la configuración o vuelva a intentar.'});}
};}
module.exports={send,handler};
