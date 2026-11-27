const E=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x;};
const A=(x,...nodes)=>{nodes.filter(Boolean).forEach(n=>x.append(n));return x;};
const fieldsets=[
 ['Datos generales',[['codigo_visible','Código visible'],['nombre','Nombre del proceso'],['descripcion','Descripción ampliada','area'],['especialidad','Especialidad'],['dueno','Dueño del proceso'],['nivel','Nivel (00, 01, 02…)'],['tipo','Tipo de proceso',['','Estratégico','Misional','De soporte']],['estado','Estado del proceso',['PENDIENTE_EXTRACCION','EXTRAIDO','OBSERVADO','PENDIENTE_VALIDACION_FUNCIONAL','VALIDADO','DESACTUALIZADO']]]],
 ['Objetivo',[['objetivo_original','Objetivo original (referencia funcional)','area'],['objetivo_revisado','Objetivo revisado','area'],['po_equivalente','Código PO'],['objetivo_fuente','Documento fuente'],['objetivo_url','URL del objetivo'],['objetivo_estado','Estado del objetivo']]],
 ['Referencias documentales',[['archivo_ficha','Archivo fuente de ficha'],['url_ficha','URL de ficha'],['archivo_bpm','Nombre del Bizagi de referencia'],['url_bpm','URL del Bizagi'],['carpeta_bpm','Ruta de carpeta'],['archivo_riesgos','Documento de riesgos'],['url_riesgos','URL documento de riesgos']]]];
