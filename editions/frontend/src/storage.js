export const emptyState=()=>({conversations:[],documents:[],memories:[],settings:{memory:false,privacy:true}});
const enc=new TextEncoder(), dec=new TextDecoder();
const b64=bytes=>btoa(Array.from(new Uint8Array(bytes),b=>String.fromCharCode(b)).join(''));
const unb64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
export async function derive(password,salt){
  const base=await crypto.subtle.importKey('raw',enc.encode(password),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
}
export async function seal(key,state,salt){
  const iv=crypto.getRandomValues(new Uint8Array(12));
  const data=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode('PM-BROWSER-1')},key,enc.encode(JSON.stringify(state)));
  return {format:'PM-BROWSER-1',salt:b64(salt),iv:b64(iv),ciphertext:b64(data)};
}
export async function unseal(key,record){
  if(record.format!=='PM-BROWSER-1')throw Error('Invalid vault format.');
  const data=await crypto.subtle.decrypt({name:'AES-GCM',iv:unb64(record.iv),additionalData:enc.encode('PM-BROWSER-1')},key,unb64(record.ciphertext));
  return JSON.parse(dec.decode(data));
}
function openDB(){return new Promise((resolve,reject)=>{const req=indexedDB.open('privatemind-browser-v1',1);req.onupgradeneeded=()=>req.result.createObjectStore('vault');req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});}
export async function readVault(){
  const db=await openDB();
  return new Promise((resolve,reject)=>{const tx=db.transaction('vault'),req=tx.objectStore('vault').get('active');req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);tx.oncomplete=()=>db.close();});
}
export async function saveVault(record,expected){
  const db=await openDB();
  return new Promise((resolve,reject)=>{const tx=db.transaction('vault','readwrite'),store=tx.objectStore('vault'),req=store.get('active');req.onsuccess=()=>{const current=req.result?.revision??-1;if(current!==expected){tx.abort();return;}store.put({...record,revision:expected+1},'active');};tx.oncomplete=()=>{db.close();resolve(expected+1);};tx.onabort=()=>{db.close();reject(Error('Vault changed in another tab or storage failed. Reopen before retrying.'));};tx.onerror=()=>reject(tx.error);});
}
export async function unlockBrowser(password){
  const record=await readVault();
  const salt=record?unb64(record.salt):crypto.getRandomValues(new Uint8Array(16));
  const key=await derive(password,salt);
  const state=record?await unseal(key,record):emptyState();
  const revision=record?record.revision:await saveVault(await seal(key,state,salt),-1);
  return {key,salt,state,revision};
}
export async function exportBackup(state,password){
  const salt=crypto.getRandomValues(new Uint8Array(16));
  return seal(await derive(password,salt),state,salt);
}
export async function importBackup(record,password){return unseal(await derive(password,unb64(record.salt)),record);}
