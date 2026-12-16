{
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];

/* экран загрузки: фото проявляется из размытия по мере загрузки, камера медленно подъезжает, касание даёт тёплый свет, как от свечи */
let LP=0;
function water(box){
  if(!box)return;
  const im=box.querySelector('img');
  const show=()=>im.classList.add('ok');
  if(im.complete&&im.naturalWidth)show();else im.addEventListener('load',show,{once:true});
  if(reduce)return;
  const cv=document.createElement('canvas');box.prepend(cv);
  const gl=cv.getContext('webgl',{antialias:false});if(!gl){cv.remove();return}
  const VS='attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;gl_Position=vec4(a,0.,1.);}';
  const FS=`precision mediump float;varying vec2 v;uniform sampler2D tx;uniform vec2 res,img,m,f;uniform float t,p,b;
vec3 at(vec2 c){return texture2D(tx,c).rgb;}
void main(){
  vec2 uv=vec2(v.x,1.-v.y);float ra=res.x/res.y,ia=img.x/img.y;
  vec2 sc=ra>ia?vec2(1.,ia/ra):vec2(ra/ia,1.);
  float z=1.-.1*(1.-exp(-t*.55))-.004*t;
  vec2 c=((uv-.5)*z+.5)*sc+(1.-sc)*f;
  vec3 col=at(c);
  if(b>.002){
    float r=b*.018;vec3 s=col;
    for(int i=0;i<12;i++){float a=float(i)*2.39996;float k=sqrt((float(i)+.5)/12.);s+=at(c+vec2(cos(a),sin(a)*ra)*r*k*sc);}
    col=s/13.;
  }
  vec2 d=uv-m;d.x*=ra;
  float g=exp(-dot(d,d)*6.);
  col+=vec3(1.,.76,.48)*g*p*.55;
  col=mix(col,col*vec3(1.06,.98,.9),g*p*.5);
  gl_FragColor=vec4(col,1.);
}`;
  const sh=(ty,src)=>{const o=gl.createShader(ty);gl.shaderSource(o,src);gl.compileShader(o);return o};
  const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);
  if(!gl.getProgramParameter(pr,gl.LINK_STATUS)){cv.remove();return}
  gl.useProgram(pr);
  const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
  const al=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(al);gl.vertexAttribPointer(al,2,gl.FLOAT,false,0,0);
  const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
  [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T].forEach(k=>gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE));
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
  const U=k=>gl.getUniformLocation(pr,k),u={res:U('res'),img:U('img'),m:U('m'),f:U('f'),t:U('t'),p:U('p'),b:U('b')};
  const fx=+(box.dataset.fx||.5),fy=+(box.dataset.fy||.5);
  let ok=false,alive=true,mx=.5,my=.5,tx=.5,ty=.5,pw=0,tp=0;
  const load=()=>{try{gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,im);gl.uniform2f(u.img,im.naturalWidth,im.naturalHeight);ok=true;box.classList.add('gl');cv.classList.add('on')}catch(_){cv.remove();alive=false}};
  if(im.complete&&im.naturalWidth)load();else im.addEventListener('load',load,{once:true});
  const fit=()=>{const k=Math.min(devicePixelRatio||1,1);cv.width=Math.round(innerWidth*k);cv.height=Math.round(innerHeight*k);gl.viewport(0,0,cv.width,cv.height)};
  addEventListener('resize',fit);fit();
  const pos=e=>[e.clientX/innerWidth,e.clientY/innerHeight];
  ld.addEventListener('pointermove',e=>{[tx,ty]=pos(e);tp=1});
  ld.addEventListener('pointerdown',e=>{[tx,ty]=pos(e);mx=tx;my=ty;tp=1});
  ld.addEventListener('pointerup',e=>{if(e.pointerType!=='mouse')tp=0});
  ld.addEventListener('pointerleave',()=>tp=0);
  const t0=performance.now();
  const draw=()=>{
    if(!alive||!ld.isConnected)return;
    if(ok){
      mx+=(tx-mx)*.12;my+=(ty-my)*.12;pw+=(tp-pw)*.06;
      gl.uniform2f(u.res,cv.width,cv.height);gl.uniform2f(u.m,mx,my);gl.uniform2f(u.f,fx,fy);
      gl.uniform1f(u.t,(performance.now()-t0)/1000);gl.uniform1f(u.p,pw);gl.uniform1f(u.b,1.-LP);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    }
    requestAnimationFrame(draw);
  };
  draw();
}

/* экран загрузки: полоска идёт по реальной загрузке фото, но не быстрее MIN мс */
const html=document.documentElement;
const ready=()=>{html.classList.add('ready');dispatchEvent(new Event('cv:ready'))};
const ld=$('.loader');
if(ld&&html.classList.contains('loading')){
  water(ld.querySelector('.water'));
  const bar=ld.querySelector('.l-bar i'),MIN=reduce?400:3000,MAX=4500,t0=performance.now();
  const imgs=$$('img:not([loading=lazy])');let done=0;
  const tick=()=>done++;
  imgs.forEach(i=>{if(i.complete)done++;else{i.addEventListener('load',tick,{once:true});i.addEventListener('error',tick,{once:true})}});
  let fonts=false;(document.fonts?document.fonts.ready:Promise.resolve()).then(()=>fonts=true);
  let shown=0;
  const step=()=>{
    const el=performance.now()-t0;
    const real=(done+(fonts?1:0))/(imgs.length+1);
    const time=Math.min(1,el/MIN);
    let goal=el>MAX?1:Math.min(real,time);
    shown+=(goal-shown)*.09;if(goal===1&&shown>.995)shown=1;
    bar.style.setProperty('--p',shown.toFixed(4));LP=shown;ld.style.setProperty('--lp',shown.toFixed(3));
    if(shown<1)return requestAnimationFrame(step);
    setTimeout(()=>{
      ld.classList.add('out');ready();
      setTimeout(()=>{html.classList.remove('loading');ld.remove()},950);
    },280);
  };
  requestAnimationFrame(step);
}else{ld&&ld.remove();requestAnimationFrame(ready)}

/* переход внутри сайта: на следующей странице загрузку не показываем */
document.addEventListener('click',e=>{
  const a=e.target.closest('a[href]');
  if(a&&a.origin===location.origin&&!a.hash&&a.target!=='_blank')try{sessionStorage.setItem('cv_nav','1')}catch(_){}
});

/* согласие на обработку ПД: кнопка формы активна только с отмеченной галочкой */
$$('[data-consent]').forEach(cb=>{
  const btns=$$(`[data-needs-consent="${cb.dataset.consent}"]`);
  const sync=()=>btns.forEach(b=>{b.disabled=!cb.checked;b.setAttribute('aria-disabled',String(!cb.checked))});
  cb.addEventListener('change',sync);sync();
});

