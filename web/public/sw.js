// Scoped exclusively to /. No Kütüphane Programı cache or offline database changes.
self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
 const request=event.request,url=new URL(request.url);
 if(request.method!=='GET'||url.origin!==self.location.origin||!url.pathname.startsWith('/'))return;
 if(request.mode==='navigate'){
  event.respondWith(fetch(request).catch(()=>new Response('Kütüphaneye ulaşmak için internet bağlantısı gerekiyor.',{status:503,headers:{'Content-Type':'text/plain;charset=utf-8'}})));
 }
});
