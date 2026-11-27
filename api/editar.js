const db=require('../lib/db');const {send}=require('../lib/auth');const {validate,authorized}=require('../lib/editor');
async function readBody(req){
 if(req.body&&typeof req.body==='object'&&!Buffer.isBuffer(req.body)){if(Buffer.byteLength(JSON.stringify(req.body))>750000)throw Object.assign(new Error('Solicitud demasiado grande.'),{code:'INVALID_INPUT'});return req.body;}
 if(typeof req.body==='string'||Buffer.isBuffer(req.body)){if(Buffer.byteLength(req.body)>750000)throw Object.assign(new Error('Solicitud demasiado grande.'),{code:'INVALID_INPUT'});return JSON.parse(req.body.toString());}
 let size=0,parts=[];for await(const chunk of req){size+=chunk.length;if(size>750000)throw Object.assign(new Error('Solicitud demasiado grande.'),{code:'INVALID_INPUT'});parts.push(chunk);}return JSON.parse(Buffer.concat(parts).toString('utf8'));
}
module.exports=async(req,res)=>{
 if(req.method!=='POST'){res.setHeader('Allow','POST');return send(res,405,{error:'Método no permitido'});}
 if(!process.env.EDITOR_PASSWORD||process.env.EDITOR_PASSWORD.length<16||!process.env.DATABASE_WRITE_URL)return send(res,503,{error:'Edición aún no habilitada en este despliegue. Configure EDITOR_PASSWORD y DATABASE_WRITE_URL.'});
 if(!authorized(req.headers['x-editor-password']))return send(res,403,{error:'Contraseña de edición incorrecta.'});
 if(!String(req.headers['content-type']||'').startsWith('application/json'))return send(res,415,{error:'Contenido JSON requerido.'});
 try{
  const v=validate(await readBody(req));
  const r=await db.write("SELECT ejenp_riesgos_procesos.v42_guardar_revision($1,$2,$3::bigint,$4::bigint,$5::jsonb,$6) AS id",[v.codigo,v.version,v.esperada,v.extraccion,JSON.stringify(v.datos),'EDITOR_WEB']);
  return send(res,201,{id:r.rows[0].id});
 }catch(e){
  if(e.code==='40001')return send(res,409,{error:'La ficha cambió. Recargue antes de guardar.'});
  if(e.code==='23505')return send(res,409,{error:'Código o elemento duplicado.'});
  if(e.code==='INVALID_INPUT'||e.code==='22023'||e instanceof SyntaxError)return send(res,400,{error:e.code==='INVALID_INPUT'?e.message:'Datos inválidos. Revise los campos.'});
  console.error('Editor:',e.code||e.name);return send(res,500,{error:'No se pudo guardar la revisión.'});
 }
};