/* Яндекс Метрика: грузится сразу, баннер о cookie только сообщает. Кто нажал «Отказаться», у того со следующей страницы не грузится. Без номера счётчика ничего не происходит */
const MID=window.METRIKA_ID;
const goal=(n,p)=>{if(MID&&window.ym)try{ym(MID,'reachGoal',n,p)}catch(_){}};
const ymLoad=()=>{
  if(!MID||window.ym)return;
  (function(m,e,t,r,i,k,a){m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};m[i].l=1*new Date();k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)})(window,document,'script','https://mc.yandex.ru/metrika/tag.js','ym');
  ym(MID,'init',{clickmap:true,trackLinks:true,accurateTrackBounce:true,webvisor:true});
};
if(MID){
  let ck='';try{ck=localStorage.getItem('cv_cookie')||''}catch(_){}
  if(ck!=='no')ymLoad();
  if(!ck){
    const pre=(document.querySelector('link[rel=stylesheet]').getAttribute('href').split('assets/')[0])||'';
    const bn=document.createElement('div');bn.className='cookie';bn.setAttribute('role','dialog');bn.setAttribute('aria-label','Cookie');
    bn.innerHTML=`<p>Мы используем cookie и Яндекс Метрику, чтобы делать сайт удобнее. <a href="${pre}privacy/">Подробнее</a></p><div><button type="button" class="btn lamp sm" data-c="yes">Хорошо</button><button type="button" class="btn line sm" data-c="no">Отказаться</button></div>`;
    document.body.appendChild(bn);requestAnimationFrame(()=>bn.classList.add('on'));
    bn.addEventListener('click',e=>{const b=e.target.closest('[data-c]');if(!b)return;try{localStorage.setItem('cv_cookie',b.dataset.c)}catch(_){}bn.remove();goal(b.dataset.c==='yes'?'cookie_yes':'cookie_no')});
  }
}
/* цели: любые элементы с data-goal (запись, телефон, мессенджеры, сертификаты) */
document.addEventListener('click',e=>{
  const a=e.target.closest('[data-goal]');
  if(a)goal(a.dataset.goal);
});

/* шапка темнеет после первого экрана */
const top=$('.top'),first=$('.hero,.bhero');
if(top){const f=()=>top.classList.toggle('solid',!first||scrollY>40);addEventListener('scroll',f,{passive:true});f()}

/* фото откликается на касание: мягкая волна, как по маслу */
const VS='attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;gl_Position=vec4(a,0.,1.);}';
const FS=`precision mediump float;varying vec2 v;uniform sampler2D tx;uniform vec2 res,img,m,f;uniform float t,p;
void main(){
  vec2 uv=vec2(v.x,1.-v.y);float ra=res.x/res.y,ia=img.x/img.y;
  vec2 sc=ra>ia?vec2(1.,ia/ra):vec2(ra/ia,1.);
  vec2 q=uv-m;q.x*=ra;float d=length(q);
  float wave=sin(d*24.-t*2.6)*exp(-d*3.4)*p;
  vec2 off=normalize(q+1e-4)*wave*.011+vec2(sin(uv.y*6.+t*.5),cos(uv.x*5.-t*.4))*.0022;
  vec2 c=(uv-.5)*sc+sc*.5+(1.-sc)*f+off;
  vec3 col=vec3(texture2D(tx,c+off*.5).r,texture2D(tx,c).g,texture2D(tx,c-off*.5).b);
  col+=vec3(1.,.86,.6)*max(wave,0.)*.07;
  gl_FragColor=vec4(col,1.);
}`;
$$('.liquid').forEach(el=>{
  if(reduce)return;
  const im=el.querySelector('img');if(!im)return;
  const cv=document.createElement('canvas');el.appendChild(cv);
  const gl=cv.getContext('webgl',{premultipliedAlpha:false,antialias:false});if(!gl){cv.remove();return}
  const sh=(ty,src)=>{const s=gl.createShader(ty);gl.shaderSource(s,src);gl.compileShader(s);return s};
  const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);
  if(!gl.getProgramParameter(pr,gl.LINK_STATUS)){cv.remove();return}
  gl.useProgram(pr);
  const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
  const al=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(al);gl.vertexAttribPointer(al,2,gl.FLOAT,false,0,0);
  const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
  [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T].forEach(k=>gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE));
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
  const U=n=>gl.getUniformLocation(pr,n),u={res:U('res'),img:U('img'),m:U('m'),f:U('f'),t:U('t'),p:U('p'),b:U('b')};
  const fx=+((innerWidth<=700&&el.dataset.fxm)||el.dataset.fx||.5),fy=+(el.dataset.fy||.5);
  let ready=false,vis=true,mx=.5,my=.5,tx=.5,ty=.5,p=0,tp=0;
  const load=()=>{try{gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,im);gl.uniform2f(u.img,im.naturalWidth,im.naturalHeight);ready=true;cv.classList.add('on')}catch(_){cv.remove()}};
  if(im.complete&&im.naturalWidth)load();else im.addEventListener('load',load,{once:true});
  const fit=()=>{const d=Math.min(devicePixelRatio||1,1.5);cv.width=Math.round(el.clientWidth*d);cv.height=Math.round(el.clientHeight*d);gl.viewport(0,0,cv.width,cv.height)};
  new ResizeObserver(fit).observe(el);fit();
  new IntersectionObserver(es=>vis=es[0].isIntersecting).observe(el);
  const host=el.parentElement;
  const pos=e=>{const r=el.getBoundingClientRect();return[(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height]};
  host.addEventListener('pointermove',e=>{[tx,ty]=pos(e);tp=1});
  host.addEventListener('pointerleave',()=>tp=0);
  host.addEventListener('pointerdown',e=>{[tx,ty]=pos(e);mx=tx;my=ty;p=1.5;tp=e.pointerType==='mouse'?1:0});
  const t0=performance.now();
  const hello=()=>setTimeout(()=>{if(p<.2){mx=tx=fx;my=ty=.55;p=1.3}},700); // приветственная волна
  html.classList.contains('ready')?hello():addEventListener('cv:ready',hello,{once:true});
  const draw=()=>{
    if(ready&&vis){
      mx+=(tx-mx)*.08;my+=(ty-my)*.08;p+=(tp-p)*.03;
      gl.uniform2f(u.res,cv.width,cv.height);gl.uniform2f(u.m,mx,my);gl.uniform2f(u.f,fx,fy);
      gl.uniform1f(u.t,(performance.now()-t0)/1000);gl.uniform1f(u.p,p);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    }
    requestAnimationFrame(draw);
  };
  draw();
});

