{
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];

/* живая вода на экране загрузки: картинка течёт, преломляется, блики как свет сквозь воду, рябь от касания */
function water(box){
  if(!box)return;
  const im=box.querySelector('img');
  const show=()=>im.classList.add('ok');
  if(im.complete&&im.naturalWidth)show();else im.addEventListener('load',show,{once:true});
  if(reduce)return;
  const cv=document.createElement('canvas');box.prepend(cv);
  const gl=cv.getContext('webgl',{antialias:false});if(!gl){cv.remove();return}
  const VS='attribute vec2 a;varying vec2 v;void main(){v=a*.5+.5;gl_Position=vec4(a,0.,1.);}';
  const FS=`precision mediump float;varying vec2 v;uniform sampler2D tx;uniform vec2 res,img,m,f;uniform float t,p;
float h(vec2 q){return fract(sin(dot(q,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 q){vec2 i=floor(q),f=fract(q);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1.,0.)),f.x),mix(h(i+vec2(0.,1.)),h(i+1.),f.x),f.y);}
float fbm(vec2 q){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*n(q);q=q*2.03+vec2(1.7,9.2);a*=.5;}return s;}
void main(){
  vec2 uv=vec2(v.x,1.-v.y);float ra=res.x/res.y,ia=img.x/img.y;
  vec2 sc=ra>ia?vec2(1.,ia/ra):vec2(ra/ia,1.);
  float T=t*.07;
  vec2 q=uv*vec2(ra,1.)*2.4;
  vec2 w=vec2(fbm(q+vec2(T,-T*.6)),fbm(q+vec2(5.2,1.3)-T*.8));
  vec2 off=(w-.5)*.018;
  vec2 d=uv-m;d.x*=ra;float dl=length(d);
  float rip=sin(dl*38.-t*4.2)*exp(-dl*4.5)*p;
  off+=normalize(d+1e-4)*rip*.014;
  vec2 c=((uv-.5)*(.94+.02*sin(t*.13))+.5)*sc+(1.-sc)*f+vec2(sin(t*.045),cos(t*.037))*.008+off;
  vec3 col=vec3(texture2D(tx,c+off*.15).r,texture2D(tx,c).g,texture2D(tx,c-off*.15).b);
  float k=fbm(q*1.7+w*2.6+vec2(-T*1.6,T));
  float caus=pow(smoothstep(.5,.82,k),3.);
  col+=vec3(1.,.95,.85)*caus*.06+vec3(1.)*max(rip,0.)*.08;
  col*=.92+.14*fbm(q*.7-vec2(T*1.4,0.));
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
  const U=k=>gl.getUniformLocation(pr,k),u={res:U('res'),img:U('img'),m:U('m'),f:U('f'),t:U('t'),p:U('p')};
  const fx=+(box.dataset.fx||.5),fy=+(box.dataset.fy||.5);
  let ok=false,alive=true,mx=.5,my=.5,tx=.5,ty=.5,pw=0,tp=0;
  const load=()=>{try{gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,im);gl.uniform2f(u.img,im.naturalWidth,im.naturalHeight);ok=true;box.classList.add('gl');cv.classList.add('on')}catch(_){cv.remove();alive=false}};
  if(im.complete&&im.naturalWidth)load();else im.addEventListener('load',load,{once:true});
  const fit=()=>{const k=Math.min(devicePixelRatio||1,1);cv.width=Math.round(innerWidth*k);cv.height=Math.round(innerHeight*k);gl.viewport(0,0,cv.width,cv.height)};
  addEventListener('resize',fit);fit();
  const pos=e=>[e.clientX/innerWidth,e.clientY/innerHeight];
  ld.addEventListener('pointermove',e=>{[tx,ty]=pos(e);tp=.8});
  ld.addEventListener('pointerdown',e=>{[tx,ty]=pos(e);mx=tx;my=ty;pw=1.6;tp=0});
  const t0=performance.now();
  setTimeout(()=>{if(pw<.2){mx=tx=.5;my=ty=.42;pw=1.2}},600);
  const draw=()=>{
    if(!alive||!ld.isConnected)return;
    if(ok){
      mx+=(tx-mx)*.07;my+=(ty-my)*.07;pw+=(tp-pw)*.025;
      gl.uniform2f(u.res,cv.width,cv.height);gl.uniform2f(u.m,mx,my);gl.uniform2f(u.f,fx,fy);
      gl.uniform1f(u.t,(performance.now()-t0)/1000);gl.uniform1f(u.p,pw);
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
    bar.style.setProperty('--p',shown.toFixed(4));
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
  const U=n=>gl.getUniformLocation(pr,n),u={res:U('res'),img:U('img'),m:U('m'),f:U('f'),t:U('t'),p:U('p')};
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
