const enc=new TextEncoder(), dec=new TextDecoder();
const COOKIE='__Host-pmcloud', MAX=128*1024;
const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"};
class Failure extends Error {constructor(status,message){super(message);this.status=status;}}
const fail=(s,m)=>{throw new Failure(s,m);};
const reply=(data,status=200,extra={})=>new Response(JSON.stringify(data),{status,headers:{...headers,'Content-Type':'application/json',...extra}});
const random=n=>crypto.getRandomValues(new Uint8Array(n));
const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('');
const bytes=h=>Uint8Array.from(h.match(/../g),x=>parseInt(x,16));
const b64=b=>{let s='';for(const x of new Uint8Array(b))s+=String.fromCharCode(x);return btoa(s);};
const unb64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const sha=async s=>hex(await crypto.subtle.digest('SHA-256',enc.encode(s)));
function equal(a,b){if(typeof a!=='string'||typeof b!=='string'||a.length!==b.length)return false;let x=0;for(let i=0;i<a.length;i++)x|=a.charCodeAt(i)^b.charCodeAt(i);return x===0;}
function keyBytes(env){if(!/^[a-f0-9]{64}$/i.test(env.CLOUD_KEY||''))fail(503,'Cloud configuration incomplete.');return bytes(env.CLOUD_KEY);}
async function hmac(env,tag,value){const key=await crypto.subtle.importKey('raw',keyBytes(env),{name:'HMAC',hash:'SHA-256'},false,['sign']);return new Uint8Array(await crypto.subtle.sign('HMAC',key,enc.encode(tag+'\0'+value)));}
async function stateKey(env,uid){const key=await crypto.subtle.importKey('raw',keyBytes(env),'HKDF',false,['deriveKey']);return crypto.subtle.deriveKey({name:'HKDF',hash:'SHA-256',salt:enc.encode(uid),info:enc.encode('pm-cloudflare-state-v1')},key,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);}
async function seal(env,uid,state){const raw=enc.encode(JSON.stringify(state));if(raw.length>MAX)fail(413,'Workspace storage limit reached (128 KiB).');const iv=random(12);const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(uid)},await stateKey(env,uid),raw);return JSON.stringify({iv:b64(iv),cipher:b64(cipher)});}
async function unseal(env,uid,state){const r=JSON.parse(state);return JSON.parse(dec.decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:unb64(r.iv),additionalData:enc.encode(uid)},await stateKey(env,uid),unb64(r.cipher))));}
const empty=()=>({conversations:[],documents:[],memories:[],settings:{memory:false,privacy:true}});
const text=(v,n)=>typeof v==='string'&&v.length<=n;
const arr=(v,n)=>Array.isArray(v)&&v.length<=n;
function valid(s){return s&&typeof s.settings?.memory==='boolean'&&typeof s.settings?.privacy==='boolean'&&arr(s.conversations,500)&&s.conversations.every(c=>c&&text(c.id,100)&&text(c.title,300)&&arr(c.messages,1000)&&c.messages.every(m=>m&&['user','assistant'].includes(m.role)&&text(m.content,16000)))&&arr(s.documents,20)&&s.documents.every(d=>d&&text(d.id,100)&&text(d.name,300)&&text(d.content,20000))&&arr(s.memories,100)&&s.memories.every(m=>m&&text(m.id,100)&&text(m.content,1000));}
function emailOf(v){if(!text(v,254))fail(400,'Invalid email.');v=v.trim().toLowerCase();if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v))fail(400,'Invalid email.');return v;}
async function body(req){
  if(!req.headers.get('content-type')?.startsWith('application/json'))fail(415,'JSON required.');
  if(Number(req.headers.get('content-length')||0)>MAX*2)fail(413,'Request too large.');
  const reader=req.body?.getReader();if(!reader)fail(400,'Missing body.');
  const parts=[];let length=0;
  for(;;){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>MAX*2){await reader.cancel();fail(413,'Request too large.');}parts.push(value);}
  const result=new Uint8Array(length);let offset=0;for(const p of parts){result.set(p,offset);offset+=p.length;}
  try{const parsed=JSON.parse(dec.decode(result));if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))throw Error();return parsed;}catch{fail(400,'Invalid request data.');}
}
const query=(env,sql,...args)=>env.DB.prepare(sql).bind(...args);
async function limit(env,bucket,cap,period=new Date().toISOString().slice(0,10)){
  const r=await query(env,'INSERT INTO limits(bucket,period,used) VALUES(?,?,1) ON CONFLICT(bucket,period) DO UPDATE SET used=used+1 WHERE used<? RETURNING used',bucket,period,cap).first();
  if(!r)fail(429,'Beta usage limit reached. Try again after the limit resets.');
}
async function authLimit(env,req,email){const hourly=new Date().toISOString().slice(0,13);await limit(env,'auth-global',400);const ip=hex(await hmac(env,'ip',req.headers.get('CF-Connecting-IP')||'unknown'));await limit(env,'auth-ip:'+ip,50,hourly);await limit(env,'auth-email:'+hex(await hmac(env,'email',email)),16,hourly);}
const tokenOf=req=>req.headers.get('cookie')?.split(';').map(x=>x.trim()).find(x=>x.startsWith(COOKIE+'='))?.slice(COOKIE.length+1)||'';
const cookie=(token,age)=>COOKIE+'='+token+'; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age='+age;
async function user(env,req){const token=tokenOf(req);if(!/^[a-f0-9]{64}$/.test(token))fail(401,'Sign in required.');const row=await query(env,'SELECT account_id FROM sessions WHERE token=? AND expires>?',await sha(token),Math.floor(Date.now()/1000)).first();if(!row)fail(401,'Session expired.');return row.account_id;}
async function session(env,uid){const token=hex(random(32));const now=Math.floor(Date.now()/1000);await env.DB.batch([query(env,'DELETE FROM sessions WHERE account_id=? OR expires<=?',uid,now),query(env,'INSERT INTO sessions VALUES(?,?,?)',await sha(token),uid,now+3600)]);return reply({ok:true},200,{'Set-Cookie':cookie(token,3600)});}
async function routes(req,env){
  const url=new URL(req.url),path=url.pathname,m=req.method;
  if(!path.startsWith('/api/')){
    if(path==='/sw.js')return new Response('Not found',{status:404,headers});
    if(m!=='GET'&&m!=='HEAD')return reply({detail:'Not found.'},404);
    const r=await env.ASSETS.fetch(req);const h=new Headers(r.headers);for(const [k,v] of Object.entries(headers))if(k!=='Cache-Control')h.set(k,v);return new Response(r.body,{status:r.status,headers:h});
  }
  if(m!=='GET'&&req.headers.get('origin')!==url.origin)fail(403,'Origin not allowed.');
  if(path==='/api/health'&&m==='GET'){const configured=/^[a-f0-9]{64}$/i.test(env.CLOUD_KEY||'')&&typeof env.BETA_INVITE==='string'&&env.BETA_INVITE.length>=24;return reply({status:configured?'configured':'setup-required',edition:'cloudflare-beta'},configured?200:503);}
  keyBytes(env);
  if(path==='/api/auth/salt'&&m==='POST'){const input=await body(req),email=emailOf(input.email);await authLimit(env,req,email);return reply({salt:b64((await hmac(env,'password-salt-v1',email)).slice(0,16))});}
  if((path==='/api/register'||path==='/api/login')&&m==='POST'){
    const input=await body(req),email=emailOf(input.email);
    await authLimit(env,req,email);
    if(!/^[a-f0-9]{64}$/.test(input.proof||''))fail(400,'Invalid credentials.');
    const verifier=hex(await hmac(env,'password-verifier-v1',email+'\0'+input.proof));
    if(path.endsWith('/register')){
      if(!env.BETA_INVITE||env.BETA_INVITE.length<24)fail(503,'Beta registration unavailable.');
      if(!text(input.invite,128)||!equal(hex(await hmac(env,'invite',input.invite)),hex(await hmac(env,'invite',env.BETA_INVITE))))fail(403,'Valid beta invitation required.');
      const uid=hex(random(16)),state=await seal(env,uid,empty());
      const result=await query(env,'INSERT OR IGNORE INTO accounts(id,email,verifier,state) SELECT ?,?,?,? WHERE (SELECT COUNT(*) FROM accounts)<20',uid,email,verifier,state).run();
      if(result.meta.changes!==1)fail(409,'Unable to register. Account exists or beta capacity reached.');
      return session(env,uid);
    }
    const row=await query(env,'SELECT id,verifier FROM accounts WHERE email=?',email).first();
    if(!equal(row?.verifier||'0'.repeat(64),verifier)||!row)fail(401,'Invalid credentials.');
    return session(env,row.id);
  }
  if(path==='/api/logout'&&m==='POST'){const token=tokenOf(req);if(/^[a-f0-9]{64}$/.test(token))await query(env,'DELETE FROM sessions WHERE token=?',await sha(token)).run();return reply({ok:true},200,{'Set-Cookie':cookie('',0)});}
  const uid=await user(env,req);
  if(path==='/api/workspace'&&m==='GET'){const row=await query(env,'SELECT state,revision FROM accounts WHERE id=?',uid).first();return reply({state:await unseal(env,uid,row.state),revision:row.revision});}
  if(path==='/api/workspace'&&m==='PUT'){
    const p=await body(req);if(!Number.isSafeInteger(p.revision)||p.revision<0||!valid(p.state))fail(400,'Invalid workspace.');
    const encrypted=await seal(env,uid,p.state);const result=await query(env,'UPDATE accounts SET state=?,revision=revision+1 WHERE id=? AND revision=?',encrypted,uid,p.revision).run();
    if(result.meta.changes!==1)fail(409,'Workspace changed in another tab. Reopen before saving.');return reply({revision:p.revision+1});
  }
  if(path==='/api/chat'&&m==='POST'){
    const p=await body(req),messages=p.messages;
    if(!arr(messages,14)||messages.length<1||messages.at(-1)?.role!=='user'||messages.some(x=>!x||!['user','system','assistant'].includes(x.role)||!text(x.content,6000)||!x.content.trim())||messages.reduce((n,x)=>n+enc.encode(x.content).length,0)>16000)fail(400,'Invalid or oversized chat context.');
    await limit(env,'chat-global',50);await limit(env,'chat-user:'+uid,10);
    const model=env.AI_MODEL||'@cf/meta/llama-3.1-8b-instruct';
    let result;try{result=await env.AI.run(model,{messages:messages.map(({role,content})=>({role,content})),max_tokens:256,stream:false});}catch{fail(503,'Hosted AI unavailable or free quota exhausted. Try again later.');}
    const answer=result?.response;if(typeof answer!=='string'||!answer.trim())fail(502,'Hosted AI returned no response.');return reply({answer:answer.slice(0,16000),model});
  }
  fail(404,'Not found.');
}
export default {async fetch(req,env){try{return await routes(req,env);}catch(e){return reply({detail:e instanceof Failure?e.message:'Request failed.'},e instanceof Failure?e.status:500);}}};