/* листалка «Как у нас внутри» */
const gal=$('.gal');
if(gal){
  const sl=gal.querySelector('.slides'),slides=[...sl.children],dots=[...gal.querySelectorAll('.dots button')],cnt=gal.querySelector('.cnt b');
  const cur=()=>Math.round(sl.scrollLeft/sl.clientWidth);
  const go=i=>{i=(i+slides.length)%slides.length;sl.scrollTo({left:i*sl.clientWidth,behavior:reduce?'auto':'smooth'})};
  const mark=()=>{const i=cur();dots.forEach((d,k)=>k===i?d.setAttribute('aria-current','true'):d.removeAttribute('aria-current'));if(cnt)cnt.textContent=i+1};
  sl.addEventListener('scroll',()=>requestAnimationFrame(mark),{passive:true});
  dots.forEach((d,k)=>d.addEventListener('click',()=>go(k)));
  gal.querySelector('.prev').addEventListener('click',()=>go(cur()-1));
  gal.querySelector('.next').addEventListener('click',()=>go(cur()+1));
  sl.addEventListener('keydown',e=>{if(e.key==='ArrowRight'){e.preventDefault();go(cur()+1)}if(e.key==='ArrowLeft'){e.preventDefault();go(cur()-1)}});
  /* фото листаются сами, пока человек не тронул листалку */
  let auto=null;
  const stop=()=>{gal.classList.add('touched');clearInterval(auto);auto=null};
  if(!reduce&&slides.length>1){
    const start=()=>{auto=setInterval(()=>{if(!document.hidden&&scrollY<gal.offsetHeight)go(cur()+1)},4000)};
    html.classList.contains('ready')?start():addEventListener('cv:ready',start,{once:true});
  }
  ['pointerdown','wheel','keydown'].forEach(t=>gal.addEventListener(t,e=>{if(!e.target.closest('.in a'))stop()},{passive:true}));
  sl.addEventListener('touchstart',stop,{passive:true});
  /* на компьютере листаем мышью: тянем фото */
  let down=null;
  sl.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse'){down={x:e.clientX,l:sl.scrollLeft};sl.style.scrollSnapType='none'}});
  addEventListener('pointermove',e=>{if(down)sl.scrollLeft=down.l-(e.clientX-down.x)});
  addEventListener('pointerup',e=>{if(!down)return;const dx=e.clientX-down.x;const i=Math.round(down.l/sl.clientWidth)+(dx<-40?1:dx>40?-1:0);down=null;sl.style.scrollSnapType='';go(i)});
}

/* со страницы техники: массаж сразу выбран в карточке филиала */
document.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('a[data-pick]');if(a)try{sessionStorage.setItem('cv_pick',a.dataset.pick)}catch(_){}});

/* связь с администратором: WhatsApp, Telegram или MAX.
   Все ссылки wa.me на сайте открывают маленькое окно выбора. WhatsApp получает текст сам,
   в Telegram и MAX текст копируется, клиент вставляет его в чат. Последний выбор стоит первым. */
const MS=(()=>{try{return JSON.parse($('#msgr').textContent)}catch(_){return null}})();
let msm=null;
const copyText=t=>{try{navigator.clipboard.writeText(t).catch(()=>{})}catch(_){const x=document.createElement('textarea');x.value=t;document.body.appendChild(x);x.select();try{document.execCommand('copy')}catch(_){}x.remove()}};
const toast=t=>{let el=$('.toast');if(!el){el=document.createElement('div');el.className='toast';el.setAttribute('role','status');document.body.appendChild(el)}el.textContent=t;el.classList.add('on');clearTimeout(el._t);el._t=setTimeout(()=>el.classList.remove('on'),6000)};
const msgr=text=>{
  if(!MS||(!MS.tg&&!MS.max)){location.href=waText(MS?MS.wa:'',text||'');return}
  const L=[['wa','WhatsApp'],['tg','Telegram'],['max','MAX']].filter(([k])=>MS[k]);
  let last='';try{last=localStorage.getItem('cv_msgr')||''}catch(_){}
  L.sort((x,y)=>(y[0]===last)-(x[0]===last));
  if(!msm){
    msm=document.createElement('div');msm.className='qmodal msm';msm.hidden=true;msm.setAttribute('role','dialog');msm.setAttribute('aria-modal','true');msm.setAttribute('aria-label','Написать администратору');
    msm.innerHTML='<div class="qm-in"><button type="button" class="qm-x" aria-label="Закрыть"></button><p class="k">Администратор</p><h3 class="ms-h">Где вам удобнее?</h3><div class="ms-row"></div><p class="ms-note"></p></div>';
    document.body.appendChild(msm);
    const close=()=>{msm.hidden=true;if(!$$('.qmodal').some(m=>m!==msm&&!m.hidden))html.classList.remove('modal')};
    msm._close=close;
    msm.querySelector('.qm-x').addEventListener('click',close);
    msm.addEventListener('click',e=>{if(e.target===msm)close()});
    addEventListener('keydown',e=>{if(e.key==='Escape'&&!msm.hidden)close()});
  }
  const row=msm.querySelector('.ms-row');
  row.innerHTML=L.map(([k,n])=>`<a class="ms-b ms-${k}" href="${(k==='wa'?waText(MS.wa,text||''):MS[k]).replace(/"/g,'&quot;')}" target="_blank" rel="noopener" data-k="${k}" data-goal="msg_${k}"><b>${n}</b>${k!=='wa'&&text?'<span>текст скопируется, вставьте его сами в чат</span>':''}</a>`).join('');
  row.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{
    const k=a.dataset.k;try{localStorage.setItem('cv_msgr',k)}catch(_){}
    if(k!=='wa'&&text){copyText(text);toast('Текст скопирован. В чате нажмите «Вставить» и отправьте.')}
    setTimeout(msm._close,300);
  }));
  msm.querySelector('.ms-note').textContent=text?'В WhatsApp сообщение подставится само.':'';
  msm.hidden=false;html.classList.add('modal');
};
document.addEventListener('click',e=>{
  const a=e.target.closest&&e.target.closest('a[href^="https://wa.me/"]');
  if(!a||a.hasAttribute('data-direct')||a.closest('.msm')||!MS||(!MS.tg&&!MS.max))return; // кнопка WhatsApp в самом окне выбора открывает WhatsApp
  e.preventDefault();
  let t='';try{t=new URL(a.href).searchParams.get('text')||''}catch(_){}
  msgr(t);
},true);

