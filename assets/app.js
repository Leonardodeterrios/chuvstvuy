{
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const lerp=(a,b,t)=>a+(b-a)*t;
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];

/* ---------- цели Метрики: клики по записи, телефону, мессенджерам ---------- */
document.addEventListener('click',e=>{
  const a=e.target.closest('[data-goal]');
  if(a&&window.ym&&window.METRIKA_ID) try{ym(window.METRIKA_ID,'reachGoal',a.dataset.goal)}catch(_){}
});

/* ---------- 1. слово, которое расслабляется ---------- */
const word=$('#word'),hero=$('.hero');
let paintWord=()=>{};
if(word&&hero){
  const spans=[...'ЧУВСТВУЙ'].map(l=>{const s=document.createElement('span');s.textContent=l;s.setAttribute('aria-hidden','true');word.appendChild(s);return s});
  const st=spans.map(()=>({r:0,t:0}));
  let px=-1,touched=false,scrollRelax=0;
  const COLD=[242,238,230],HOT=[242,200,121];
  const fit=()=>{spans.forEach(s=>s.style.fontVariationSettings='"wdth" 151,"wght" 230');
    word.style.fontSize='100px';const w=word.scrollWidth;
    word.style.fontSize=Math.min(100*(innerWidth*.94)/w,innerHeight*.3)+'px'};
  paintWord=()=>{
    const hw=hero.clientWidth;
    spans.forEach((s,i)=>{
      const o=st[i];let tgt=Math.max(o.t*.996,scrollRelax);
      if(px>=0){const b=s.getBoundingClientRect();const d=Math.abs(b.left+b.width/2-px)/(hw*.16);tgt=Math.max(tgt,Math.max(0,1-d*d))}
      o.t=px>=0?tgt:o.t*.996;
      o.r+=(Math.max(tgt,o.t)-o.r)*.08;
      const r=o.r;
      s.style.fontVariationSettings=`"wdth" ${lerp(25,151,r).toFixed(1)},"wght" ${lerp(900,230,r).toFixed(0)}`;
      const h=Math.max(0,Math.min(1,(r-.35)/.65));
      s.style.color=`rgb(${COLD.map((v,k)=>Math.round(lerp(v,HOT[k],h*.9)))})`;
    });
  };
  const hide=()=>{if(!touched){touched=true;const h=$('#hint');if(h)h.style.opacity=0}};
  word.addEventListener('pointermove',e=>{px=e.clientX;hide()});
  word.addEventListener('pointerdown',e=>{px=e.clientX;hide()});
  word.addEventListener('pointerleave',()=>px=-1);
  word.addEventListener('pointerup',e=>{if(e.pointerType!=='mouse')px=-1});
  addEventListener('scroll',()=>{scrollRelax=Math.min(1,scrollY/(innerHeight*.7))},{passive:true});
  addEventListener('resize',fit);
  const start=()=>{fit();
    if(reduce){st.forEach(o=>o.r=o.t=1);paintWord();return}
    const s0=performance.now(),run=()=>{const k=(performance.now()-s0)/2600;if(k>1||touched){if(!touched)px=-1;return}
      const r=word.getBoundingClientRect();px=r.left+r.width*(k*1.2-.1);requestAnimationFrame(run)};
    setTimeout(run,600)};
  (document.fonts&&document.fonts.ready?document.fonts.ready:Promise.resolve()).then(start);
}

