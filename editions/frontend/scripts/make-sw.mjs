import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
function walk(dir) { return readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(join(dir,e.name)):[join(dir,e.name)]); }
const paths=walk('dist').filter(x=>!x.endsWith('sw.js')).sort();
const hash=createHash('sha256'); for(const p of paths)hash.update(readFileSync(p));
const urls=paths.map(p=>'/'+p.slice(5).replaceAll('\\','/'));
writeFileSync('dist/sw.js',`const CACHE=${JSON.stringify('privatemind-browser-'+hash.digest('hex').slice(0,12))};
const FILES=${JSON.stringify(urls)};
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('privatemind-browser-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;
if(r.mode==='navigate'&&u.pathname==='/'){e.respondWith(fetch(r).catch(()=>caches.match('/index.html',{cacheName:CACHE})));return;}
if(FILES.includes(u.pathname))e.respondWith(caches.open(CACHE).then(c=>c.match(u.pathname)).then(x=>x||fetch(r)));});
`);