/* сеансы 30 / 50 / 100 минут: тело или лицо, выбор массажа и запись в WhatsApp с готовым текстом */
const waText=(href,txt)=>href.startsWith('https://wa.me/')?href.split('?')[0]+'?text='+encodeURIComponent(txt):href;
const cardApi={},VISIT={v:'first'};
/* DIKIDI: какая услуга открывается и нужен ли комментарий с пожеланиями */
const DK=(()=>{try{return JSON.parse($('#cvdata').textContent).dk}catch(_){return null}})();
const FACE=id=>id.startsWith('face');
const dkResolve=(card,ids)=>{
  if(!DK)return null;
  const S=DK.s,mins=card.dataset.mins,first=!!card.dataset.first&&VISIT.v==='first';
  let id=null,note=ids.length>0;
  if(mins==='100'){id=S[ids.some(FACE)?'100:mix':'100:body']}
  else if(mins==='50'){
    const g=ids.length&&FACE(ids[0])?'face':'body';
    if(first){id=S['50f:'+g]||S['50f:body']}
    else if(ids.length){id=S['50:'+ids[0]];note=ids.length>1||!id;if(!id)id=S['50:any_'+g]||null}
    else id=S['50:any_body']||null;
  }else{
    if(ids.length){id=S['30:'+ids[0]];note=ids.length>1||!id}
    if(!id)id=S['30:neck']||S['30:back']||null;
  }
  if(!id){const k=Object.keys(S).find(k=>k.startsWith(mins+':'));if(k)id=S[k]}
  const url=id?`https://dikidi.net/${DK.company}?p=2.pi-ssm-sd&s=${id}`:`https://dikidi.net/${DK.company}?p=1.pi-ssm`;
  return {url,note};
};
let dkm=null;
const dkModal=(url,text)=>{
  goal('dikidi_copy');
  if(!dkm){
    dkm=document.createElement('div');dkm.className='qmodal dkm';dkm.hidden=true;dkm.setAttribute('role','dialog');dkm.setAttribute('aria-modal','true');
    dkm.innerHTML='<div class="qm-in"><button type="button" class="qm-x" aria-label="Закрыть"></button><p class="k">Запись онлайн</p><h3 class="dk-h">Ваш выбор скопирован</h3><p class="dk-t"></p><div class="dk-box"></div><a class="btn lamp dk-go" target="_blank" rel="noopener">Перейти к выбору времени</a><p class="dk-small">Окно записи откроется в новой вкладке.</p></div>';
    document.body.appendChild(dkm);
    const close=()=>{dkm.hidden=true;html.classList.remove('modal')};
    dkm.querySelector('.qm-x').addEventListener('click',close);
    dkm.addEventListener('click',e=>{if(e.target===dkm)close()});
    dkm.querySelector('.dk-go').addEventListener('click',()=>setTimeout(close,300));
    addEventListener('keydown',e=>{if(e.key==='Escape'&&!dkm.hidden)close()});
  }
  dkm.querySelector('.dk-t').textContent='На последнем шаге записи вставьте этот текст в поле «Комментарий». Так мастер заранее узнает, какой массаж вы хотите.';
  dkm.querySelector('.dk-box').textContent=text;
  dkm.querySelector('.dk-go').href=url;
  dkm.hidden=false;html.classList.add('modal');
};
$$('.sess').forEach(card=>{
  const btn=card.querySelector('.pick-btn'),label=btn.querySelector('span'),chips=[...card.querySelectorAll('.chip')],go=card.querySelector('.s-go'),hint=card.querySelector('.s-hint');
  const tabs=[...card.querySelectorAll('.seg button')],groups=[...card.querySelectorAll('.chips')];
  const max=+card.dataset.max,base=hint.textContent,{branch,dur,price,mins}=card.dataset;
  const on=()=>chips.filter(c=>c.getAttribute('aria-pressed')==='true');
  const render=()=>{
    const s=on().map(c=>c.textContent);
    label.textContent=s.length?s.join(' + '):'Выберите массаж';btn.classList.toggle('on',s.length>0);
    const fv=card.dataset.first&&VISIT.v==='first'?', первый визит':'';
    go.href=waText(go.href,`Здравствуйте! Хочу записаться в филиал ${branch}: ${dur}${s.length?', '+s.join(', '):''} (${card.dataset.price}${fv}).`);
    if(card._sync)card._sync();
  };
  card._render=render;
  const onl=card.querySelector('.s-online');
  const pickedIds=()=>on().map(c=>c.dataset.id);
  const syncOnline=()=>{if(!onl)return;const r=dkResolve(card,pickedIds());if(r)onl.href=r.url};
  card._online=()=>{
    const r=dkResolve(card,pickedIds());if(!r)return;
    const names=on().map(c=>c.textContent);
    if(!r.note){window.open(r.url,'_blank','noopener');return}
    const fv=card.dataset.first&&VISIT.v==='first'?', первый визит':'';
    const txt=`Пожелания: ${names.join(' + ')} (${card.dataset.dur}${fv})`;
    try{navigator.clipboard.writeText(txt).catch(()=>{})}catch(_){}
    dkModal(r.url,txt);
  };
  card._sync=syncOnline;syncOnline();
  if(onl)onl.addEventListener('click',e=>{const r=dkResolve(card,pickedIds());if(r&&r.note){e.preventDefault();card._online()}});
  const tab=g=>{
    if(!tabs.length)return;
    tabs.forEach(t=>t.setAttribute('aria-selected',String(t.dataset.g===g)));
    groups.forEach(x=>x.hidden=x.dataset.g!==g);
    chips.forEach(c=>{if(c.closest('.chips').dataset.g!==g)c.setAttribute('aria-pressed','false')});
    hint.textContent=base;render();
  };
  tabs.forEach(t=>t.addEventListener('click',()=>tab(t.dataset.g)));
  const open=v=>{
    $$('.sess.open').forEach(o=>{if(o!==card){o.classList.remove('open');o.querySelector('.pick-btn').setAttribute('aria-expanded','false')}});
    card.classList.toggle('open',v);btn.setAttribute('aria-expanded',String(v));
  };
  btn.addEventListener('click',()=>open(!card.classList.contains('open')));
  chips.forEach(c=>c.addEventListener('click',()=>{
    const was=c.getAttribute('aria-pressed')==='true';
    if(!was&&on().length>=max){hint.textContent=`В этот сеанс помещается до ${max} техник: снимите одну, чтобы выбрать другую.`;c.classList.remove('no');void c.offsetWidth;c.classList.add('no');return}
    hint.textContent=base;c.setAttribute('aria-pressed',String(!was));render();
  }));
  cardApi[mins]=(ids,quiet)=>{
    chips.forEach(c=>c.setAttribute('aria-pressed','false'));
    const first=chips.find(c=>c.dataset.id===ids[0]);
    if(first&&tabs.length)tab(first.closest('.chips').dataset.g);
    ids.forEach(id=>{const c=chips.find(x=>x.dataset.id===id);if(c)c.setAttribute('aria-pressed','true')});
    render();if(quiet)return;open(true);
    card.scrollIntoView({behavior:reduce?'auto':'smooth',block:'center'});
    card.classList.remove('flash');void card.offsetWidth;card.classList.add('flash');
  };
  render();
});
/* первый визит или уже были: цены в карточках меняются */
const vbtns=$$('.vseg button');
vbtns.forEach(b=>b.addEventListener('click',()=>{
  VISIT.v=b.dataset.v;const sec=$('#sess');if(sec)sec.dataset.visit=VISIT.v;
  vbtns.forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
  $$('.sess[data-first]').forEach(c=>{const p=c.dataset[VISIT.v];c.dataset.price=p;const pv=c.querySelector('.pv');pv.textContent=p;pv.classList.remove('bump');void pv.offsetWidth;pv.classList.add('bump');c._render&&c._render()});
}));
/* абонементы: покупка в WhatsApp с готовым текстом */
$$('#passes [data-text]').forEach(a=>{const b=$('.sess');a.href=waText(a.href,`Здравствуйте! Хочу купить в филиале ${b?b.dataset.branch:''}: ${a.dataset.text}.`)});
$$('.happy [data-text]').forEach(a=>{const b=$('.sess');a.href=waText(a.href,`Здравствуйте! Хочу записаться в филиал ${b?b.dataset.branch:''}: ${a.dataset.text}.`)});
$$('.spa [data-text]').forEach(a=>{const b=$('.sess');a.href=waText(a.href,`Здравствуйте! Хочу записаться в филиал ${b?b.dataset.branch:''}: ${a.dataset.text}.`)});
$$('.spp [data-text]').forEach(a=>{const b=$('.sess');a.href=waText(a.href,`Здравствуйте! Хочу записаться в филиал ${b?b.dataset.branch:''}: ${a.dataset.text}. Подскажите, пожалуйста, свободное время.`)});
$$('a[data-goal="write"]').forEach(a=>{const b=$('.sess');if(b)a.href=waText(a.href,`Здравствуйте! Пишу с сайта, филиал ${b.dataset.branch}.`)});
/* выбор пришёл из теста на другой странице */
try{const p=JSON.parse(sessionStorage.getItem('cv_pick')||'null');if(p&&cardApi[p.mins]){sessionStorage.removeItem('cv_pick');setTimeout(()=>cardApi[p.mins](p.ids),html.classList.contains('ready')?300:1200)}}catch(_){}

