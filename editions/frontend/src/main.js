import './style.css';
import {emptyState,readVault,unlockBrowser,seal,saveVault,exportBackup,importBackup} from './storage.js';
import {contextFor,redact} from './intelligence.js';
const cloud=import.meta.env.VITE_EDITION==='cloud';
const mode=cloud?'Cloud':'Browser Offline';
const root=document.getElementById('app');
let state=null, revision=-1, local=null, engine=null, model='', active='', page='AI Chat', busy=false, epoch=0, last=Date.now();
const nav=['AI Chat','Documents','Memory','PrivacyGuard','Backup','System'];
const id=()=>crypto.randomUUID();
function element(tag,content,cls){const x=document.createElement(tag);if(content!==undefined)x.textContent=content;if(cls)x.className=cls;return x;}
function button(label,fn,cls){const b=element('button',label,cls);b.type='button';b.addEventListener('click',fn);return b;}
function input(type,placeholder){const x=element('input');x.type=type;x.placeholder=placeholder;return x;}
function notice(message){const n=document.getElementById('status');if(n)n.textContent=message;}
async function api(path,method='GET',payload){
  const r=await fetch('/api/'+path,{method,credentials:'same-origin',cache:'no-store',headers:payload?{'Content-Type':'application/json'}:{},body:payload?JSON.stringify(payload):undefined});
  const data=await r.json();
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Request failed.');
  return data;
}
async function persist(next){
  if(!state)throw Error('Workspace is locked.');
  const current=epoch;
  let updated;
  if(cloud){updated=(await api('workspace','PUT',{state:next,revision})).revision;}
  else {const {key,salt}=local;updated=await saveVault(await seal(key,next,salt),revision);}
  if(current!==epoch)throw Error('Workspace locked.');
  state=next;revision=updated;
}
async function mutate(fn){
  if(busy||!state)return;
  busy=true;
  try{const next=structuredClone(state);fn(next);await persist(next);render();}
  catch(e){notice(e.message);}
  finally{busy=false;}
}
function shell(title){
  root.replaceChildren();
  const header=element('header');header.append(element('strong','PrivateMind AI'),element('span',mode,'pill'));
  const a=element('a','Desktop edition ↗');a.href='https://privatemind-ai.vercel.app';a.target='_blank';a.rel='noopener noreferrer';header.append(a);
  root.append(header);
  if(title)root.append(element('h1',title));
}
async function loginScreen(){
  shell();
  const card=element('section',undefined,'auth card');
  card.append(element('p',mode.toUpperCase(),'eyebrow'),element('h1',cloud?'Your private AI account':'Unlock your browser vault'));
  card.append(element('p',cloud?'Hosted AI. Your account data is stored encrypted on the server; the server can process it.':'AI runs on your device. The first model download requires internet and a compatible WebGPU browser. Browser storage is not a guaranteed permanent backup.'));
  const form=element('form'),email=input('email','Email address'),password=input('password','Password (minimum 12 characters)'),confirmation=input('password','Confirm password');
  let fresh=false;
  if(!cloud){try{fresh=!(await readVault());}catch{card.append(element('p','Browser storage unavailable. Use a normal browser window.','error'));}}
  password.required=true;password.minLength=12;password.maxLength=128;password.autocomplete=cloud?'current-password':'off';
  if(cloud){email.required=true;email.autocomplete='email';form.append(email);}
  form.append(password);
  if(fresh){confirmation.required=true;confirmation.minLength=12;confirmation.autocomplete='new-password';form.append(confirmation);}
  const submit=element('button',cloud?'Sign in':fresh?'Create encrypted vault':'Unlock');submit.type='submit';form.append(submit);
  if(cloud)form.append(button('Create account',()=>handle(true),'secondary'));
  const status=element('p','','status');status.id='status';form.append(status);
  let working=false;
  async function handle(register){
    if(working||!form.reportValidity())return;
    if((fresh&&password.value!==confirmation.value)){status.textContent='Passwords do not match.';return;}
    if(register&&!window.confirm('Create a cloud account on this server? Your cloud workspace is not an offline-only vault.'))return;
    working=true;submit.disabled=true;status.textContent='Opening workspace…';
    try{
      if(cloud){await api(register?'register':'login','POST',{email:email.value,password:password.value});const result=await api('workspace');state=result.state;revision=result.revision;}
      else{local=await unlockBrowser(password.value);state=local.state;revision=local.revision;}
      password.value='';confirmation.value='';active=state.conversations[0]?.id||'';last=Date.now();epoch++;render();
    }catch(e){status.textContent=cloud?e.message:'Unable to open vault. Check password and browser storage.';}
    finally{working=false;submit.disabled=false;password.value='';confirmation.value='';}
  }
  form.addEventListener('submit',e=>{e.preventDefault();handle(false);});
  card.append(form);root.append(card);
}
async function lock(){
  epoch++;state=null;local=null;active='';busy=false;revision=-1;
  const old=engine;engine=null;model='';
  if(old)old.unload().catch(()=>{});
  if(cloud){try{await api('logout','POST',{});}catch{ /* UI remains locked; server cookie expires independently. */ }}
  await loginScreen();
}
function sections(container){
  const sidebar=element('aside');sidebar.append(element('strong','Workspace'));
  for(const item of nav)sidebar.append(button(item,()=>{if(!busy){page=item;render();}},page===item?'selected secondary':'secondary'));
  sidebar.append(button('Lock workspace',()=>lock(),'secondary'),element('small','v0.3.0 · Beta'));
  container.append(sidebar);
}
function render(){
  if(!state)return;
  shell();const layout=element('div',undefined,'layout');sections(layout);
  const main=element('main');main.append(element('h1',page));
  const status=element('p','','status');status.id='status';status.role='status';main.append(status);
  layout.append(main);root.append(layout);
  if(page==='AI Chat')chatPage(main);
  else if(page==='Documents')documentsPage(main);
  else if(page==='Memory')memoryPage(main);
  else if(page==='PrivacyGuard')privacyPage(main);
  else if(page==='Backup')backupPage(main);
  else systemPage(main);
}
function chatPage(main){
  const top=element('div',undefined,'row');
  top.append(button('New conversation',()=>{if(busy)return;active='';render();}),button('Delete all chats',()=>{if(confirm('Delete all chat history from this workspace?'))mutate(s=>{s.conversations=[];active='';});},'danger'));
  main.append(top);
  const list=element('div',undefined,'history'), selected=new Set();
  const checks=[];
  if(state.conversations.length){
    const selectAll=input('checkbox',''),label=element('label');
    label.append(selectAll,document.createTextNode(' Select all'));
    selectAll.addEventListener('change',()=>{for(const [check,cid] of checks){check.checked=selectAll.checked;if(check.checked)selected.add(cid);else selected.delete(cid);}});
    const bulk=button('Delete selected',()=>{if(!selected.size){notice('Select at least one conversation.');return;}if(confirm('Delete the selected conversations?'))mutate(s=>{s.conversations=s.conversations.filter(c=>!selected.has(c.id));if(selected.has(active))active='';});},'danger');
    const actions=element('div',undefined,'row');actions.append(label,bulk);main.append(actions);
  }
  for(const c of state.conversations){
    const row=element('div',undefined,'row'),check=input('checkbox','');check.setAttribute('aria-label','Select '+c.title);checks.push([check,c.id]);check.addEventListener('change',()=>{if(check.checked)selected.add(c.id);else selected.delete(c.id);});row.append(check,button(c.title,()=>{if(!busy){active=c.id;render();}},'secondary'),button('Delete',()=>{if(confirm('Delete this conversation?'))mutate(s=>{s.conversations=s.conversations.filter(x=>x.id!==c.id);if(active===c.id)active='';});},'danger'));list.append(row);
  }
  if(state.conversations.length)main.append(list);
  const current=state.conversations.find(c=>c.id===active);
  const messages=element('section',undefined,'messages');
  if(!current?.messages.length)messages.append(element('p','Ask a question to start a conversation. Your selected edition determines where inference runs.'));
  for(const m of current?.messages||[]){const article=element('article',undefined,'message '+m.role);article.append(element('strong',m.role==='user'?'You':'PrivateMind AI'),element('p',m.content));messages.append(article);}
  main.append(messages);
  if(!cloud){
    const load=button(engine?'Model ready':'Download / load browser model',async()=>{if(busy)return;busy=true;try{await loadModel();notice('Browser model ready. Try a chat.');load.textContent='Model ready';}catch(e){notice(e.message);}finally{busy=false;}});
    main.append(load);
  }
  const form=element('form'),text=element('textarea');text.placeholder='Ask PrivateMind…';text.maxLength=4000;text.required=true;const send=element('button','Send message');send.type='submit';form.append(text,send);main.append(form);
  form.addEventListener('submit',async e=>{
    e.preventDefault();if(busy||!text.value.trim())return;
    const query=text.value.trim(), start=performance.now(), run=epoch;
    busy=true;send.disabled=true;notice('Generating response…');
    try{
      const context=contextFor(query,state,current?.messages||[]);
      let answer;
      if(cloud){const result=await api('chat','POST',{messages:context});answer=result.answer;model=result.model;}
      else{
        await loadModel();if(run!==epoch)return;
        const result=await engine.chat.completions.create({messages:context,max_tokens:256,temperature:0.5});
        answer=result.choices[0]?.message?.content;
      }
      if(run!==epoch)return;
      if(!answer||typeof answer!=='string')throw Error('Model returned no response.');
      if(state.settings.privacy)answer=redact(answer).text;
      const next=structuredClone(state);
      let conv=next.conversations.find(c=>c.id===active);
      if(!conv){conv={id:id(),title:query.slice(0,60),messages:[]};next.conversations.unshift(conv);}
      conv.messages.push({role:'user',content:query},{role:'assistant',content:answer});active=conv.id;
      await persist(next);render();notice(model+' · '+((performance.now()-start)/1000).toFixed(1)+' seconds');
    }catch(err){if(run===epoch)notice(err.message||'Inference failed.');}
    finally{if(run===epoch){busy=false;send.disabled=false;}}
  });
}
async function loadModel(){
  if(engine)return;
  if(!navigator.gpu)throw Error('WebGPU unavailable. Use a compatible browser/device or the Cloud edition.');
  const current=epoch;
  notice('Loading WebLLM runtime…');
  const {CreateMLCEngine,prebuiltAppConfig}=await import('@mlc-ai/web-llm');
  const options=prebuiltAppConfig.model_list.filter(r=>r.model_id.includes('Qwen2.5-0.5B-Instruct')&&r.model_id.includes('q4f32'));
  const selected=options[0]||prebuiltAppConfig.model_list.find(x=>x.model_id.includes('Qwen2.5-0.5B-Instruct'));
  if(!selected)throw Error('Compatible lightweight model was not found.');
  const instance=await CreateMLCEngine(selected.model_id,{initProgressCallback:info=>{if(epoch===current)notice(info.text);}});
  if(epoch!==current){await instance.unload();throw Error('Workspace locked.');}
  engine=instance;model=selected.model_id;
}
function documentsPage(main){
  main.append(element('p','Import UTF-8 text or Markdown, up to 20 KB each. Keyword retrieval includes matching saved text in chat context. PDF and vector retrieval are planned, not yet supported.'));
  const file=input('file','');file.accept='.txt,.md,text/plain,text/markdown';main.append(file);
  main.append(button('Import document',async()=>{if(busy)return;const f=file.files?.[0];if(!f||f.size>20000||!(/\.(txt|md)$/i.test(f.name))){notice('Choose a TXT or MD file under 20 KB.');return;}const run=epoch;let content;try{content=await f.text();}catch{notice('Unable to read file.');return;}if(run!==epoch)return;mutate(s=>{if(s.documents.length>=20)throw Error('20 document limit reached.');s.documents.push({id:id(),name:f.name,content});});}));
  for(const d of state.documents){const card=element('article',undefined,'card');card.append(element('strong',d.name),element('p',d.content.slice(0,300)),button('Remove',()=>mutate(s=>s.documents=s.documents.filter(x=>x.id!==d.id)),'danger'));main.append(card);}
}
function memoryPage(main){
  const label=element('label');const check=input('checkbox','');check.checked=!!state.settings.memory;check.addEventListener('change',()=>mutate(s=>s.settings.memory=check.checked));label.append(check,document.createTextNode(' Use saved memories in future chats'));main.append(label);
  const field=element('textarea');field.placeholder='Save a fact or preference';field.maxLength=1000;main.append(field,button('Save memory',()=>{const content=field.value.trim();if(!content)return;if(redact(content).count){notice('Sensitive pattern detected. Memory not saved.');return;}mutate(s=>{if(s.memories.length>=100)throw Error('Memory limit reached.');s.memories.push({id:id(),content});});}));
  for(const m of state.memories){const card=element('article',undefined,'card');card.append(element('p',m.content),button('Delete memory',()=>mutate(s=>s.memories=s.memories.filter(x=>x.id!==m.id)),'danger'));main.append(card);}
}
function privacyPage(main){
  main.append(element('p','Pattern-based redaction protects prompt and response text when enabled. It is not a complete PII detector. Original user messages remain in your encrypted workspace.'));
  const label=element('label'),check=input('checkbox','');check.checked=state.settings.privacy;check.addEventListener('change',()=>mutate(s=>s.settings.privacy=check.checked));label.append(check,document.createTextNode(' Enable PrivacyGuard for inference'));main.append(label);
  const sample=element('textarea'),output=element('pre');sample.placeholder='Enter sample text to scan';main.append(sample,button('Scan text',()=>{const r=redact(sample.value);output.textContent=r.count+' match(es)\n'+r.text;}),output);
}
function validState(s){
  const msg=m=>m&&['user','assistant'].includes(m.role)&&typeof m.content==='string'&&m.content.length<=16000;
  return s&&typeof s.settings?.memory==='boolean'&&typeof s.settings?.privacy==='boolean'&&Array.isArray(s.conversations)&&s.conversations.length<=500&&s.conversations.every(c=>typeof c.id==='string'&&typeof c.title==='string'&&Array.isArray(c.messages)&&c.messages.every(msg))&&Array.isArray(s.documents)&&s.documents.length<=20&&s.documents.every(d=>typeof d.id==='string'&&typeof d.name==='string'&&typeof d.content==='string'&&d.content.length<=20000)&&Array.isArray(s.memories)&&s.memories.length<=100&&s.memories.every(m=>typeof m.id==='string'&&typeof m.content==='string'&&m.content.length<=1000);
}
function backupPage(main){
  main.append(element('p','Export an encrypted workspace backup with a separate password. Import replaces the current edition workspace only. Old exported backups may retain deleted data.'));
  const pw=input('password','Backup password (12+ characters)'),confirmPw=input('password','Confirm password for export'),file=input('file','');file.accept='.json';
  main.append(pw,confirmPw,button('Export backup',async()=>{if(busy)return;const run=epoch;if(pw.value.length<12||pw.value!==confirmPw.value){notice('Use matching passwords with at least 12 characters.');return;}busy=true;try{const record=await exportBackup(state,pw.value);if(run!==epoch)return;const url=URL.createObjectURL(new Blob([JSON.stringify(record)],{type:'application/json'}));const a=element('a');a.href=url;a.download='privatemind-encrypted-backup.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notice('Encrypted backup exported.');}catch(e){notice(e.message);}finally{pw.value='';confirmPw.value='';if(run===epoch)busy=false;}}),file,button('Import backup',async()=>{if(busy)return;const f=file.files?.[0];if(!f||f.size>2*1024*1024||pw.value.length<12){notice('Choose a backup under 2 MB and enter its password.');return;}if(!confirm('Replace the current workspace with this backup?'))return;busy=true;const run=epoch;try{const next=await importBackup(JSON.parse(await f.text()),pw.value);if(run!==epoch)return;if(!validState(next))throw Error('Invalid backup workspace.');await persist(next);active='';render();notice('Backup imported.');}catch(e){notice('Backup import failed. Check password, format and storage limits.');}finally{pw.value='';confirmPw.value='';if(run===epoch)busy=false;}}));
}
function systemPage(main){
  const rows=[['Edition',mode],['Inference',cloud?'Hosted Ollama':'On-device WebGPU'],['Network',navigator.onLine?'Browser reports online':'Browser reports offline'],['Model',model||'Not loaded in this tab'],['Conversations',state.conversations.length],['Documents',state.documents.length],['Memories',state.memories.length],['Storage',cloud?'Encrypted server workspace; server can decrypt':'Encrypted IndexedDB, device/browser-specific'],['GPU',cloud?'Server-managed':navigator.gpu?'WebGPU API available':'WebGPU unavailable']];
  for(const [key,value] of rows){const row=element('div',undefined,'card row');row.append(element('strong',key),element('span',String(value)));main.append(row);}
}
for(const event of ['pointerdown','keydown'])window.addEventListener(event,e=>{if(e.isTrusted&&document.visibilityState==='visible')last=Date.now();});
setInterval(()=>{if(state&&Date.now()-last>15*60*1000)lock();},10000);
if(!cloud&&'serviceWorker' in navigator&&window.isSecureContext&&!import.meta.env.DEV){
  const manifest=element('link');manifest.rel='manifest';manifest.href='/manifest.webmanifest';document.head.append(manifest);
  navigator.serviceWorker.register('/sw.js').catch(()=>{});
}
loginScreen();
