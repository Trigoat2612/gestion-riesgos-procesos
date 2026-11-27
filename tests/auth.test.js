const test=require('node:test'),assert=require('node:assert/strict');
const {handler}=require('../lib/auth');const {validCode,validVersion}=require('../lib/queries');
function response(){return {headers:{},setHeader(k,v){this.headers[k]=v;},end(v){this.body=JSON.parse(v);}};}
test('GET sin token accede al manejador',async()=>{const res=response();await handler((req,res)=>{res.statusCode=200;res.end(JSON.stringify({ok:true}));})({method:'GET',headers:{}},res);assert.equal(res.statusCode,200);assert.deepEqual(res.body,{ok:true});});
test('métodos de escritura rechazados',async()=>{const res=response();await handler(()=>assert.fail('No debe ejecutarse'))({method:'POST',headers:{}},res);assert.equal(res.statusCode,405);assert.equal(res.headers.Allow,'GET');});
test('validación de parámetros',()=>{assert.equal(validCode('M.4.1.1'),true);assert.equal(validCode("x' OR 1=1"),false);assert.equal(validVersion('V2_BPMN'),true);assert.equal(validVersion('../'),false);});
