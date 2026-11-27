const {createHash,timingSafeEqual}=require('node:crypto');
const fields=['codigo_visible','nombre','descripcion','especialidad','dueno','nivel','tipo','objetivo_original','objetivo_revisado','po_equivalente','objetivo_fuente','objetivo_url','objetivo_estado','estado','archivo_ficha','url_ficha','archivo_bpm','url_bpm','carpeta_bpm','archivo_riesgos','url_riesgos','motivo'];
const estados=['PENDIENTE_EXTRACCION','EXTRAIDO','OBSERVADO','PENDIENTE_VALIDACION_FUNCIONAL','VALIDADO','DESACTUALIZADO'];
const clases=['ENTRADA','PRODUCTO','REGISTRO','ROL','OBSERVACION','OEI','EQUIVALENCIA'];
const riskStates=['PROPUESTO','VALIDADO','OBSERVADO','DESCARTADO'];
const tipos=['','Estratégico','Misional','De soporte'];
const err=m=>{throw Object.assign(new Error(m),{code:'INVALID_INPUT'});};
const str=(x,max=12000)=>{if(x===null||x===undefined)return '';if(typeof x!=='string'||x.length>max)err('Campo de texto inválido o demasiado largo.');return x.trim();};
const req=(x,max)=>{const v=str(x,max);if(!v)err('Complete todos los campos obligatorios.');return v;};
const array=(x,max)=>{if(!Array.isArray(x)||x.length>max)err('Lista inválida o demasiado extensa.');return x;};
const ident=x=>{if(x===null||x===''||x===undefined)return null;const s=String(x);if(!/^\d{1,18}$/.test(s)||BigInt(s)<1n)err('Identificador inválido.');return s;};
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/\s+/g,' ').toLowerCase();
const url=x=>{if(!x)return '';try{if(new URL(x).protocol==='https:')return x;}catch{}err('Los enlaces deben ser URL HTTPS válidas.');};
function validate(body){
 if(!body||typeof body!=='object'||Array.isArray(body))err('Datos inválidos.');
 const codigo=req(body.codigo,80),version=req(body.version,80);
 if(!/^[\p{L}\d._-]+$/u.test(codigo)||!/^[\p{L}\d._-]+$/u.test(version))err('Código o versión inválidos.');
 const v=body.datos;if(!v||typeof v!=='object'||Array.isArray(v))err('Ficha inválida.');
 const datos=Object.fromEntries(fields.map(k=>[k,str(v[k],k==='motivo'?2000:12000)]));
 for(const k of ['codigo_visible','nombre','especialidad','motivo'])req(datos[k],k==='codigo_visible'?80:k==='especialidad'?120:12000);
 if(!/^[\p{L}\d][\p{L}\d._-]*$/u.test(datos.codigo_visible))err('Código visible inválido.');
 if(datos.nivel&&!/^\d{2}$/.test(datos.nivel))err('Nivel inválido (dos dígitos).');
 if(!tipos.includes(datos.tipo)||!estados.includes(datos.estado))err('Tipo o estado inválido.');
 for(const k of ['objetivo_url','url_ficha','url_bpm','carpeta_bpm','url_riesgos'])datos[k]=url(datos[k]);
 const seen=new Set();
 datos.elementos=array(v.elementos,1000).map(e=>{
  if(!e||!clases.includes(e.clase))err('Clase inválida.');
  const nombre=req(e.nombre,4000),key=e.clase+':'+norm(nombre);
  if(['ENTRADA','PRODUCTO','REGISTRO','ROL'].includes(e.clase)){if(seen.has(key))err('Elemento duplicado: '+nombre);seen.add(key);}
  const participantes=array(e.participantes||[],100).map(p=>({codigo:str(p.codigo,80),nombre:req(p.nombre,4000),tipo:str(p.tipo,200)}));
  if(participantes.length&&!['ENTRADA','PRODUCTO'].includes(e.clase))err('Vínculo no permitido.');
  return {clase:e.clase,nombre,codigo_ref:str(e.codigo_ref,200),detalle:str(e.detalle,12000),estado:str(e.estado,120),participantes};
 });
 const riskSeen=new Set();
 datos.riesgos=array(v.riesgos,300).map(r=>{
  if(!['DESEMPENO','INTEGRIDAD'].includes(r.tipo)||!riskStates.includes(r.estado))err('Clasificación de riesgo inválida.');
  const enunciado=req(r.enunciado,12000),key=r.tipo+':'+norm(enunciado);
  if(riskSeen.has(key))err('Riesgo duplicado.');riskSeen.add(key);
  return {riesgo_origen_id:ident(r.riesgo_origen_id),tipo:r.tipo,enunciado,sujeto:str(r.sujeto,4000),estado:r.estado};
 });
 return {codigo,version,esperada:ident(body.esperada),extraccion:ident(body.extraccion),datos};
}
function authorized(password,secret=process.env.EDITOR_PASSWORD){
 if(typeof secret!=='string'||secret.length<16||typeof password!=='string'||password.length>1024)return false;
 const h=s=>createHash('sha256').update(s).digest();return timingSafeEqual(h(password),h(secret));
}
module.exports={validate,authorized,fields};
