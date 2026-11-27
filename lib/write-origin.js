// Defensa CSRF: no constituye autenticación.
function sameOrigin(headers,production=process.env.VERCEL==='1'){
 const host=headers.host,origin=headers.origin,site=headers['sec-fetch-site'];
 if(typeof host!=='string'||typeof origin!=='string'||(site&&site!=='same-origin'))return false;
 try{const u=new URL(origin);return u.origin===origin&&u.host.toLowerCase()===host.toLowerCase()&&(u.protocol==='https:'||(!production&&u.protocol==='http:'))&&!u.username&&!u.password;}catch{return false;}
}
module.exports={sameOrigin};
