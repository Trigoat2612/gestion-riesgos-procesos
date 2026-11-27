export const normal=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
export const total=p=>Number(p.desempeno||0)+Number(p.integridad||0);
export const countFor=(p,t)=>t==='DESEMPENO'?Number(p.desempeno||0):t==='INTEGRIDAD'?Number(p.integridad||0):total(p);
export function filterProcesses(rows,{q='',specialty='',level='',type='',sort='total'}={}){
 const term=normal(q.trim());
 return rows.filter(p=>(!term||normal([p.codigo,p.codigo_normalizado,p.nombre,p.dueno].join(' ')).includes(term))&&(!specialty||p.especialidad===specialty)&&(!level||p.nivel===level)&&(!type||countFor(p,type)>0)).sort((a,b)=>sort==='code'?a.codigo.localeCompare(b.codigo,'es',{numeric:true}):sort==='name'?a.nombre.localeCompare(b.nombre,'es'):countFor(b,type)-countFor(a,type)||a.codigo.localeCompare(b.codigo,'es',{numeric:true}));
}
export function totals(rows){return rows.reduce((a,p)=>({processes:a.processes+1,d:a.d+Number(p.desempeno||0),i:a.i+Number(p.integridad||0),proposed:a.proposed+Number(p.estados?.PROPUESTO||0)}),{processes:0,d:0,i:0,proposed:0});}
export function families(rows){const groups=new Map();for(const p of rows){const key=p.codigo.split('.').slice(0,3).join('.');const g=groups.get(key)||{code:key,d:0,i:0,n:0};g.d+=Number(p.desempeno||0);g.i+=Number(p.integridad||0);g.n++;groups.set(key,g);}return [...groups.values()].sort((a,b)=>a.code.localeCompare(b.code,'es',{numeric:true}));}
export function csvCell(value){let s=String(value??'');if(/^[\s]*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}
