import {filterProcesses,totals,families,total,countFor,csvCell} from './model.js';
const $=id=>document.getElementById(id);
const state={token:'',data:null,rows:[],version:null,page:1,size:12,detail:null,tab:'general',riskFilter:'',request:0};
const el=(tag,text='',cls='')=>{const n=document.createElement(tag);if(text!==null)n.textContent=text;if(cls)n.className=cls;return n;};
const append=(p,...children)=>{for(const c of children)if(c)p.append(c);return p;};
function reset(n){n.replaceChildren();return n;}
function number(n){return new Intl.NumberFormat('es-PE').format(Number(n||0));}
function tag(t,cls=''){return el('span',t,'tag '+cls);}
function label(v){return v||'No documentado';}
function safeLink(url,text){try{const u=new URL(url);if(u.protocol!=='https:')return el('span',text);const a=el('a',text);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a;}catch{return el('span',text);}}
function errorText(e){return e.message||'No fue posible cargar la información.';}
async function api(path,params={}){const u=new URL(path,location.origin);for(const [k,v] of Object.entries(params))if(v!==null&&v!==undefined)u.searchParams.set(k,v);const res=await fetch(u,{headers:{Authorization:'Bearer '+state.token},cache:'no-store'});const data=await res.json().catch(()=>({}));if(!res.ok){if(res.status===401){logout();}throw new Error(data.error||'Error '+res.status);}return data;}
function bar(d,i,denom=d+i){const b=el('div',null,'bar');b.setAttribute('aria-label',d+' desempeño, '+i+' integridad');const a=el('span',null,'d-fill'),c=el('span',null,'i-fill');a.style.width=(denom?100*d/denom:0)+'%';c.style.width=(denom?100*i/denom:0)+'%';return append(b,a,c);}
function metric(title,value,sub,cls=''){return append(el('article',null,'panel metric '+cls),el('small',title),el('div',number(value),'num'),el('small',sub));}
function opt(select,values,all){const prev=select.value;reset(select).append(new Option(all,''),...values.map(v=>new Option(v,v)));if(values.includes(prev))select.value=prev;}
function filters(){return {q:$('search').value,specialty:$('specialty').value,level:$('level').value,type:$('risk-type').value,sort:$('sort').value};}
function render(){
 const f=filters();state.rows=filterProcesses(state.data?.procesos||[],f);
 const a=totals(state.rows),sum=a.d+a.i,max=Math.max(1,...state.rows.map(total));
 reset($('kpis')).append(metric('Procesos',a.processes,'En la selección'),metric('Riesgos identificados',sum,number(a.proposed)+' propuestos'),metric('Desempeño',a.d,sum?Math.round(100*a.d/sum)+'% del total':'Sin datos','d'),metric('Integridad',a.i,sum?Math.round(100*a.i/sum)+'% del total':'Sin datos','i'));
 const dist=reset($('distribution'));append(dist,el('div',number(sum),'dist-number'),el('p','Riesgos asociados a los procesos filtrados','muted'),bar(a.d,a.i));
 for(const [type,v,c] of [['Desempeño',a.d,'d'],['Integridad',a.i,'i']]){append(dist,append(el('div',null,'dist-row'),append(el('span'),el('i',null,'dot '+c),document.createTextNode(type)),el('strong',number(v)+' · '+(sum?Math.round(v/sum*100):0)+'%')));}
 const fam=reset($('families')),gs=families(state.rows),m=Math.max(1,...gs.map(x=>x.d+x.i));for(const g of gs)append(fam,append(el('div',null,'family-row'),append(el('div'),el('strong',g.code),el('small',g.n+' procesos')),bar(g.d,g.i,m),el('strong',number(g.d+g.i))));if(!gs.length)fam.append(el('p','Sin procesos para los filtros seleccionados.','empty'));
 const pages=Math.max(1,Math.ceil(state.rows.length/state.size));state.page=Math.min(state.page,pages);const start=(state.page-1)*state.size;const body=reset($('processes'));
 $('result-count').textContent=number(state.rows.length)+' procesos · '+number(sum)+' riesgos en los procesos filtrados';
 for(const p of state.rows.slice(start,start+state.size)){
  const tr=el('tr'),bt=append(el('button',null,'process-link'),el('strong',p.codigo),el('span',p.nombre));bt.type='button';bt.addEventListener('click',()=>openDetail(p.codigo));
  const c=append(el('td'),bt,el('small',[p.especialidad,p.nivel?'Nivel '+p.nivel:''].filter(Boolean).join(' · '),'muted'));
  append(tr,c,append(el('td'),bar(p.desempeno,p.integridad,max)),el('td',number(p.desempeno),'num'),el('td',number(p.integridad),'num'),append(el('td',null,'num'),el('strong',number(total(p)))),append(el('td'),tag(p.version_ficha?'V'+p.version_ficha.replace(/^V/i,''):'Sin ficha',p.version_ficha?'ok':'warn')));body.append(tr);
 }
 if(!state.rows.length){const td=el('td','No se encontraron procesos.','empty');td.colSpan=6;body.append(append(el('tr'),td));}
 $('page').textContent='Página '+state.page+' de '+pages;$('prev').disabled=state.page<=1;$('next').disabled=state.page>=pages;
}
async function load(version){
 const n=++state.request;$('global-status').textContent='Consultando Neon…';$('refresh').disabled=true;
 try{const data=await api('/api/dashboard',{version});if(n!==state.request)return;state.data=data;state.version=data.version;const sel=reset($('version'));for(const v of data.versiones)sel.append(new Option(v.version,v.version));sel.value=state.version||'';opt($('specialty'),[...new Set(data.procesos.map(p=>p.especialidad).filter(Boolean))].sort(),'Todas');opt($('level'),[...new Set(data.procesos.map(p=>p.nivel).filter(Boolean))].sort(),'Todos');state.page=1;render();$('connection').textContent='Neon · conectado';$('global-status').textContent='Consulta: '+new Date(data.consultado).toLocaleString('es-PE',{timeZone:'America/Lima'})+' (Lima)';}finally{if(n===state.request)$('refresh').disabled=false;}
}
function logout(){++state.request;state.token='';state.data=null;state.detail=null;state.rows=[];reset($('processes'));reset($('detail-content'));$('workspace').hidden=true;$('login').hidden=false;$('logout').hidden=true;$('token').value='';$('connection').textContent='Sin conexión';}
function home(){++state.request;$('dashboard').hidden=false;$('detail').hidden=true;$('crumb').textContent=' / Tablero';$('global-status').textContent='';}
function panel(title,...children){return append(el('section',null,'panel'),el('h2',title),...children);}
function list(items){if(!items?.length)return el('p','No documentado en la fuente.','muted');const l=el('ul');for(const v of items)l.append(el('li',v));return l;}
function kv(items){const dl=el('dl',null,'kv');for(const [k,v] of items)dl.append(append(el('div'),el('dt',k),el('dd',label(v))));return dl;}
function table(cols,rows){if(!rows?.length)return el('p','No hay relaciones documentadas en esta sección.','muted');const t=el('table',null,'sipoc');const h=el('tr');for(const [k,title] of cols)h.append(el('th',title));const b=el('tbody');for(const row of rows){const tr=el('tr');for(const [k] of cols)tr.append(el('td',label(row[k]),'preserve'));b.append(tr);}return append(el('div',null,'table-wrap'),append(t,append(el('thead'),h),b));}
function renderDetail(){
 const p=state.detail;if(!p)return;const root=reset($('detail-content')),a={d:p.riesgos.filter(r=>r.tipo==='DESEMPENO').length,i:p.riesgos.filter(r=>r.tipo==='INTEGRIDAD').length};
 const header=append(el('header',null,'detail-header'),el('p',p.codigo+' · '+p.especialidad,'eyebrow'),el('h1',p.nombre),append(el('div',null,'meta'),tag('Nivel '+label(p.nivel)),tag(label(p.tipo_proceso)),tag(number(a.d)+' desempeño','d'),tag(number(a.i)+' integridad','i'),tag(p.version_riesgos||'Sin versión')));root.append(header);
 const nav=el('nav',null,'detail-nav');nav.setAttribute('aria-label','Información del proceso');for(const [id,title] of [['general','Ficha general'],['flujo','Entradas y productos'],['riesgos','Riesgos ('+(a.d+a.i)+')'],['registros','Registros'],['fuentes','Fuentes']]){const b=el('button',title,state.tab===id?'active':'');b.setAttribute('aria-current',state.tab===id?'page':'false');b.addEventListener('click',()=>{state.tab=id;renderDetail();});nav.append(b);}root.append(nav);
 const grid=el('div',null,'detail-grid');root.append(grid);
 if(state.tab==='general'){
  grid.append(panel('Identificación',kv([['Código',p.codigo],['Denominación / descripción disponible',p.nombre],['Dueño del proceso',p.dueno],['Nivel del proceso',p.nivel],['Tipo de proceso',p.tipo_proceso],['Especialidad',p.especialidad],['Versión de ficha',p.version_ficha]])),panel('Objetivo del proceso',el('p',label(p.objetivo))),panel('Objetivos estratégicos',list(p.estrategicos)),panel('Roles del BPMN',list(p.roles)));return;
 }
 if(state.tab==='flujo'){
  const cols=[['proveedor','Proveedor de elemento de entrada'],['entrada','Elemento de entrada'],['producto','Producto'],['receptor','Receptor del producto']];
  const main=panel('Relaciones documentadas',el('p','Fuente: ficha '+label(p.version_ficha)+' · '+(p.relaciones?.length||0)+' relaciones.','muted'),table(cols,p.relaciones));main.classList.add('wide');if(p.relacion_estado==='SIN_VINCULACION')main.insertBefore(el('div','La ficha indica que no se acreditó una asociación causal completa. Las entradas y salidas se presentan de manera independiente.','notice'),main.lastChild);grid.append(main);
  grid.append(panel('Entradas pendientes de vinculación',table([['proveedor','Proveedor'],['entrada','Entrada']],p.entradas_pendientes)),panel('Salidas pendientes de vinculación',table([['producto','Producto'],['receptor','Receptor']],p.salidas_pendientes)),panel('Inventario de productos del BPMN',list(p.productos)));return;
 }
 if(state.tab==='riesgos'){
  const s=el('select');s.setAttribute('aria-label','Filtrar riesgos por tipo');for(const [v,t] of [['','Todos los tipos'],['DESEMPENO','Desempeño'],['INTEGRIDAD','Integridad']])s.append(new Option(t,v));s.value=state.riskFilter;s.addEventListener('change',()=>{state.riskFilter=s.value;renderDetail();});
  const box=panel('Riesgos asociados',el('p','Los enunciados son propuestas documentales, no hechos comprobados.','muted'),s);box.classList.add('wide');const rr=p.riesgos.filter(r=>!state.riskFilter||r.tipo===state.riskFilter);
  for(const r of rr){const d=r.tipo==='DESEMPENO';box.append(append(el('article',null,'risk-row'),append(el('div',null,'risk-meta'),tag((d?'Desempeño':'Integridad')+' '+r.numero,d?'d':'i'),tag(r.estado,r.estado==='PROPUESTO'?'warn':'')),el('p',r.enunciado),el('small',(d?'Producto: ':'Agente: ')+label(r.sujeto))));}if(!rr.length)box.append(el('p','Sin riesgos de este tipo.','empty'));grid.append(box);return;
 }
 if(state.tab==='registros'){const box=panel('Registros de proceso ('+(p.registros?.length||0)+')',list(p.registros));box.classList.add('wide');grid.append(box);return;}
 const source=panel('Trazabilidad documental',append(el('div',null,'source-row'),el('h3','Archivo fuente de la ficha'),safeLink(p.ficha_url,label(p.archivo))),append(el('div',null,'source-row'),el('h3','Diagrama Bizagi original'),safeLink(p.bpm_url,label(p.bpm_nombre))),append(el('div',null,'source-row'),el('h3','Ruta de modelos'),safeLink(p.carpeta_bpm_url,'Carpeta de modelos Bizagi')),append(el('div',null,'source-row'),el('h3','Documento fuente de riesgos'),el('p',label(p.archivo_riesgos)),el('p','Versión '+label(p.version_riesgos)+' · '+label(p.estado_fuente))),el('p',label(p.observacion),'muted'));source.classList.add('wide');grid.append(source);
}
async function openDetail(code){const n=++state.request;state.tab='general';state.riskFilter='';state.detail=null;$('dashboard').hidden=true;$('detail').hidden=false;$('crumb').textContent=' / '+code;reset($('detail-content')).append(el('p','Cargando ficha…','muted'));try{const p=await api('/api/proceso',{codigo:code,version:state.version});if(n!==state.request)return;state.detail=p;renderDetail();window.scrollTo({top:0,behavior:'smooth'});}catch(e){if(n===state.request)reset($('detail-content')).append(el('p',errorText(e),'notice'));}}
$('login-form').addEventListener('submit',async e=>{e.preventDefault();state.token=$('token').value;$('login-status').textContent='Verificando acceso…';try{await load();$('login').hidden=true;$('workspace').hidden=false;$('logout').hidden=false;$('token').value='';home();$('login-status').textContent='';}catch(e){$('login-status').textContent=errorText(e);}});
$('logout').addEventListener('click',logout);$('home').addEventListener('click',home);$('version').addEventListener('change',()=>load($('version').value).catch(e=>$('global-status').textContent=errorText(e)));$('refresh').addEventListener('click',()=>load(state.version).catch(e=>$('global-status').textContent=errorText(e)));
for(const k of ['search','specialty','level','risk-type','sort'])$(k).addEventListener(k==='search'?'input':'change',()=>{state.page=1;render();});
$('prev').addEventListener('click',()=>{state.page--;render()});$('next').addEventListener('click',()=>{state.page++;render()});
$('export').addEventListener('click',()=>{const columns=[['codigo','Código'],['nombre','Proceso'],['especialidad','Especialidad'],['nivel','Nivel'],['dueno','Dueño'],['desempeno','Desempeño'],['integridad','Integridad'],['version_ficha','Versión ficha']];const csv=[columns.map(c=>csvCell(c[1])).join(';'),...state.rows.map(r=>columns.map(c=>csvCell(r[c[0]])).join(';'))].join('\r\n');const url=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));const a=el('a');a.href=url;a.download='riesgos-procesos-'+(state.version||'consulta')+'.csv';a.click();URL.revokeObjectURL(url);});
const root=document.documentElement;try{root.dataset.theme=localStorage.getItem('riesgos-theme')||'light';}catch{root.dataset.theme='light';}
$('theme').addEventListener('click',()=>{root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('riesgos-theme',root.dataset.theme);}catch{}});
