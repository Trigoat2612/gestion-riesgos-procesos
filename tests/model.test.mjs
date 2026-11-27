import test from 'node:test';import assert from 'node:assert/strict';import {filterProcesses,totals,families,csvCell} from '../public/model.js';
const data=[{codigo:'M.4.1.1',nombre:'Calificación',especialidad:'LABORAL',nivel:'02',desempeno:3,integridad:2,estados:{PROPUESTO:5}},{codigo:'M.4.2.1',nombre:'Trámite',especialidad:'LABORAL',nivel:'03',desempeno:4,integridad:0,estados:{VALIDADO:4}}];
test('totales exactos',()=>assert.deepEqual(totals(data),{processes:2,d:7,i:2,proposed:5}));
test('búsqueda sin tildes',()=>assert.equal(filterProcesses(data,{q:'calificacion'}).length,1));
test('filtro por integridad y nivel',()=>assert.equal(filterProcesses(data,{type:'INTEGRIDAD',level:'03'}).length,0));
test('orden por tipo',()=>assert.equal(filterProcesses(data,{type:'DESEMPENO'})[0].codigo,'M.4.2.1'));
test('familias conservan totales',()=>assert.equal(families(data).reduce((n,x)=>n+x.d+x.i,0),9));
test('CSV protege fórmulas',()=>assert.equal(csvCell('=1+1'), `"'=1+1"`));
