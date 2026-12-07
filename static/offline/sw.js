const CACHE='adelinha-offline-shell-v12';
// Keep the previous generic cache while already-open v11 pages finish updating.
const PREVIOUS='adelinha-offline-shell-v11';
const SHELL='/static/offline/index.html';
const ASSETS=[SHELL,'/static/text_normalization.js','/static/offline/offline.css','/static/offline/offline.js','/static/offline/finance.js','/static/offline/qrcode.js'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('adelinha-offline-shell-')&&key!==CACHE&&key!==PREVIOUS).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
async function shellAsset(path){const cache=await caches.open(CACHE);return await cache.match(path)||fetch(path);}
self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url);
 if(event.request.method!=='GET'||url.origin!==self.location.origin)return;
 if(url.pathname.startsWith('/offline/api/'))return;
 if(ASSETS.includes(url.pathname)){
  event.respondWith(shellAsset(url.pathname));
 }else if(event.request.mode==='navigate'&&url.pathname==='/offline/'){
  // Do not follow online login redirects when opening the prepared offline app.
  event.respondWith(shellAsset(SHELL));
 }
});