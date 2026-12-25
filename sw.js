/* ily Echo 纯音频播放器 Service Worker v5.0
   分仓：pe-shell（骨架）/ pe-data（课 JSON）/ pe-audio（离线下载的 mp3）
   关键：media element seek 依赖 HTTP Range——缓存命中的音频响应必须手工切片成 206，
   否则离线播放无法定位（本地无 Range 的 SimpleHTTPRequestHandler 已实测假阴性）。
   完整版应用（两段流程/排程/复习）回溯：git tag v4.3-full。 */
const SHELL='pe-shell-v5.4';
const DATA='pe-data-v5';
const AUDIO='pe-audio-v5';
const SHELL_FILES=[
  './','./index.html','./install.html','./manifest.json',
  './icon-192.png','./icon-512.png','./apple-touch-icon.png','./favicon.png',
  './covers/nce2_book.jpg','./covers/nce1_book.jpg',
  /* data JSON 很小（~1MB 总量），install 一次预缓存——页面首载即离线可用，
     否则 SW 接管前的请求直连网络不入缓存（实测 96 缺 3、catalog 全缺） */
  './catalog.json',
  ...Array.from({length:96},(_,i)=>'./data/L'+String(i+1).padStart(2,'0')+'.json')
];

self.addEventListener('install',e=>{
  e.waitUntil(caches.open(SHELL).then(c=>c.addAll(SHELL_FILES)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',e=>{
  e.waitUntil((async()=>{
    for(const k of await caches.keys()){
      if(![SHELL,DATA,AUDIO].includes(k)) await caches.delete(k);   /* 清旧仓（含旧应用 el2-*） */
    }
    await self.clients.claim();
  })());
});

/* Range 头解析 → 从完整缓存响应手工切 206 */
function rangeResponse(req,full){
  return (async()=>{
    const buf=await full.clone().arrayBuffer();
    const m=(req.headers.get('range')||'').match(/bytes=(\d*)-(\d*)/);
    if(!m) return full;
    const start=m[1]?+m[1]:0;
    let end=m[2]?+m[2]:buf.byteLength-1;
    if(isNaN(start)||start>=buf.byteLength){
      return new Response(null,{status:416,headers:{'Content-Range':'bytes */'+buf.byteLength}});
    }
    end=Math.min(end,buf.byteLength-1);
    return new Response(buf.slice(start,end+1),{
      status:206,statusText:'Partial Content',
      headers:{
        'Content-Range':'bytes '+start+'-'+end+'/'+buf.byteLength,
        'Content-Length':String(end-start+1),
        'Content-Type':full.headers.get('Content-Type')||'audio/mpeg',
        'Accept-Ranges':'bytes'
      }
    });
  })();
}

self.addEventListener('fetch',e=>{
  const req=e.request;
  if(req.method!=='GET') return;
  const url=new URL(req.url);
  if(url.origin!==location.origin) return;

  /* 1) 音频：缓存优先 + Range 206 切片；未缓存时完整下载入库再切片
        （Cache API 不接受 206 —— 转发带 Range 的请求会 put 失败，必须去头完整下载） */
  if(url.pathname.includes('/audio/')||url.pathname.endsWith('.mp3')){
    e.respondWith((async()=>{
      const c=await caches.open(AUDIO);
      const hit=await c.match(url.pathname);
      if(hit) return req.headers.has('range')?rangeResponse(req,hit):hit;
      try{
        const full=await fetch(url.pathname);   /* 剥离 Range 头，拿完整响应 */
        if(full.ok){
          await c.put(url.pathname,full.clone());
          return req.headers.has('range')?rangeResponse(req,full):full;
        }
        return full;
      }catch(err){ return new Response('',{status:504}); }
    })());
    return;
  }

  /* 2) 课数据 JSON：stale-while-revalidate（预缓存项在 SHELL，先全局匹配再后台更新） */
  if(url.pathname.includes('/data/')||url.pathname.includes('catalog.json')){
    e.respondWith((async()=>{
      const hit=await caches.match(req);
      const netP=fetch(req).then(r=>{
        if(r.ok) caches.open(DATA).then(c=>c.put(req,r.clone()));
        return r;
      }).catch(()=>null);
      return hit||await netP||new Response('{}',{headers:{'Content-Type':'application/json'}});
    })());
    return;
  }

  /* 3) 骨架：cache-first，后台更新 */
  e.respondWith((async()=>{
    const c=await caches.open(SHELL);
    const hit=await c.match(req,{ignoreSearch:true});
    if(hit){ fetch(req).then(r=>{ if(r.ok) c.put(req,r.clone()); }).catch(()=>{}); return hit; }
    try{
      const net=await fetch(req);
      if(net.ok) c.put(req,net.clone());
      return net;
    }catch(err){ return new Response('离线', {status:504}); }
  })());
});
