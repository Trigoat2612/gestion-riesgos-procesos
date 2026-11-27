const http=require('node:http');
const fs=require('node:fs/promises');
const path=require('node:path');
const routes={'/api/dashboard':require('./api/dashboard'),'/api/proceso':require('./api/proceso'),'/api/editar':require('./api/editar')};
const assets={'/':'index.html','/index.html':'index.html','/app.js':'app.js','/styles.css':'styles.css','/model.js':'model.js','/editor.js':'editor.js','/workflows.js':'workflows.js','/zip.js':'zip.js'};
const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8'};
http.createServer(async(req,res)=>{
  res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','no-referrer');res.setHeader('X-Frame-Options','DENY');
  res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'");
  try{
    const u=new URL(req.url,'http://localhost');
    if(Object.hasOwn(routes,u.pathname))return await routes[u.pathname](req,res);
    if(!Object.hasOwn(assets,u.pathname)||req.method!=='GET'){res.statusCode=404;return res.end('No encontrado');}
    const file=assets[u.pathname];res.setHeader('Content-Type',mime[path.extname(file)]);res.end(await fs.readFile(path.join(__dirname,'public',file)));
  }catch(e){res.statusCode=500;res.end('Error de servidor');}
}).listen(Number(process.env.PORT||3000),()=>console.log('Servidor disponible en el puerto '+(process.env.PORT||3000)));
