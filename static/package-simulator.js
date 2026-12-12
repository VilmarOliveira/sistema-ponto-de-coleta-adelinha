'use strict';
for(const form of document.querySelectorAll('[data-package-simulator]')){
 const result=form.querySelector('[data-simulator-result]'),button=form.querySelector('[type=submit]');
 let controller,revision=0;
 function clear(){revision++;controller?.abort();result.hidden=true;result.textContent='';result.removeAttribute('aria-busy');button.disabled=false;}
 form.addEventListener('input',clear);
 form.addEventListener('reset',event=>{event.preventDefault();clear();for(const field of form.querySelectorAll('[data-sim-input]'))field.value='';});
 form.addEventListener('submit',async event=>{
  event.preventDefault();const current=++revision;controller?.abort();controller=new AbortController();
  const activeController=controller,timeout=setTimeout(()=>activeController.abort(),15000);
  result.hidden=false;result.className='simulator-result';result.textContent='Calculando…';result.setAttribute('aria-busy','true');button.disabled=true;
  const url=new URL(form.action,location.href);
  for(const field of form.querySelectorAll('[data-sim-input]'))url.searchParams.set(field.name,field.value);
  try{
   const response=await fetch(url,{headers:{Accept:'application/json'},signal:controller.signal,cache:'no-store'});
   const data=await response.json();if(current!==revision)return;
   if(!data.message||!['accepted','declined','invalid'].includes(data.status))throw new Error('invalid response');
   result.textContent=data.message;result.className='simulator-result '+data.status;
  }catch(error){if(current!==revision)return;result.textContent='Não foi possível calcular agora. Confira a conexão e tente novamente.';result.className='simulator-result invalid';}
  finally{clearTimeout(timeout);if(current===revision){result.removeAttribute('aria-busy');button.disabled=false;}}
 });
}