/* тест: какой массаж нужен именно вам */
const qm=$('.qmodal');
let lastFocus=null;
function closeQuiz(){if(!qm||qm.hidden)return;qm.hidden=true;html.classList.remove('modal');if(lastFocus)lastFocus.focus({preventScroll:true})}
function openQuiz(){if(!qm)return;lastFocus=document.activeElement;qm.hidden=false;html.classList.add('modal');const q=qm.querySelector('.quiz');if(q&&q._start)q._start();const x=qm.querySelector('.qm-x');if(x)x.focus({preventScroll:true})}
if(qm){
  $$('button.q-open').forEach(b=>b.addEventListener('click',openQuiz));
  qm.querySelector('.qm-x').addEventListener('click',closeQuiz);
  qm.addEventListener('click',e=>{if(e.target===qm)closeQuiz()});
  addEventListener('keydown',e=>{if(e.key==='Escape')closeQuiz()});
}
const CV=(()=>{try{return JSON.parse($('#cvdata').textContent)}catch(_){return null}})();
$$('.quiz').forEach(qz=>{
  if(!CV)return;
  const Q=[
    {q:'Чего хочется больше всего?',a:[
      ['Расслабиться и снять стресс',{relax:3,head:2,general:1}],
      ['Убрать боль и зажатость в мышцах',{sport:3,back_neck:3,back:1}],
      ['Чтобы ушли отёки и тяжесть',{lymph:3,face_lymph:1}],
      ['Подтянуть фигуру и кожу',{anti:3,honey:2,lymph:1}],
      ['Свежее, отдохнувшее лицо',{face_classic:3,face_lymph:3}]]},
    {q:'Где чаще всего чувствуете напряжение?',a:[
      ['Шея и плечи',{back_neck:3,neck:3,head:1}],
      ['Спина',{back_neck:2,back:3,sport:1}],
      ['Ноги',{lymph:2,anti:1,sport:1}],
      ['Устаёт всё тело',{general:3,relax:1}],
      ['Лицо: отёки по утрам, усталый вид',{face_lymph:2,face_classic:2}]]},
    {q:'Какое давление вам нравится?',a:[
      ['Мягкое, почти невесомое',{relax:2,lymph:1,face_lymph:1,head:1}],
      ['Среднее',{general:2,back_neck:1,face_classic:1,back:1}],
      ['Сильное, чтобы чувствовать каждую мышцу',{sport:3,anti:1,honey:1}]]},
    {q:'Сколько времени готовы себе подарить?',a:[
      ['30 минут, быстро и по делу','30'],
      ['50 минут, классический сеанс','50'],
      ['100 минут, полный отдых','100']]}
  ];
  const run=qz.querySelector('.q-run'),res=qz.querySelector('.q-res'),intro=qz.querySelector('.q-intro'),slug=qz.dataset.branch;
  let step=0,ans=[];
  const show=el=>[intro,run,res].forEach(x=>x.hidden=x!==el);
  const esc=t=>String(t).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const ask=()=>{
    const q=Q[step];goal(step?`quiz_q${step+1}`:'quiz_start');
    run.innerHTML=`<div class="q-top"><span>Вопрос ${step+1} из ${Q.length}</span>${step?'<button type="button" class="q-back">Назад</button>':''}</div><div class="q-bar"><i style="width:${(step/Q.length)*100}%"></i></div><h3>${esc(q.q)}</h3><div class="q-opts">${q.a.map((a,i)=>`<button type="button" data-i="${i}">${esc(a[0])}</button>`).join('')}</div>`;
    requestAnimationFrame(()=>{const b=run.querySelector('.q-bar i');if(b)b.style.width=((step+.4)/Q.length*100)+'%'});
    run.querySelectorAll('.q-opts button').forEach(b=>b.addEventListener('click',()=>{ans[step]=+b.dataset.i;step++;step<Q.length?ask():result()}));
    const bk=run.querySelector('.q-back');if(bk)bk.addEventListener('click',()=>{step--;ask()});
  };
  const result=()=>{
    goal('quiz_done');const sc={};
    for(let i=0;i<3;i++)Object.entries(Q[i].a[ans[i]][1]).forEach(([k,v])=>sc[k]=(sc[k]||0)+v);
    const mins=Q[3].a[ans[3]][1],m=CV.menu[mins];
    const ok=Object.keys(sc).filter(k=>m.ids.includes(k)).sort((a,b)=>sc[b]-sc[a]);
    if(!ok.length)ok.push(mins==='30'?'back_neck':'general');
    const top=ok[0],pick=[top];
    for(const k of ok.slice(1)){
      if(pick.length>=(mins==='100'?3:2))break;
      if(!m.mix&&CV.t[k].g!==CV.t[top].g)continue;
      if(sc[k]>=sc[top]*.6)pick.push(k);
    }
    if(mins==='100'&&pick.length<2){const extra=CV.t[top].g==='face'?'head':'face_classic';if(m.ids.includes(extra))pick.push(extra)}
    const names=pick.map(k=>CV.t[k].n);
    const brs=CV.br;
    let actions;
    const modal=qz.dataset.modal==='1';
    const card=$(`.sess[data-mins="${mins}"]`);
    if(modal&&card){
      const go=card.querySelector('.s-go');
      const href=waText(go.getAttribute('href'),`Здравствуйте! Хочу записаться в филиал ${card.dataset.branch}: ${mins} минут, ${names.join(', ')} (${card.dataset.price}). Массаж подобран по тесту на сайте.`);
      const onl=card.querySelector('.s-online');
      actions=`<div class="q-acts">${onl?'<button type="button" class="btn lamp q-online" data-goal="quiz_dikidi">Записаться онлайн по итогам теста</button>':''}<a class="btn ${onl?'line':'lamp'}" href="${esc(href)}" data-goal="quiz_book">${onl?'Записаться через администратора':'Записаться по итогам теста'}</a><button type="button" class="btn line q-self" data-goal="quiz_self">Выбрать самостоятельно</button></div>`;
    }else if(slug&&cardApi[mins]){
      actions=`<button type="button" class="btn lamp q-use">Выбрать в записи</button>`;
    }else{
      const link=sl=>{const a=$(`.top nav a[href*="${sl}/"]`);return a?a.getAttribute('href'):`../${sl}/`};
      actions=brs.map(b=>`<a class="btn ${b.menu?'lamp':'line'}" href="${esc(link(b.slug))}" data-slug="${b.slug}">${esc(b.name)}</a>`).join('');
    }
    res.innerHTML=`<p class="k">Вам подойдёт</p><h3>${esc(names.join(' + '))}</h3><p class="q-dur">${mins} минут${card?`, ${esc(card.dataset.price)}`:""}</p><ul class="q-why">${pick.map(k=>`<li><b>${esc(CV.t[k].n)}</b><span>${esc(CV.t[k].s)}</span></li>`).join('')}</ul>${slug?'':'<p class="q-top" style="margin:0 0 10px">Выберите филиал, и мы подставим этот массаж в запись:</p>'}${modal?`${actions}<button type="button" class="q-again">Пройти тест заново</button>`:`<div class="row">${actions}<button type="button" class="btn line q-again">Пройти заново</button></div>`}`;
    show(res);
    const u=res.querySelector('.q-use');if(u)u.addEventListener('click',()=>cardApi[mins](pick));
    res.querySelectorAll('a[data-slug]').forEach(a=>a.addEventListener('click',()=>{try{sessionStorage.setItem('cv_pick',JSON.stringify({mins,ids:pick}))}catch(_){}}));
    res.querySelector('.q-again').addEventListener('click',()=>{step=0;ans=[];show(run);ask()});
    const qo=res.querySelector('.q-online');if(qo)qo.addEventListener('click',()=>{const c=$(`.sess[data-mins="${mins}"]`);cardApi[mins](pick,true);closeQuiz();c._online()});
    const sf=res.querySelector('.q-self');if(sf)sf.addEventListener('click',()=>{closeQuiz();const t=$('#sess');if(t)t.scrollIntoView({behavior:reduce?'auto':'smooth'})});
    if(modal){const box=qz.closest('.qm-in');if(box)box.scrollTop=0}else qz.scrollIntoView({behavior:reduce?'auto':'smooth',block:'start'});
  };
  qz._start=()=>{step=0;ans=[];show(run);ask()};
  qz.querySelector('.q-start').addEventListener('click',()=>{show(run);ask()});
});

