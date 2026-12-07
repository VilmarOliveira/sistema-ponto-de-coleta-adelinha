/* Customer input only: shares rules with text_normalization.py. */
(()=>{
 const small=new Set('de da do das dos e'.split(' ')),acronyms=new Set('AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO BR CPF CNPJ RG CNH CEP KM LTDA ME EPP CD TV'.split(' '));
 const addresses=new Set(['residential_street','residential_district','residential_city','residential_complement','address']),notes=new Set(['notes','payment_note','surcharge_reason','discount_reason']);
 const words=/https?:\/\/\S+|[\w.+-]+@[\w.-]+|[\p{L}\p{N}]+(?:[-/.][\p{L}\p{N}]+)*/gu;
 function normalize(key,value){
  if(!['name','receiver_name','email','residential_state',...addresses,...notes].includes(key))return value;
  let s=value.replace(/\s+/g,' ').trim();
  if(key==='name'||key==='receiver_name'||key==='residential_state')return s.toLocaleUpperCase('pt-BR');
  if(key==='email')return s.toLowerCase();
  s=s.replace(words,(w,offset)=>{
   if(w.includes('://')||w.includes('@'))return w;
   if(!notes.has(key)&&offset>0&&small.has(w.toLowerCase()))return w.toLowerCase();
   if(acronyms.has(w.toUpperCase())||/\d/.test(w)||!notes.has(key)&&w.length===1)return w.toUpperCase();
   w=w.toLowerCase();
   if(notes.has(key))return offset===0||/[.!?]\s+$/.test(s.slice(0,offset))?w[0].toUpperCase()+w.slice(1):w;
   return offset>0&&small.has(w)?w:w[0].toUpperCase()+w.slice(1);
  });
  return s;
 }
 window.CustomerText={normalize};
 function eligible(el){return el?.matches('input,textarea')&&!el.matches('[type="password"],[type="hidden"]')&&((el.form?.querySelector('[name="cpf"],[name="residential_street"],[name="receiver_name"]')||['client-form','package-form','pickup-form'].includes(el.form?.id)));}
 document.addEventListener('blur',e=>{if(eligible(e.target))e.target.value=normalize(e.target.name,e.target.value);},true);
 document.addEventListener('submit',e=>{for(const el of e.target.elements||[])if(eligible(el))el.value=normalize(el.name,el.value);},true);
})();