/* ---------- 2. тепловая карта тела ---------- */
const tc=$('#thermal');
let paintThermal=null,thermalVis=false;
if(tc){
  const zones=JSON.parse($('#zones-data').textContent);
  const zl=$('#zones'),rec=$('#rec'),bodyEl=$('#body');
  zl.innerHTML=zones.map(z=>`<li><button type="button" data-z="${z.id}" aria-pressed="false">${z.name}</button></li>`).join('');
  const heatOf={};zones.forEach(z=>heatOf[z.id]={w:0});
  let chosen=null,hoverZ=null;
  const choose=id=>{chosen=id;const z=zones.find(x=>x.id===id);
    zl.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.z===id));
    rec.innerHTML=`<p class="t">${z.t}</p><p>${z.d}</p><p class="pr">${z.pr}</p><a class="btn lamp" href="#places" data-goal="pick_zone">Выбрать филиал и записаться</a>`};
  zl.addEventListener('click',e=>{const b=e.target.closest('button');if(b)choose(b.dataset.z)});
  const shapes=[];
  const cap=(x1,y1,x2,y2,r1,r2,z,n)=>{for(let i=0;i<=n;i++){const t=i/n;shapes.push([lerp(x1,x2,t),lerp(y1,y2,t),lerp(r1,r2,t),z])}};
  shapes.push([50,11,8.5,'head']);
  cap(50,20,50,25,4.6,5,'neck',3);cap(36,28,64,28,6,6,'neck',6);
  cap(41,34,59,34,9,9,'back',3);cap(42,44,58,44,8.5,8.5,'back',3);cap(43,54,57,54,8,8,'back',3);cap(44,61,56,61,8.5,8.5,'back',2);
  cap(32,30,27,52,4.6,3.8,'arms',7);cap(27,52,24,72,3.8,3,'arms',7);cap(68,30,73,52,4.6,3.8,'arms',7);cap(73,52,76,72,3.8,3,'arms',7);
  cap(43,68,57,68,9.5,9.5,'hips',3);cap(43,76,44,96,7.8,6,'hips',6);cap(57,76,56,96,7.8,6,'hips',6);
  cap(44,100,45,136,5.6,3.6,'legs',10);cap(56,100,55,136,5.6,3.6,'legs',10);
  const tx=tc.getContext('2d'),LW=100,LH=145,buf=document.createElement('canvas');buf.width=LW;buf.height=LH;
  const bx=buf.getContext('2d',{willReadFrequently:true});
  const stops=[[0,[15,17,16]],[.1,[18,22,46]],[.22,[30,42,107]],[.42,[63,58,160]],[.58,[161,61,143]],[.72,[232,96,76]],[.86,[255,169,77]],[1,[255,241,201]]];
  const LUT=new Uint8ClampedArray(768);
  for(let i=0;i<256;i++){const v=i/255;let k=0;while(k<stops.length-2&&v>stops[k+1][0])k++;
    const [a,ca]=stops[k],[b,cb]=stops[k+1],t=Math.max(0,Math.min(1,(v-a)/(b-a)));for(let j=0;j<3;j++)LUT[i*3+j]=lerp(ca[j],cb[j],t)}
  const fitT=()=>{const d=Math.min(devicePixelRatio||1,2);tc.width=Math.round(bodyEl.clientWidth*d);tc.height=Math.round(bodyEl.clientHeight*d)};
  new ResizeObserver(fitT).observe(bodyEl);fitT();
  const zoneAt=e=>{const r=tc.getBoundingClientRect();const x=(e.clientX-r.left)/r.width*LW,y=(e.clientY-r.top)/r.height*LH;
    let best=null,bd=1e9;shapes.forEach(s=>{const d=Math.hypot(s[0]-x,s[1]-y)-s[2];if(d<bd){bd=d;best=s[3]}});return bd<4?best:null};
  bodyEl.addEventListener('pointermove',e=>{hoverZ=zoneAt(e)});
  bodyEl.addEventListener('pointerleave',()=>hoverZ=null);
  bodyEl.addEventListener('click',e=>{const z=zoneAt(e);if(z)choose(z)});
  new IntersectionObserver(es=>thermalVis=es[0].isIntersecting).observe(bodyEl);
  paintThermal=t=>{
    zones.forEach(z=>{const o=heatOf[z.id];o.w+=((z.id===chosen?1:z.id===hoverZ?.45:0)-o.w)*.035});
    bx.globalCompositeOperation='source-over';bx.fillStyle='#000';bx.fillRect(0,0,LW,LH);
    bx.globalCompositeOperation='lighten';
    shapes.forEach((s,i)=>{
      const v=Math.round(255*Math.min(1,.4+.04*Math.sin(t*.9+i*.35)+heatOf[s[3]].w*.56)),R=s[2]*1.55;
      const g=bx.createRadialGradient(s[0],s[1],0,s[0],s[1],R);
      g.addColorStop(0,`rgb(${v},${v},${v})`);g.addColorStop(.45,`rgb(${v},${v},${v})`);
      const m=v*.6|0;g.addColorStop(.75,`rgb(${m},${m},${m})`);g.addColorStop(1,'rgb(0,0,0)');
      bx.fillStyle=g;bx.beginPath();bx.arc(s[0],s[1],R,0,6.283);bx.fill();
    });
    const img=bx.getImageData(0,0,LW,LH),d=img.data;
    for(let i=0;i<d.length;i+=4){const v=d[i];d[i]=LUT[v*3];d[i+1]=LUT[v*3+1];d[i+2]=LUT[v*3+2];d[i+3]=255}
    bx.globalCompositeOperation='source-over';bx.putImageData(img,0,0);
    tx.clearRect(0,0,tc.width,tc.height);tx.imageSmoothingEnabled=true;tx.imageSmoothingQuality='high';
    tx.filter=`blur(${Math.round(tc.width/120)}px)`;tx.drawImage(buf,0,0,tc.width,tc.height);tx.filter='none';
  };
  if(reduce)paintThermal(0);
}

/* ---------- 3. большая цена «расслабляется» при появлении ---------- */
const big=$('.fix .big');
if(big)new IntersectionObserver((es,o)=>es.forEach(e=>{if(e.isIntersecting){big.classList.add('relax');o.disconnect()}}),{threshold:.6}).observe(big);

/* ---------- 4. сертификат наклоняется за пальцем ---------- */
const card=$('#card'),stage=$('#stage');
if(card&&stage&&!reduce){
  stage.addEventListener('pointermove',e=>{const r=card.getBoundingClientRect();const x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
    card.style.transform=`rotateY(${(x-.5)*16}deg) rotateX(${(.5-y)*12}deg)`;card.style.setProperty('--gx',x*100+'%');card.style.setProperty('--gy',y*100+'%')});
  stage.addEventListener('pointerleave',()=>card.style.transform='');
}

/* ---------- 5. переключатель длительности на странице филиала ---------- */
const bp=$('#bprice');
if(bp){
  const prices=JSON.parse(bp.dataset.prices);
  const rub=n=>n==null?'уточняйте':Number(n).toLocaleString('ru-RU')+' ₽';
  $$('.tab').forEach(t=>t.addEventListener('click',()=>{
    $$('.tab').forEach(x=>x.setAttribute('aria-pressed',x===t));
    const m=t.dataset.m;bp.querySelector('.n').textContent=rub(prices[m]);
    bp.querySelector('.u').textContent='любой массаж, '+m+' минут';
  }));
}

/* ---------- цикл анимации ---------- */
if(!reduce){
  const t0=performance.now();
  const loop=()=>{const t=(performance.now()-t0)/1000;paintWord();if(paintThermal&&thermalVis)paintThermal(t);requestAnimationFrame(loop)};
  requestAnimationFrame(loop);
}
}