/* подарочный сертификат: 3 шага, живое превью, отправка */
const cm=$('.cmodal'),CD=(()=>{try{return JSON.parse($('#certdata').textContent)}catch(_){return null}})();
if(cm&&CD){
  const f=cm.querySelector('.c-form'),steps=[...f.querySelectorAll('.c-step')],marks=[...cm.querySelectorAll('.c-steps li')];
  const next=f.querySelector('.c-next'),back=f.querySelector('.c-back'),pay=f.querySelector('.c-pay'),err=f.querySelector('.c-err'),tot=f.querySelector('.c-total b');
  const amt=f.querySelector('#c-amount'),chipsBox=f.querySelector('.c-chips'),plist=f.querySelector('.c-plist'),cnt=f.querySelector('.stepper b');
  const to=f.querySelector('#c-to'),msg=f.querySelector('#c-msg'),left=f.querySelector('.c-left'),tech=f.querySelector('#c-tech'),techBox=f.querySelector('.c-tech'),termsBox=f.querySelector('.c-terms');
  const nm=f.querySelector('#c-name'),ph=f.querySelector('#c-phone'),agree=f.querySelector('[data-consent="cert"]');
  const P={val:cm.querySelector('.cp-val'),to:cm.querySelector('.cp-to'),msg:cm.querySelector('.cp-msg'),term:cm.querySelector('.cp-term'),bg:cm.querySelector('.cp-bg'),num:cm.querySelector('.cp-num')};
  const rub=n=>n.toLocaleString('ru-RU').replace(/\u00a0/g,' ')+' ₽';
  const plural=(n,a,b,c)=>{const m=n%10,h=n%100;return m===1&&h!==11?a:m>=2&&m<=4&&(h<12||h>14)?b:c};
  let step=0,mode='sum',proc=CD.procs.find(p=>p.id==='m50')||CD.procs[0],count=1,term=CD.term;
  P.bg.style.backgroundImage=`url("${CD.tpl||CD.cover}")`;
  const today=new Date(),yy=String(today.getFullYear()).slice(-2),dd=d=>d.toLocaleDateString('ru-RU');
  P.num.textContent=CD.tpl?`Номер сертификата: ${CD.letter}-${yy}-…`:'Номер присвоим после оплаты';
  /* шрифт подгоняется под плашку шаблона: уменьшаем, пока текст не влезет */
  const fit=(el,max,min)=>{const box=el.parentElement;if(!CD.tpl||!box.clientWidth)return;let v=max;el.style.fontSize=v+'cqw';while(v>min&&(box.scrollHeight>box.clientHeight+1||el.scrollWidth>el.clientWidth+1)){v-=.2;el.style.fontSize=v+'cqw'}};
  const termTxt=m=>m?`${m} ${plural(m,'месяц','месяца','месяцев')}`:'без срока';
  termsBox.innerHTML=CD.terms.map(m=>`<button type="button" class="chip" aria-pressed="false" data-m="${m}">${m?termTxt(m):'Без срока'}${m===CD.term?' (советуем)':''}</button>`).join('');
  const until=()=>{if(!term)return `с ${dd(today)}, бессрочно`;const d=new Date(today);d.setMonth(d.getMonth()+term);return `с ${dd(today)} до ${dd(d)}`};
  const fillTech=()=>{techBox.hidden=!proc.techs.length;tech.innerHTML='<option value="">Любой массаж на выбор</option>'+proc.techs.map(t=>`<option value="${t.id}">${t.n}</option>`).join('')};
  const techName=()=>{const t=proc.techs.find(x=>x.id===tech.value);return t?t.n:''};
  const procLabel=()=>{const tn=techName();const base=proc.mins?(tn?`${tn.replace(/^Массаж /,'массаж ').toLowerCase()} ${proc.mins} минут`:proc.name.toLowerCase()):proc.name;return base.charAt(0).toUpperCase()+base.slice(1)};
  chipsBox.innerHTML=CD.chips.map(c=>`<button type="button" class="chip" aria-pressed="false" data-v="${c}">${rub(c)}</button>`).join('');
  plist.innerHTML=CD.procs.map((p,i)=>`<button type="button" aria-pressed="${p===proc}" data-i="${i}">${p.name}<span>${rub(p.price)}</span></button>`).join('');
  fillTech();
  const total=()=>mode==='sum'?(+amt.value||0):proc.price*count;
  const what=()=>mode==='sum'?rub(+amt.value||0):(count>1?`${count} × `:'')+procLabel();
  const render=()=>{
    const t=total();tot.textContent=rub(t);
    P.val.textContent=mode==='sum'?rub(+amt.value||0):(count>1?`${count} × `:'')+procLabel().toLowerCase().replace(/^spa/,'SPA').replace('baby face','Baby face');
    P.term.textContent=(CD.tpl?'Действителен ':'')+until();
    termsBox.querySelectorAll('.chip').forEach(c=>c.setAttribute('aria-pressed',String(+c.dataset.m===term)));
    if(!CD.tpl)P.val.style.fontSize=mode==='sum'?'':'clamp(18px,4.6vw,24px)';
    P.to.textContent=to.value.trim()||(CD.tpl?'Имя получателя':'');P.to.classList.toggle('ph',!to.value.trim());
    P.msg.textContent=msg.value.trim();P.msg.hidden=!msg.value.trim();
    fit(P.val,mode==='sum'?7.4:5,2.4);fit(P.term,2.5,1.6);fit(P.to,P.msg.hidden?6.2:4.6,2.6);
    left.textContent=140-msg.value.length;
    chipsBox.querySelectorAll('.chip').forEach(c=>c.setAttribute('aria-pressed',String(+c.dataset.v===+amt.value)));
    cnt.textContent=count;
    f.querySelector('.st-m').disabled=count<=1;f.querySelector('.st-p').disabled=count>=CD.maxCount;
  };
  const show=i=>{
    step=i;steps.forEach((s,k)=>s.hidden=k!==i);
    marks.forEach((m,k)=>{m.classList.toggle('on',k===i);m.classList.toggle('done',k<i)});
    back.hidden=i===0;next.hidden=i===2;pay.hidden=i!==2;err.textContent='';
    const box=cm.querySelector('.qm-in');if(box)box.scrollTop=0;
  };
  const bad=(el,t)=>{el.classList.add('bad');err.textContent=t;el.focus();return false};
  const check=i=>{
    f.querySelectorAll('.bad').forEach(x=>x.classList.remove('bad'));
    if(i===0&&mode==='sum'){const v=+amt.value;if(!v||v<CD.min)return bad(amt,`Минимальная сумма ${rub(CD.min)}`);if(v>CD.max)return bad(amt,`Максимальная сумма ${rub(CD.max)}`)}
    if(i===2){
      if(nm.value.trim().length<2)return bad(nm,'Напишите ваше имя');
      if(ph.value.replace(/\D/g,'').length<10)return bad(ph,'Проверьте номер телефона');
      if(!agree.checked){err.textContent='Нужно согласие на обработку персональных данных';return false}
    }
    return true;
  };
  f.querySelectorAll('.c-mode button').forEach(b=>b.addEventListener('click',()=>{
    mode=b.dataset.m;f.querySelectorAll('.c-mode button').forEach(x=>x.setAttribute('aria-selected',String(x===b)));
    f.querySelector('.c-sum').hidden=mode!=='sum';f.querySelector('.c-proc').hidden=mode!=='proc';err.textContent='';render();
  }));
  chipsBox.addEventListener('click',e=>{const c=e.target.closest('.chip');if(c){amt.value=c.dataset.v;amt.classList.remove('bad');err.textContent='';render()}});
  plist.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;proc=CD.procs[+b.dataset.i];plist.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));fillTech();render()});
  tech.addEventListener('change',render);
  termsBox.addEventListener('click',e=>{const c=e.target.closest('.chip');if(c){term=+c.dataset.m;render()}});
  f.querySelector('.st-m').addEventListener('click',()=>{if(count>1){count--;render()}});
  f.querySelector('.st-p').addEventListener('click',()=>{if(count<CD.maxCount){count++;render()}});
  [amt,to,msg].forEach(x=>x.addEventListener('input',render));
  next.addEventListener('click',()=>{if(check(step)){show(step+1);goal(`cert_step${step+1}`)}});
  back.addEventListener('click',()=>show(step-1));
  f.addEventListener('submit',e=>{
    e.preventDefault();if(!check(2))return;goal('cert_order',{mode,amount:total()});
    const order={branch:CD.branch,mode,amount:total(),what:what(),term:until(),to:to.value.trim(),msg:msg.value.trim(),name:nm.value.trim(),phone:ph.value.trim()};
    if(CD.pay){/* сюда подключится сервер оплаты: POST заказа, ответ с ссылкой на оплату */return}
    const t=`Здравствуйте! Хочу купить подарочный сертификат в филиале ${order.branch}: ${order.what}${mode==='proc'?` (${rub(order.amount)})`:''}, срок действия: ${order.term}.`+
      (order.to?` Получатель: ${order.to}.`:'')+(order.msg?` Пожелание: «${order.msg}».`:'')+` Меня зовут ${order.name}, телефон: ${order.phone}.`
    msgr(t);
    err.textContent='';f.querySelector('.c-small').textContent='Отправьте сообщение администратору. Он пришлёт ссылку на оплату и готовый сертификат.';
  });
  const open=()=>{lastC=document.activeElement;cm.hidden=false;html.classList.add('modal');show(0);render()};
  let lastC=null;
  const close=()=>{cm.hidden=true;html.classList.remove('modal');if(lastC)lastC.focus({preventScroll:true})};
  $$('.c-open').forEach(b=>b.addEventListener('click',open));
  cm.querySelector('.qm-x').addEventListener('click',close);
  cm.addEventListener('click',e=>{if(e.target===cm)close()});
  addEventListener('keydown',e=>{if(e.key==='Escape'&&!cm.hidden)close()});
  render();
}

