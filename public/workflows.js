import {makeZip} from './zip.js';
const $=id=>document.getElementById(id);
const E=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x;};
const norm=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
function canonical(p){return p.codigo;}
function download(blob,name){const u=URL.createObjectURL(blob),a=E('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
async function response(r){if(!r.ok){const j=await r.json().catch(()=>({}));throw Error(j.error||'HTTP '+r.status);}return r;}
export function setupWorkflows({getData,reload}){
 const b=$('bulk-dialog'),s=$('sync-dialog');let selected=new Set(),batch=[],running=false,stopped=false,syncBusy=false,changes=[];
 function visible(){const q=norm($('bulk-search').value);return batch.filter(p=>norm([p.codigo,p.codigo_normalizado,p.nombre].join(' ')).includes(q));}
 function draw(){const root=$('bulk-list');root.replaceChildren();for(const p of visible()){const l=E('label',null,'bulk-row'),c=E('input');c.type='checkbox';c.checked=selected.has(p.codigo);c.disabled=running||!p.extraccion_activa;c.addEventListener('change',()=>{if(c.checked)selected.add(p.codigo);else selected.delete(p.codigo);count();});const txt=E('span',(p.codigo_normalizado||p.codigo)+' '+p.nombre);txt.append(E('small',p.extraccion_activa?'Extracción activa'+(p.revision_manual?' · Revisión manual':''):'Sin extracción activa; generación bloqueada'));l.append(c,txt);root.append(l);}count();}
 function count(){$('bulk-count').textContent=selected.size+' seleccionados';$('bulk-run').disabled=running||!selected.size;}
 $('bulk-word').addEventListener('click',()=>{batch=[...(getData()?.procesos||[])];selected=new Set();$('bulk-search').value='';$('bulk-status').textContent='';$('bulk-progress').value=0;draw();b.showModal();});
 $('bulk-search').addEventListener('input',draw);$('bulk-all').addEventListener('click',()=>{for(const p of visible())if(p.extraccion_activa)selected.add(p.codigo);draw();});$('bulk-none').addEventListener('click',()=>{selected.clear();draw();});$('bulk-stop').addEventListener('click',()=>{stopped=true;$('bulk-status').textContent='Se detendrá al finalizar la ficha en curso.';});
 b.addEventListener('cancel',e=>{if(running)e.preventDefault();});
 $('bulk-run').addEventListener('click',async()=>{
  if(running||!selected.size)return;const jobs=batch.filter(p=>selected.has(p.codigo));const format=$('bulk-format').value,manual=$('bulk-manual').checked,version=getData()?.version;
  running=true;stopped=false;for(const id of ['bulk-all','bulk-none','bulk-format','bulk-manual','bulk-search'])$(id).disabled=true;b.querySelector('.close-dialog').disabled=true;$('bulk-stop').disabled=false;draw();
  const entries=[],report=[];let totalBytes=0;const progress=$('bulk-progress');progress.max=jobs.length;progress.value=0;
  try{
   for(const p of jobs){if(stopped)break;const mode=manual&&p.revision_manual?'manual':'fuente';$('bulk-status').textContent='Generando '+p.codigo+' ('+(report.length+1)+'/'+jobs.length+')…';
    try{const u=new URL('/api/ficha',location.origin);u.searchParams.set('codigo',canonical(p));u.searchParams.set('version',version);u.searchParams.set('modo',mode);u.searchParams.set('formato',format);const r=await response(await fetch(u,{cache:'no-store'}));const blob=await r.blob();if(blob.size===0)throw Error('Respuesta vacía');if(totalBytes+blob.size>350*1024*1024)throw Error('Límite del lote: 350 MB. Genere en grupos menores.');
     const code=String(p.codigo).replace(/[^a-zA-Z0-9._-]/g,'');const supplied=(r.headers.get('Content-Disposition')||'').match(/filename="([^"]+)"/)?.[1];let name=(supplied||(code+'_FICHA_V42.'+format)).replace(/[^a-zA-Z0-9._-]/g,'_');if(entries.some(e=>e.name===name))name=code+'__'+name;entries.push({name,blob});totalBytes+=blob.size;report.push({codigo:p.codigo,nombre:p.nombre,modo:mode,estado:'GENERADO',archivo:name});
    }catch(e){report.push({codigo:p.codigo,nombre:p.nombre,modo:mode,estado:'ERROR',detalle:e.message});}
    progress.value=report.length;
   }
   for(const p of jobs.slice(report.length))report.push({codigo:p.codigo,nombre:p.nombre,estado:'NO_PROCESADO'});
   entries.push({name:'RESULTADO_GENERACION.json',blob:new Blob([JSON.stringify({version,fecha:new Date().toISOString(),resultados:report},null,2)],{type:'application/json'})});
   download(await makeZip(entries),'Fichas_V42_'+new Date().toISOString().slice(0,10)+'.zip');$('bulk-status').textContent=report.filter(x=>x.estado==='GENERADO').length+' generadas, '+report.filter(x=>x.estado==='ERROR').length+' con error, '+report.filter(x=>x.estado==='NO_PROCESADO').length+' no procesadas. Consulta el reporte incluido.';
  }catch(e){$('bulk-status').textContent=e.message;}finally{running=false;for(const id of ['bulk-all','bulk-none','bulk-format','bulk-manual','bulk-search'])$(id).disabled=false;b.querySelector('.close-dialog').disabled=false;$('bulk-stop').disabled=true;draw();}
 });
 async function sync(payload){const r=await response(await fetch('/api/sincronizar',{method:'POST',headers:{'Content-Type':'application/json','X-Editor-Password':$('sync-password').value},body:JSON.stringify(payload),cache:'no-store'}));return r.json();}
 function setBusy(x){syncBusy=x;$('sync-scan').disabled=x;$('sync-apply').disabled=x||!changes.length;s.querySelector('.close-dialog').disabled=x;$('sync-password').disabled=x;}
 function addResult(t){$('sync-results').append(E('div',t,'bulk-row'));}
 $('sync-bpm').addEventListener('click',()=>{changes=[];$('sync-password').value='';$('sync-results').replaceChildren();$('sync-progress').value=0;$('sync-status').textContent='';setBusy(false);s.showModal();});
 s.addEventListener('cancel',e=>{if(syncBusy)e.preventDefault();});s.addEventListener('close',()=>{$('sync-password').value='';});
 $('sync-scan').addEventListener('click',async()=>{if(syncBusy)return;changes=[];setBusy(true);$('sync-results').replaceChildren();$('sync-status').textContent='Consultando Drive y Neon…';try{const j=await sync({accion:'inventario'});changes=j.cambios||[];for(const item of changes)addResult(item.estado+' · '+item.nombre);$('sync-status').textContent=j.total+' archivos BPMN · '+j.sin_cambios+' sin cambios · '+changes.length+' por procesar.';}catch(e){$('sync-status').textContent=e.message;}finally{setBusy(false);}});
 $('sync-apply').addEventListener('click',async()=>{if(syncBusy||!changes.length)return;const jobs=changes.slice();setBusy(true);$('sync-results').replaceChildren();$('sync-progress').max=jobs.length;$('sync-progress').value=0;const failed=[];let done=0;try{for(const item of jobs){$('sync-status').textContent='Procesando '+item.nombre+' ('+(done+1)+'/'+jobs.length+')…';try{const j=await sync({accion:'importar',id:item.id});addResult(j.estado+' · '+item.nombre+(j.extraccion?' · extracción '+j.extraccion:'')+(j.observacion?' · '+j.observacion:''));}catch(e){failed.push(item);addResult('ERROR · '+item.nombre+' · '+e.message);}done++;$('sync-progress').value=done;}changes=failed;try{await reload();}catch(e){addResult('No fue posible recargar el tablero: '+e.message);}$('sync-status').textContent=(done-failed.length)+' procesados · '+failed.length+' con error. Los candidatos en conciliación conservan su historial.';}finally{setBusy(false);}});
}
