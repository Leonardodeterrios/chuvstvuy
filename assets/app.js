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

/* цели Метрики: клики по записи, телефону, мессенджерам */
document.addEventListener('click',e=>{
  const a=e.target.closest('[data-goal]');
  if(a&&window.ym&&window.METRIKA_ID) try{ym(window.METRIKA_ID,'reachGoal',a.dataset.goal)}catch(_){}
});

/* шапка темнеет после первого экрана */
const top=$('.top'),first=$('.hero,.bhero');
if(top){const f=()=>top.classList.toggle('solid',!first||scrollY>first.offsetHeight-80);addEventListener('scroll',f,{passive:true});f()}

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

/* сеансы 30 / 50 / 100 минут: выбор массажа и запись в WhatsApp с готовым текстом */
const waText=(href,txt)=>href.startsWith('https://wa.me/')?href.split('?')[0]+'?text='+encodeURIComponent(txt):href;
$$('.sess').forEach(card=>{
  const btn=card.querySelector('.pick-btn'),label=btn.querySelector('span'),chips=[...card.querySelectorAll('.chip')],go=card.querySelector('.s-go'),hint=card.querySelector('.s-hint');
  const max=+card.dataset.max,base=hint.textContent,{branch,dur,price}=card.dataset;
  const on=()=>chips.filter(c=>c.getAttribute('aria-pressed')==='true').map(c=>c.textContent);
  const render=()=>{
    const s=on();
    label.textContent=s.length?s.join(' + '):'Выберите массаж';btn.classList.toggle('on',s.length>0);
    go.href=waText(go.href,`Здравствуйте! Хочу записаться в филиал ${branch}: ${dur}${s.length?', '+s.join(', '):''} (${price}).`);
  };
  btn.addEventListener('click',()=>{
    const open=!card.classList.contains('open');
    $$('.sess.open').forEach(o=>{if(o!==card){o.classList.remove('open');o.querySelector('.pick-btn').setAttribute('aria-expanded','false')}});
    card.classList.toggle('open',open);btn.setAttribute('aria-expanded',String(open));
  });
  chips.forEach(c=>c.addEventListener('click',()=>{
    const was=c.getAttribute('aria-pressed')==='true';
    if(!was&&on().length>=max){hint.textContent=`В этот сеанс помещается до ${max} видов: снимите один, чтобы выбрать другой.`;c.classList.remove('no');void c.offsetWidth;c.classList.add('no');return}
    hint.textContent=base;c.setAttribute('aria-pressed',String(!was));render();
  }));
  render();
});
$$('.spa [data-text]').forEach(a=>{const b=$('.sess');a.href=waText(a.href,`Здравствуйте! Хочу записаться в филиал ${b?b.dataset.branch:''}: ${a.dataset.text}.`)});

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
