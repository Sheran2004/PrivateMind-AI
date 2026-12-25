import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import worker from './worker.mjs';
const origin='https://test.example.com', invite='Temporary-test-invitation-123';
function setup(){
  const db=new DatabaseSync(':memory:');db.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'));db.exec('PRAGMA foreign_keys=ON');
  const DB={prepare(sql){return {bind(...args){return {async first(){return db.prepare(sql).get(...args)||null;},async run(){const r=db.prepare(sql).run(...args);return {meta:{changes:r.changes}};}};}};},async batch(statements){db.exec('BEGIN');try{const out=[];for(const s of statements)out.push(await s.run());db.exec('COMMIT');return out;}catch(e){db.exec('ROLLBACK');throw e;}}};
  const env={DB,CLOUD_KEY:'ab'.repeat(32),BETA_INVITE:invite,AI_MODEL:'test-model',AI:{async run(){return {response:'Mock answer'};}}};
  const call=(path,method='GET',data,token='',source=origin)=>worker.fetch(new Request(origin+'/api/'+path,{method,headers:{Origin:source,'Content-Type':'application/json',...(token?{Cookie:token}:{}),'CF-Connecting-IP':'test-ip'},...(data!==undefined?{body:JSON.stringify(data)}:{})}),env);
  const register=async(email)=>{const r=await call('register','POST',{email,proof:'ab'.repeat(32),invite});assert.equal(r.status,200,await r.clone().text());const c=r.headers.get('set-cookie');assert.match(c,/Secure; HttpOnly; SameSite=Strict/);return c.split(';')[0];};
  return {db,env,call,register};
}
test('invite, login, logout, no raw proof stored',async()=>{
  const {db,call,register}=setup(),email='a@example.com';
  assert.equal((await call('register','POST',{email,proof:'ab'.repeat(32),invite:'incorrect'})).status,403);
  const token=await register(email);
  assert.notEqual(db.prepare('SELECT verifier FROM accounts').get().verifier,'ab'.repeat(32));
  assert.equal((await call('login','POST',{email,proof:'cd'.repeat(32)})).status,401);
  assert.equal((await call('workspace','GET',undefined,token)).status,200);
  assert.equal((await call('logout','POST',{},token)).status,200);
  assert.equal((await call('workspace','GET',undefined,token)).status,401);
  assert.equal((await call('login','POST',{email,proof:'ab'.repeat(32)})).status,200);
});
test('encrypted data, separate accounts and revision conflict',async()=>{
  const {db,call,register}=setup(),a=await register('a@example.com'),b=await register('b@example.com');
  const data=await(await call('workspace','GET',undefined,a)).json();
  data.state.memories.push({id:'test',content:'DEMO_PRIVATE_TEST'});
  assert.equal((await call('workspace','PUT',data,a)).status,200);
  assert.equal((await call('workspace','PUT',data,a)).status,409);
  assert.equal((await(await call('workspace','GET',undefined,b)).json()).state.memories.length,0);
  assert.equal((await(await call('workspace','GET',undefined,a)).json()).state.memories[0].content,'DEMO_PRIVATE_TEST');
  assert.ok(db.prepare('SELECT state FROM accounts').all().every(r=>!r.state.includes('DEMO_PRIVATE_TEST')));
});
test('origin, invalid payload and unauthorized access',async()=>{
  const {call}=setup();
  assert.equal((await call('register','POST',{},'','https://wrong.example')).status,403);
  assert.equal((await call('workspace')).status,401);
  const r=await call('register','POST',{email:'a@example.com',proof:{secret:'TEST_SECRET'}});
  assert.equal(r.status,400);assert.ok(!(await r.text()).includes('TEST_SECRET'));
  assert.equal(r.headers.get('cache-control'),'no-store');
});
test('salt stable, distinct by account, compatible with PBKDF2',async()=>{
  const {call}=setup();
  const salt=async(email)=>(await(await call('auth/salt','POST',{email})).json()).salt;
  const a=await salt('a@example.com');assert.equal(await salt('A@example.com'),a);assert.notEqual(await salt('b@example.com'),a);
  const base=await crypto.subtle.importKey('raw',new TextEncoder().encode('Temporary123Password'),'PBKDF2',false,['deriveBits']);
  const bits=await crypto.subtle.deriveBits({name:'PBKDF2',salt:Uint8Array.from(atob(a),x=>x.charCodeAt(0)),iterations:600000,hash:'SHA-256'},base,256);
  assert.equal((await call('register','POST',{email:'a@example.com',proof:Buffer.from(bits).toString('hex'),invite})).status,200);
});
test('authenticated AI, mock response and quota',async()=>{
  const {call,register}=setup();const a=await register('a@example.com'),data={messages:[{role:'user',content:'Hello'}]};
  assert.equal((await call('chat','POST',data)).status,401);
  for(let i=0;i<10;i++){const r=await call('chat','POST',data,a);assert.equal(r.status,200,await r.clone().text());assert.equal((await r.json()).answer,'Mock answer');}
  assert.equal((await call('chat','POST',data,a)).status,429);
});