/* сеанс 100 минут: собираем из техник, цена не меняется */
const cards=$$('.tcard'),mix=$('#mix');
if(cards.length&&mix){
  const MAX=3,bar=mix.querySelector('.bar'),what=mix.querySelector('.what'),sub=mix.querySelector('.sub');
  const base=sub.textContent;
  const render=()=>{
    const on=cards.filter(c=>c.getAttribute('aria-pressed')==='true');
    bar.innerHTML=on.map(()=>'<i></i>').join('');
    what.textContent=on.length?on.map(c=>c.dataset.name).join(' + '):'Нажмите на техники выше';
    sub.textContent=on.length>1?'Мастер распределит время между техниками. Цена та же.':base;
  };
  cards.forEach(c=>c.addEventListener('click',()=>{
    const was=c.getAttribute('aria-pressed')==='true';
    if(!was&&cards.filter(x=>x.getAttribute('aria-pressed')==='true').length>=MAX){sub.textContent='В один сеанс помещается до трёх техник — снимите одну, чтобы добавить другую.';return}
    c.setAttribute('aria-pressed',String(!was));render();
  }));
  render();
}
}

const goalG=(n,p)=>{try{if(window.METRIKA_ID&&window.ym)ym(window.METRIKA_ID,'reachGoal',n,p)}catch(_){}};
/* новогодняя акция: на странице филиала через 6 секунд мягкая плашка «Подарок каждому гостю» (только если в data.json promo.live, один раз за визит) */
(()=>{
  const m=location.pathname.match(/\/(reutov|lyubertsy|nekrasovka)\/$/);
  if(!m||!window.CV_PROMO)return;
  try{if(sessionStorage.getItem('cv_pr_x'))return}catch(_){}
  const show=()=>{
    if(document.querySelector('.cookie')||document.querySelector('.wh-card'))return setTimeout(show,4000);
    const c=document.createElement('div');c.className='wh-card';c.setAttribute('role','dialog');c.setAttribute('aria-label','Новогодний подарок');
    c.innerHTML=`<button type="button" class="wh-x" aria-label="Закрыть"></button><p class="wh-ck">Новогодний подарок</p><p>${window.CV_PROMO}</p><a class="btn lamp sm" href="../novyy-god/">Подробнее</a>`;
    document.body.appendChild(c);
    const close=()=>{c.remove();try{sessionStorage.setItem('cv_pr_x','1')}catch(_){}};
    c.querySelector('.wh-x').onclick=close;
    c.querySelector('a').addEventListener('click',()=>{goalG('promo_card');close()});
  };
  setTimeout(show,6000);
})();

/* медитации на страницах подарков: одна кнопка включает и ставит на паузу, второй трек выключает первый */
(()=>{
  const a=document.querySelector('.md-audio');if(!a)return;
  const f=new URLSearchParams(location.search).get('f');
  if(f)goalG('gift_qr',{branch:f,gift:location.pathname});
  let cur=null;
  document.querySelectorAll('.md-play[data-src]').forEach(b=>b.addEventListener('click',()=>{
    if(cur===b){if(a.paused)a.play();else a.pause();return}
    if(cur)cur.classList.remove('on');
    cur=b;a.src=b.dataset.src;a.hidden=false;a.play().catch(()=>{});
  }));
  a.addEventListener('play',()=>cur&&cur.classList.add('on'));
  a.addEventListener('pause',()=>cur&&cur.classList.remove('on'));
  const m=new URLSearchParams(location.search).get('m');  /* из конкурса: подсветить подобранную медитацию */
  const mb=m&&document.querySelector(`.md-play[data-goal="med_${m}"]`);
  if(mb){mb.classList.add('pick');setTimeout(()=>mb.scrollIntoView({behavior:'smooth',block:'center'}),600)}
})();

