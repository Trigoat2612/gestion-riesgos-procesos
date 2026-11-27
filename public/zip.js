// ZIP STORE (sin recomprimir DOCX/ZIP), descarga local y sin límite de respuesta masiva de Vercel.
const enc=new TextEncoder();
const crcTable=Uint32Array.from({length:256},(_,n)=>{for(let k=0;k<8;k++)n=(n&1)?0xedb88320^(n>>>1):n>>>1;return n>>>0;});
export function crc32(bytes){let c=0xffffffff;for(const b of bytes)c=crcTable[(c^b)&255]^(c>>>8);return (c^0xffffffff)>>>0;}
export async function makeZip(entries){
 if(entries.length>65535)throw Error('Demasiados archivos.');
 let offset=0,centralSize=0;const local=[],central=[];const names=new Set();
 for(const {name,blob} of entries){
  if(!name||/[\\/]/.test(name)||names.has(name))throw Error('Nombre de archivo duplicado o inválido.');names.add(name);
  const n=enc.encode(name),bytes=new Uint8Array(await blob.arrayBuffer()),size=bytes.length,crc=crc32(bytes);
  if(n.length>65535||offset+size+30+n.length>=0xffffffff)throw Error('El lote supera el tamaño ZIP admitido.');
  const h=new Uint8Array(30+n.length),v=new DataView(h.buffer);v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(6,0x800,true);v.setUint16(12,33,true);v.setUint32(14,crc,true);v.setUint32(18,size,true);v.setUint32(22,size,true);v.setUint16(26,n.length,true);h.set(n,30);local.push(h,blob);
  const c=new Uint8Array(46+n.length),w=new DataView(c.buffer);w.setUint32(0,0x02014b50,true);w.setUint16(4,20,true);w.setUint16(6,20,true);w.setUint16(8,0x800,true);w.setUint16(14,33,true);w.setUint32(16,crc,true);w.setUint32(20,size,true);w.setUint32(24,size,true);w.setUint16(28,n.length,true);w.setUint32(42,offset,true);c.set(n,46);central.push(c);centralSize+=c.length;offset+=h.length+size;
 }
 if(offset+centralSize+22>=0xffffffff)throw Error('El lote supera el tamaño ZIP admitido.');
 const e=new Uint8Array(22),v=new DataView(e.buffer);v.setUint32(0,0x06054b50,true);v.setUint16(8,entries.length,true);v.setUint16(10,entries.length,true);v.setUint32(12,centralSize,true);v.setUint32(16,offset,true);
 return new Blob([...local,...central,e],{type:'application/zip'});
}
