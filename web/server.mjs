import {createServer} from 'node:http';
import {timingSafeEqual} from 'node:crypto';
import {readFileSync,existsSync,mkdirSync,renameSync,writeFileSync,createReadStream,statSync} from 'node:fs';
import {join,dirname} from 'node:path';
import {homedir} from 'node:os';
import {operate} from './desk.ts';
process.umask(0o077);
const root=import.meta.dirname, pub=join(root,'public');
const config=process.env.KURUM_DIR||join(homedir(),'.config/kutuphane-programi');
const folder=process.env.DATA_DIR||join(homedir(),'.local/share/kutuphane-web');
mkdirSync(folder,{recursive:true,mode:0o700});
const file=join(folder,'state.json');
const load=(path,def)=>existsSync(path)?JSON.parse(readFileSync(path,'utf8')):def;
const read=()=>load(file,{books:null,updated:''});
const key=process.env.WRITER_KEY||'';
const secret=process.env.API_SETTINGS_ENCRYPTION_KEY||'';
if(key&&!/^[a-f0-9]{64}$/.test(key))throw Error('WRITER_KEY geçersiz');
const opts=load(join(config,'kurum.json'),{});
const list=load(join(config,'secki.json'),[]);
if(!Array.isArray(list)||!list.every(b=>Array.isArray(b)&&typeof b[0]==='string'&&typeof b[1]==='string'&&Number.isInteger(b[2])&&b[2]>=0&&b[2]<=9&&/^[a-z0-9_-]+$/i.test(b[3])))throw Error('Seçki biçimini kontrol edin');
const media=name=>existsSync(join(config,name));
const site={program:opts.program||'Kütüphane Programı',kurum:opts.kurum||'',iletisim:opts.iletisim||'',
 logo:media('logo.png'),photo:media('foto.png'),video:media('rehber.mp4'),classes:load(join(root,'dewey.json'),[]),list,
 kotalar:opts.kotalar||[['Türk edebiyatı',3],['Tarih',2],['Bilim',2],['Din · İslam',1],['Din',1],['Sanat',1]]};
const embedded='<script type="application/json" id="site">'+JSON.stringify(site).replaceAll('<','\\u003c')+'</script>';
const home=readFileSync(join(pub,'index.html'),'utf8').replace('<body>',()=>'<body>'+embedded);
const catalog='<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/catalog.css"><body>'+embedded+'<div id="root"></div><script defer src="/catalog.js"></script></body></html>';
const error=(status,error)=>Response.json({error},{status});
let queue=Promise.resolve();
async function update(action,x){
 const db=read();
 function save(){
  writeFileSync(file+'.tmp',JSON.stringify(db),{mode:0o600});
  renameSync(file+'.tmp',file);return true
 }
 if(!action){
  if(db.desk?.active)return error(409,'Önce rezervasyonları kapatın.');
  if(!Array.isArray(x)||x.length>50000||!x.every(b=>Array.isArray(b)&&b.length===9&&[0,2,3,4,5,7].every(i=>typeof b[i]==='string')&&Number.isInteger(b[1])&&Number.isInteger(b[8])&&b[1]>=0&&b[8]>=b[1]&&(b[6]===null||Number.isInteger(b[6]))))return error(400,'Geçersiz katalog');
  db.books=x;db.updated=new Date().toISOString();save();return Response.json({saved:x.length})
 }
 if((x.active||db.desk?.active)&&(secret.length<32||secret===key))return error(503,'Rezervasyon anahtarı eksik');
 return await operate(db,action,x,save)||error(409,'Tekrar deneyin')
}
async function api(req){
 if(req.method==='GET'){
  const db=read(),enabled=!!db.desk?.active;
  return Response.json({books:db.books,updated:db.updated,enabled,held:enabled?db.desk.counts:[]})
 }
 if(req.method!=='POST'||!req.headers['content-type']?.startsWith('application/json'))return error(405,'Geçersiz istek');
 const action=req.headers['x-library-action']||'';
 if(['desk_request','desk_status'].includes(action)){
  if(req.headers['sec-fetch-site']==='cross-site')return error(403,'Geçersiz kaynak')
 }else{
  const supplied=req.headers['x-library-key']||'';
  if(!key||!/^[a-f0-9]{64}$/.test(supplied)||!timingSafeEqual(Buffer.from(key),Buffer.from(supplied)))return error(401,'Anahtar gerekli');
  if(!['','desk_read','desk_write'].includes(action))return error(400,'Desteklenmeyen işlem')
 }
 const chunks=[];let size=0;
 for await(const chunk of req){
  if((size+=chunk.length)>(action==='desk_request'||action==='desk_status'?16384:8000000))return error(413,'Boyut sınırı');
  chunks.push(chunk)
 }
 let data;try{data=JSON.parse(Buffer.concat(chunks).toString())}catch{return error(400,'JSON bekleniyor')}
 if(!data||typeof data!=='object')return error(400,'Geçersiz veri');
 const job=queue.then(()=>update(action,data));queue=job.catch(()=>{});return job
}
const types={css:'text/css',js:'text/javascript',svg:'image/svg+xml',png:'image/png',webp:'image/webp',mp4:'video/mp4'};
createServer(async(req,res)=>{
 try{
  const path=req.url.split('?')[0];
  res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('Referrer-Policy','no-referrer');
  function send(body,type='text/html; charset=utf-8',status=200){res.writeHead(status,{'Content-Type':type});res.end(body)}
  if(path==='/api/kutuphane'){const r=await api(req);return send(await r.text(),'application/json',r.status)}
  if(['/','/kutuphanem','/kutuphanem/'].includes(path))return send(home);
  if(['/kutuphane','/kutuphane/'].includes(path))return send(catalog);
  if(path==='/site.webmanifest')return send(JSON.stringify({...load(join(pub,'site.webmanifest'),{}),name:site.program,short_name:site.program,icons:[{src:'/icon.svg',sizes:'any',type:'image/svg+xml'}]}),'application/manifest+json');
  let filename;
  if(/^\/[a-z-]+\.(js|css|svg)$/.test(path))filename=join(pub,path);
  if(['/logo.png','/foto.png','/rehber.mp4'].includes(path)||/^\/covers\/[a-z0-9_-]+\.webp$/i.test(path))filename=join(config,path);
  if(!filename||!existsSync(filename))return send('Bulunamadı','text/plain',404);
  const n=statSync(filename).size;
  const range=/^bytes=(\d+)-(\d*)$/.exec(req.headers.range||'');
  const start=range?Number(range[1]):0,end=range?.[2]?Math.min(n-1,Number(range[2])):n-1;
  if(start>end)return send('','text/plain',416);
  if(range)res.setHeader('Content-Range',`bytes ${start}-${end}/${n}`);
  res.writeHead(range?206:200,{'Content-Type':types[path.split('.').pop()],'Content-Length':end-start+1,'Accept-Ranges':'bytes'});
  createReadStream(filename,{start,end}).on('error',()=>res.destroy()).pipe(res);
 }catch{res.writeHead(500);res.end()}
}).listen(Number(process.env.PORT||3000),'127.0.0.1');