/* зима (1 декабря – 14 января): падающий снег, сугробы на рамках карточек и разделителях, гирлянда под шапкой.
   При «уменьшить движение» снег не падает и лампочки не мигают, сугробы сразу на месте. */
(()=>{
  const html=document.documentElement,$$=q=>[...document.querySelectorAll(q)];
  const d=new Date(),m=d.getMonth(),day=d.getDate();
  if(!((m===11)||(m===0&&day<=14)))return;
  const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  html.classList.add('snowy');if(still)html.classList.add('snow-still');
  const skip=el=>el.closest('.qmodal,.msm,.loader,.cookie,.top');
  // сугроб: SVG с неровным верхом, тонкие края, высота растёт (scaleY)
  const NS0='http://www.w3.org/2000/svg';
  const drift=(w,h)=>{
    let seed=w*7+h;const rnd=()=>(seed=(seed*9301+49297)%233280)/233280;
    const n=Math.max(4,Math.round(w/38)),pts=[];
    for(let k=0;k<=n;k++){const x=w*k/n,edge=Math.min(1,Math.min(k,n-k)/1.6);pts.push([x,h-(h*(.45+.55*rnd()))*edge])}
    let d=`M0 ${h} L${pts[0][0]} ${pts[0][1]}`;
    for(let k=1;k<pts.length;k++){const [x0,y0]=pts[k-1],[x1,y1]=pts[k],mx=(x0+x1)/2;d+=` C${mx} ${y0} ${mx} ${y1} ${x1} ${y1}`}
    return d+` L${w} ${h} Z`;
  };
  const caps=[];
  const cap=(el,kind,i)=>{
    if(skip(el)||el.querySelector(':scope>.snf')||el.offsetWidth<60)return;
    if(getComputedStyle(el).position==='static')el.style.position='relative';
    const s=document.createElement('span');s.className='snf '+kind;s.setAttribute('aria-hidden','true');
    s.style.setProperty('--sd',(i%5)*.35+'s');el.prepend(s);caps.push(s);
  };
  const shape=()=>caps.forEach(s=>{const w=Math.round(s.offsetWidth),h=s.classList.contains('line')?7:10;if(!w||s._w===w)return;s._w=w;
    s.innerHTML=`<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><path d="${drift(w,h)}"/></svg>`});
  // рамки карточек сеансов, SPA, FAQ и т. п.: сугроб на верхнем крае
  $$('.sess,.spp-c,.spa,.faq-i,.spa-promo,.pass,.vo-anon,.wh-form').forEach((el,i)=>cap(el,'frame',i));
  // разделители: линии между строками и в карточках филиалов
  $$('.bcard .foot,.plist li,.svc li,.pass li,.combos li,footer .legal,.vo-rank').forEach((el,i)=>cap(el,'line',i));
  shape();addEventListener('resize',shape);
  // гирлянда под шапкой
  const g=document.createElement('div');g.className='garland';g.setAttribute('aria-hidden','true');document.body.appendChild(g);
  const ldr=document.querySelector('.loader');const onLoader=()=>ldr&&getComputedStyle(ldr).display!=='none'&&getComputedStyle(ldr).visibility!=='hidden'&&+getComputedStyle(ldr).opacity>0;
  const lw=()=>{const on=onLoader();html.classList.toggle('w-loader',on);if(on)setTimeout(lw,400)};lw();
  const NS='http://www.w3.org/2000/svg',COL=['#ffd88a','#f0c070','#fff1c9','#ffb86b'];
  const hang=()=>{
    const W=innerWidth,seg=W<600?W/2:Math.max(220,W/Math.round(W/300)),sag=W<600?20:26,top=6;
    let p=`M0 ${top}`,bulbs=[];
    for(let x=0;x<W-1;x+=seg){
      const x2=Math.min(W,x+seg);p+=` Q${(x+x2)/2} ${top+sag*2} ${x2} ${top}`;
      const n=Math.max(3,Math.round((x2-x)/46));
      for(let k=1;k<n;k++){const t=k/n,y=(1-t)*(1-t)*top+2*(1-t)*t*(top+sag*2)+t*t*top;bulbs.push([x+(x2-x)*t,y])}
    }
    g.innerHTML='';
    const svg=document.createElementNS(NS,'svg');svg.setAttribute('width',W);svg.setAttribute('height',top+sag+40);
    const w=document.createElementNS(NS,'path');w.setAttribute('d',p);w.setAttribute('class','g-wire');svg.appendChild(w);
    bulbs.forEach(([x,y],i)=>{
      const b=document.createElementNS(NS,'g');b.setAttribute('class','g-b');b.setAttribute('transform',`translate(${x.toFixed(1)} ${y.toFixed(1)})`);
      b.style.setProperty('--c',COL[i%4]);b.style.setProperty('--gd',(i*0.37%2.4).toFixed(2)+'s');
      b.innerHTML='<rect class="g-cap" x="-2.2" y="1" width="4.4" height="4" rx="1"/><ellipse class="g-glow" cx="0" cy="11" rx="9" ry="11"/><ellipse class="g-bulb" cx="0" cy="10.5" rx="4" ry="6"/>';
      svg.appendChild(b)});
    g.appendChild(svg);
  };
  hang();let rt;addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(hang,200)});
  if(still)return;
  const cv=document.createElement('canvas');cv.className='snowfall';cv.setAttribute('aria-hidden','true');document.body.appendChild(cv);
  const cx=cv.getContext('2d');let W=0,H=0,R=1,F=[];
  const mk=y=>({x:Math.random()*W,y:y??Math.random()*H,r:.7+Math.random()*1.9,v:.25+Math.random()*.75,a:.45+Math.random()*.45,p:Math.random()*6.28,s:.4+Math.random()*.8});
  const size=()=>{R=Math.min(devicePixelRatio||1,2);W=innerWidth;H=innerHeight;cv.width=W*R;cv.height=H*R;
    const n=Math.min(80,Math.round(W*H/11000));while(F.length<n)F.push(mk());F.length=n};
  size();addEventListener('resize',size);
  let t=0,raf=0;
  const draw=()=>{t+=.016;cx.setTransform(R,0,0,R,0,0);cx.clearRect(0,0,W,H);cx.fillStyle='#fff';
    for(const f of F){f.y+=f.v;f.x+=Math.sin(t*f.s+f.p)*.35;if(f.y>H+4)Object.assign(f,mk(-4));if(f.x<-4)f.x=W+4;if(f.x>W+4)f.x=-4;
      cx.globalAlpha=f.a;cx.beginPath();cx.arc(f.x,f.y,f.r,0,6.283);cx.fill()}
    raf=requestAnimationFrame(draw)};
  draw();
  document.addEventListener('visibilitychange',()=>{cancelAnimationFrame(raf);if(!document.hidden)draw()});
})();
