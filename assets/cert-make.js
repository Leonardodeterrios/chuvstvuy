/* Страница для администратора: готовый сертификат из заказа.
   Данные заказа лежат в адресе после # и не уходят на сервер. */
(function(){
const CFG=JSON.parse(document.getElementById('cfg').textContent);
const $=s=>document.querySelector(s);
const cv=$('#cv'),ctx=cv.getContext('2d'),W=1200,H=1697,S=W/794;
const f={to:$('#f-to'),msg:$('#f-msg'),val:$('#f-val'),term:$('#f-term'),num:$('#f-num')},err=$('.mk-grid .mk-err'),err0=$('.mk-err0');
/* администратор вставляет сообщение клиента из WhatsApp, страница сама достаёт данные */
const parse=t=>{
  t=t.replace(/\s+/g,' ');
  const g=re=>{const x=t.match(re);return x?x[1].trim():''};
  const name=g(/в филиале ([^:]+):/);
  const b=Object.keys(CFG.branches).find(k=>CFG.branches[k].name===name)||'';
  let v=g(/в филиале [^:]+: (.+?), срок действия:/).replace(/ \([\d ]+ ₽\)$/,'');
  const term=g(/срок действия: (.+?)\.(?: Получатель| Пожелание| Меня|$)/);
  return {b,v,t:term?'Действителен '+term:'',to:g(/Получатель: (.+?)\.(?: Пожелание| Меня|$)/),m:g(/Пожелание: «(.+?)»/)};
};
const paste=$('#f-paste'),go=$('.mk-go'),body=$('.mk-grid');
let o={};
const start=()=>{
  o=parse(paste.value);
  if(!CFG.branches[o.b]){err0.textContent='Не получилось прочитать заказ. Скопируйте сообщение клиента целиком.';return}
  err0.textContent='';$('.mk-step1').hidden=true;body.hidden=false;init();
};
go.addEventListener('click',start);
const init=()=>{
const br=CFG.branches[o.b];
$('.mk-branch').textContent=br.name;
f.to.value=o.to||'';f.msg.value=o.m||'';f.val.value=o.v||'';f.term.value=o.t||'';
const yy=String(new Date().getFullYear()).slice(-2),key=`cv_cert_${br.letter}${yy}`;
let last=0;try{last=+localStorage.getItem(key)||0}catch(_){}
f.num.value=`${br.letter}-${yy}-${String(last+1).padStart(3,'0')}`;
const bg=new Image();bg.src=br.tpl;
/* текст по ширине: уменьшаем шрифт, пока строки не влезут */
const lines=(t,w)=>{const out=[];let cur='';for(const word of t.split(/\s+/)){const nx=cur?cur+' '+word:word;if(ctx.measureText(nx).width>w&&cur){out.push(cur);cur=word}else cur=nx}if(cur)out.push(cur);return out};
const block=(t,font,size,min,w,maxL)=>{let s=size,ls;do{ctx.font=font.replace('#',s);ls=lines(t,w);if(ls.length<=maxL&&ls.every(l=>ctx.measureText(l).width<=w))break;s-=1}while(s>min);return{ls,s}};
const center=(ls,s,cy,lh=1.15)=>{const tot=ls.length*s*lh;ls.forEach((l,i)=>ctx.fillText(l,CX,cy-tot/2+s*lh*(i+.5)))};
const L=br.layout||{to:[403,115],val:[552,119],x:[105.5,583],term:[1123*.922,79.4,635.2,'center'],num:[1123*.958,79.4,635.2,'center']};
const CX=(L.x[0]+L.x[1]/2)*S;
/* строка срока или номера: по центру или от левого края (раскладка шаблона) */
const line=(txt,r,font,size,min,color)=>{const left=r[3]==='left',w=r[2]*S,b=block(txt,font,size,min,w,1);ctx.fillStyle=color;ctx.font=font.replace('#',b.s);ctx.textAlign=left?'left':'center';ctx.fillText(b.ls[0]||'',left?r[1]*S:W/2,r[0]*S);ctx.textAlign='center'};
const draw=()=>{
  ctx.clearRect(0,0,W,H);if(bg.complete&&bg.naturalWidth)ctx.drawImage(bg,0,0,W,H);
  ctx.textAlign='center';ctx.textBaseline='middle';
  const pw=(L.x[1]-40)*S;
  /* плашка 1: имя и пожелание */
  const to=f.to.value.trim(),msg=f.msg.value.trim();
  const n=block(to||' ','600 #px Montserrat',msg?54:70,24,pw,1);
  let m={ls:[],s:0};if(msg){m=block(msg,'italic 400 #px Roboto',26,16,pw,2)}
  const gap=msg?10:0,totH=n.s*1.1+gap+m.ls.length*m.s*1.2,top=(L.to[0]+L.to[1]/2)*S-totH/2;
  ctx.fillStyle='#fff';ctx.font=`600 ${n.s}px Montserrat`;ctx.fillText(to,CX,top+n.s*.55);
  if(msg){ctx.fillStyle='rgba(244,240,232,.88)';ctx.font=`italic 400 ${m.s}px Roboto`;m.ls.forEach((l,i)=>ctx.fillText(l,CX,top+n.s*1.1+gap+m.s*1.2*(i+.5)))}
  /* плашка 2: что дарим */
  const v=block(f.val.value.trim(),'700 #px Montserrat',84,26,pw,2);
  ctx.fillStyle='#f0c070';ctx.font=`700 ${v.s}px Montserrat`;center(v.ls,v.s,(L.val[0]+L.val[1]/2)*S,1.12);
  /* срок и номер */
  line(f.term.value.trim(),L.term,'500 #px Montserrat',L.term[3]==='left'?27:31,16,'#fff');
  try{ctx.letterSpacing='2px'}catch(_){}
  line(`Номер сертификата: ${f.num.value.trim()}`,L.num,'600 #px Montserrat',L.num[3]==='left'?25:29,14,'#f0c070');
  try{ctx.letterSpacing='0px'}catch(_){}
};
const ready=Promise.all([document.fonts.load('600 40px Montserrat'),document.fonts.load('700 40px Montserrat'),document.fonts.load('400 20px Roboto'),new Promise(r=>{if(bg.complete)r();else{bg.onload=r;bg.onerror=r}})]);
ready.then(draw);
Object.values(f).forEach(i=>i.addEventListener('input',draw));
const fname=()=>`Сертификат ${f.num.value.trim()||br.letter}.jpg`;
const blob=()=>new Promise(r=>cv.toBlob(r,'image/jpeg',.92));
const remember=()=>{const mm=f.num.value.trim().match(/-(\d+)$/);if(mm){try{localStorage.setItem(key,String(Math.max(last,+mm[1])))}catch(_){}}};
const check=()=>{if(!/\d/.test(f.num.value)){err.textContent='Впишите номер сертификата';f.num.focus();return false}err.textContent='';return true};
$('.mk-dl').addEventListener('click',async()=>{if(!check())return;draw();const b=await blob();const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=fname();document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000);remember()});
const sh=$('.mk-share');
sh.hidden=!(navigator.canShare&&navigator.canShare({files:[new File([''],'a.jpg',{type:'image/jpeg'})]}));
sh.addEventListener('click',async()=>{if(!check())return;draw();const b=await blob();try{await navigator.share({files:[new File([b],fname(),{type:'image/jpeg'})]});remember()}catch(_){}});
};
})();