const groups=[['OEI','Objetivos estratégicos'],['ENTRADA','Entradas y proveedores'],['PRODUCTO','Productos y receptores'],['ROL','Roles'],['REGISTRO','Registros'],['EQUIVALENCIA','Equivalencias'],['OBSERVACION','Observaciones funcionales']];
const def=(clase,nombre='',extra={})=>({clase,nombre,codigo_ref:'',detalle:'',estado:'',participantes:[],...extra});
const text=x=>x==null?'':String(x);
const uniq=arr=>{const s=new Set();return arr.filter(x=>{const k=x.clase+':'+x.nombre.trim().toLowerCase();if(['ENTRADA','PRODUCTO','REGISTRO','ROL'].includes(x.clase)){if(s.has(k))return false;s.add(k);}return true;});};
export function makeDraft(p){
 const v=p.v42,z=v?.resumen||{},o=v?.objetivos?.[0]||{},x=v?.versiones?.find(a=>String(a.id)===String(z.extraccion_activa)),src=x?.fuente||{};
 if(p.revision_manual)return structuredClone(p.revision_manual);
 const estados=['PENDIENTE_EXTRACCION','EXTRAIDO','OBSERVADO','PENDIENTE_VALIDACION_FUNCIONAL','VALIDADO','DESACTUALIZADO'];
 const tipos={'MISIONAL':'Misional','ESTRATEGICO':'Estratégico','DE SOPORTE':'De soporte'};
 const t=z.tipo||p.tipo_proceso||'';
 return {codigo_visible:z.codigo_normalizado||p.codigo,nombre:z.nombre||p.nombre,descripcion:'',especialidad:p.especialidad,dueno:z.dueno||p.dueno||'',nivel:z.nivel_id||p.nivel||'',tipo:tipos[t]||t,estado:estados.includes(z.estado)?z.estado:'PENDIENTE_VALIDACION_FUNCIONAL',
 objetivo_original:o.original||'',objetivo_revisado:o.revisado||'',po_equivalente:o.po_equivalente||'',objetivo_fuente:o.archivo_fuente||'',objetivo_url:o.fuente_url||'',objetivo_estado:o.estado||'',
 archivo_ficha:p.archivo||'',url_ficha:p.ficha_url||'',archivo_bpm:src.archivo||'',url_bpm:src.url||'',carpeta_bpm:src.carpeta_url||p.carpeta_bpm_url||'',archivo_riesgos:p.archivo_riesgos||'',url_riesgos:p.url_riesgos||'',motivo:'',
 elementos:uniq([...(v?.estrategicos||[]).map(a=>def('OEI',a.descripcion,{codigo_ref:a.codigo})),...(x?.entradas||[]).map(a=>def('ENTRADA',a.nombre,{participantes:a.proveedores.map(b=>({nombre:b.nombre,codigo:b.codigo||'',tipo:b.tipo||''}))})),...(x?.productos||[]).map(a=>def('PRODUCTO',a.nombre,{participantes:a.receptores.map(b=>({nombre:b.nombre,codigo:b.codigo||'',tipo:b.tipo||''}))})),...(x?.roles||[]).map(a=>def('ROL',a.nombre)),...(x?.registros||[]).map(a=>def('REGISTRO',a.nombre_original,{detalle:[a.actividad,'DataObject: '+a.objeto_id,'Actividad ID: '+a.actividad_id].filter(Boolean).join('\n')})),...(v?.equivalencias||[]).map(a=>def('EQUIVALENCIA',a.nombre_po||a.codigo_po||'Sin equivalencia',{codigo_ref:a.codigo_po||'',detalle:a.fuente_url||'',estado:a.estado||''})),...(v?.observaciones||[]).map(a=>def('OBSERVACION',a.tipo,{detalle:JSON.stringify(a.detalle),estado:a.estado}))]),
 riesgos:(p.riesgos||[]).map(r=>({riesgo_origen_id:r.id,tipo:r.tipo,enunciado:r.enunciado,sujeto:r.sujeto||'',estado:r.estado}))};
}
function control(obj,key,label,kind,required=false){
 const wrap=E('label',label,'editor-label'),i=Array.isArray(kind)?E('select'):E(kind==='area'?'textarea':'input');
 if(Array.isArray(kind))for(const k of kind)i.append(new Option(k||'No definido',k));
 if(kind==='area')i.rows=3;
 i.value=text(obj[key]);if(required)i.required=true;i.addEventListener('input',()=>obj[key]=i.value);wrap.append(i);return wrap;
}
function button(title,fn,cls='secondary'){const b=E('button',title,cls);b.type='button';b.addEventListener('click',fn);return b;}
export function renderEditor(root,p,onSave,onCancel){
 const d=makeDraft(p);d.motivo='';const form=E('form',null,'editor-form');
 const info=E('p','La edición crea una revisión funcional independiente. Las evidencias, códigos técnicos, hashes y fuentes originales no se reescriben.','notice');
 form.append(info);
 for(const [title,fields] of fieldsets){const box=E('section',null,'panel editor-section');box.append(E('h2',title));const g=E('div',null,'editor-grid');for(const [key,label,kind] of fields)g.append(control(d,key,label,kind,['codigo_visible','nombre','especialidad','estado'].includes(key)));box.append(g);form.append(box);}
 for(const [clase,title] of groups){
  const box=E('section',null,'panel editor-section'),rows=E('div');
  const redraw=()=>{rows.replaceChildren();for(const item of d.elementos.filter(a=>a.clase===clase)){
   const card=E('article',null,'editor-item');card.append(control(item,'nombre',clase==='OEI'?'Descripción':'Nombre','area',true),button('Retirar elemento',()=>{d.elementos=d.elementos.filter(a=>a!==item);redraw();}));
   if(['OEI','EQUIVALENCIA'].includes(clase))card.append(control(item,'codigo_ref','Código'));
   if(['REGISTRO','EQUIVALENCIA','OBSERVACION'].includes(clase))card.append(control(item,'detalle','Detalle / evidencia funcional','area'));
   if(['EQUIVALENCIA','OBSERVACION'].includes(clase))card.append(control(item,'estado','Estado'));
   if(['ENTRADA','PRODUCTO'].includes(clase)){
    const label=clase==='ENTRADA'?'Proveedor':'Receptor';const links=E('div',null,'editor-links');
    for(const l of item.participantes||[]){links.append(A(E('div',null,'editor-link'),control(l,'nombre',label,null,true),control(l,'codigo','Código'),control(l,'tipo','Tipo'),button('Retirar vínculo',()=>{item.participantes=item.participantes.filter(a=>a!==l);redraw();})));}
    card.append(links,button('Añadir '+label.toLowerCase(),()=>{item.participantes.push({nombre:'',codigo:'',tipo:''});redraw();}));
   }rows.append(card);
  }};
  box.append(E('h2',title),rows,button('Añadir elemento',()=>{d.elementos.push(def(clase));redraw();}));redraw();form.append(box);
 }
 const riskBox=E('section',null,'panel editor-section'),rr=E('div');
 const drawRisks=()=>{rr.replaceChildren();for(const r of d.riesgos){rr.append(A(E('article',null,'editor-item'),control(r,'tipo','Tipo',['DESEMPENO','INTEGRIDAD']),control(r,'enunciado','Enunciado','area',true),control(r,'sujeto','Producto / agente','area'),control(r,'estado','Estado',['PROPUESTO','VALIDADO','OBSERVADO','DESCARTADO']),button('Retirar de esta revisión',()=>{d.riesgos=d.riesgos.filter(a=>a!==r);drawRisks();})));}};
 riskBox.append(E('h2','Riesgos'),rr,button('Añadir riesgo',()=>{d.riesgos.push({riesgo_origen_id:null,tipo:'DESEMPENO',enunciado:'',sujeto:'',estado:'PROPUESTO'});drawRisks();}));drawRisks();form.append(riskBox);
 const password=E('input');password.type='password';password.autocomplete='off';password.required=true;password.placeholder='Contraseña de edición';const reason=control(d,'motivo','Motivo de la modificación','area',true),status=E('p','', 'muted');status.setAttribute('role','status');const save=E('button','Guardar revisión','primary');save.type='submit';
 form.append(A(E('section',null,'panel editor-section'),E('h2','Guardar cambios'),reason,A(E('label','Contraseña de edición','editor-label'),password),E('p','La contraseña solo se usa para guardar; el tablero permanece sin inicio de sesión.','muted'),A(E('div',null,'editor-actions'),button('Cancelar',onCancel),save),status));
 form.addEventListener('submit',async e=>{e.preventDefault();save.disabled=true;status.textContent='Guardando revisión…';try{const payload={codigo:p.codigo,version:p.version_riesgos,esperada:p.revision_manual?.id??null,extraccion:p.v42?.resumen?.extraccion_activa??null,datos:d};const r=await fetch('/api/editar',{method:'POST',headers:{'Content-Type':'application/json','X-Editor-Password':password.value},body:JSON.stringify(payload)});const j=await r.json();if(!r.ok)throw new Error(j.error||'No se pudo guardar.');password.value='';status.textContent='Revisión guardada. Actualizando…';await onSave(j.id);}catch(e){status.textContent=e.message;save.disabled=false;}});
 root.append(form);
}
export function effective(p){return p.revision_manual||null;}
