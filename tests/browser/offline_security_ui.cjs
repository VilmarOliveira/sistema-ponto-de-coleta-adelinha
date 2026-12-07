const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_EXECUTABLE?{executablePath:process.env.CHROMIUM_EXECUTABLE}:{})}),context=await browser.newContext(),page=await context.newPage();
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const origin='http://127.0.0.1:5096',old='offline-security-old',changed='offline-security-changed',reset='offline-security-reset';
 const message=async text=>page.waitForFunction(t=>document.querySelector('#message').textContent.includes(t),text);
 const vault=async()=>page.evaluate(()=>new Promise(resolve=>{const r=indexedDB.open('adelinha-contingency-v1',1);r.onsuccess=()=>{const v=r.result.transaction('vault').objectStore('vault').get('current');v.onsuccess=()=>resolve(v.result);};}));
 async function unlock(password){await page.locator('#unlock-password').fill(password);await page.locator('#unlock-form button').click();}
 async function security(current,password){
  await page.locator('#change-password').click();await page.locator('#security-current').fill(current);
  await page.locator('#security-password').fill(password);await page.locator('#security-repeat').fill(password);
  await page.locator('#security-form button[type=submit]').click();
 }
 await page.goto(origin+'/__offline_fixture__');
 await page.locator('#new-password').fill(old);await page.locator('#repeat-password').fill(old);await page.locator('#prepare-form button').click();
 await message('Aparelho preparado');await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
 await page.locator('[data-tab=package]').click();await page.locator('#package-client').selectOption('srv:1');
 for(const [name,value] of Object.entries({tracking:'SECURITYFIXTURE001',width:'10',height:'10',length:'10',weight:'1'}))await page.locator('#package-form [name='+name+']').fill(value);
 await page.locator('#package-form button').click();await page.waitForFunction(()=>document.querySelector('#pending-count').textContent==='1');
 await page.locator('#backup-tools').evaluate(el=>el.open=true);
 // Emulate a v1 cofre made by the deployed older app, keeping its pending record.
 await page.evaluate(async password=>{
  const from=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)),to=b=>{let s='';for(const n of b)s+=String.fromCharCode(n);return btoa(s);};
  const db=await new Promise(resolve=>{const r=indexedDB.open('adelinha-contingency-v1',1);r.onsuccess=()=>resolve(r.result);});
  const row=await new Promise(resolve=>{const r=db.transaction('vault').objectStore('vault').get('current');r.onsuccess=()=>resolve(r.result);});
  const enc=new TextEncoder(),m=await crypto.subtle.importKey('raw',enc.encode(password),'PBKDF2',false,['deriveKey']);
  const pk=await crypto.subtle.deriveKey({name:'PBKDF2',salt:from(row.salt),iterations:310000,hash:'SHA-256'},m,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
  const raw=await crypto.subtle.decrypt({name:'AES-GCM',iv:from(row.password_iv),additionalData:enc.encode(row.scope+'|password-v2|'+location.origin)},pk,from(row.password_wrap));
  const dk=await crypto.subtle.importKey('raw',raw,'AES-GCM',false,['decrypt']);
  const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:from(row.iv),additionalData:enc.encode(row.scope)},dk,from(row.cipher));
  const iv=crypto.getRandomValues(new Uint8Array(12)),cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(row.scope)},pk,plain);
  const legacy={version:1,origin:row.origin,scope:row.scope,salt:row.salt,iv:to(iv),cipher:to(new Uint8Array(cipher)),revision:crypto.randomUUID()};
  await new Promise((resolve,reject)=>{const t=db.transaction('vault','readwrite');t.objectStore('vault').put(legacy,'current');t.oncomplete=resolve;t.onerror=reject;});db.close();
 },old);
 await page.reload();await unlock(old);await message('Dados locais desbloqueados');
 await page.locator('#backup-tools').evaluate(el=>el.open=true);
 const before=await vault();assert.equal(before.version,1);
 await context.setOffline(true);
 await security('wrong-password',changed);await message('Senha local incorreta');assert.equal((await vault()).revision,before.revision);
 await page.locator('#security-dialog [data-cancel]').click();
 await security(old,changed);await message('Senha local alterada');assert.equal((await vault()).version,2);
 assert.equal(await page.locator('#pending-count').textContent(),'1');
 await page.locator('#lock').click();await unlock(old);await message('Senha local incorreta');await unlock(changed);await message('Dados locais desbloqueados');
 await page.locator('#backup-tools').evaluate(el=>el.open=true);
 await context.setOffline(false);
 await page.locator('#enable-recovery').click();await page.locator('#security-current').fill(changed);await page.locator('#security-form button[type=submit]').click();
 await message('Recuperação por e-mail habilitada');assert.ok((await vault()).recovery.id);
 await page.locator('#lock').click();await page.locator('#forgot-password').click();await page.locator('#recovery-send').click();
 await page.waitForFunction(()=>document.querySelector('#recovery-status').textContent.includes('Código enviado'));
 const code=await page.evaluate(async()=>{const r=await fetch('/__offline_recovery_code__');return (await r.json()).code;});assert.match(code,/^\d{6}$/);
 await page.locator('#recovery-code').fill(code);await page.locator('#recovery-password').fill(reset);await page.locator('#recovery-repeat').fill(reset);await page.locator('#recovery-form button[type=submit]').click();
 await message('Senha local redefinida');assert.equal(await page.locator('#pending-count').textContent(),'1');
 await context.setOffline(true);await page.reload();await unlock(reset);await message('Dados locais desbloqueados');
 assert.equal(await page.locator('#pending-count').textContent(),'1');
 // A stale tab may never replace records or a password saved by another tab.
 await context.setOffline(false);const other=await context.newPage();await other.goto(origin+'/offline/');await other.locator('#unlock-password').fill(reset);await other.locator('#unlock-form button').click();
 await other.waitForFunction(()=>!document.querySelector('#workspace').hidden);
 await other.locator('#backup-tools').evaluate(el=>el.open=true);await other.locator('#change-password').click();await other.locator('#security-current').fill(reset);await other.locator('#security-password').fill('another-tab-password');await other.locator('#security-repeat').fill('another-tab-password');await other.locator('#security-form button[type=submit]').click();
 await other.waitForFunction(()=>document.querySelector('#message').textContent.includes('Senha local alterada'));
 const latest=await vault();await page.locator('#backup-tools').evaluate(el=>el.open=true);await security(reset,'stale-tab-password');await message('Dados alterados em outra aba');assert.equal((await vault()).revision,latest.revision);
 assert.deepEqual(errors,[]);await browser.close();console.log('Offline security browser: legacy migration, offline password change, email recovery and stale-tab protection passed');
})().catch(error=>{console.error(error);process.exit(1);});
