const W=1080,clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),P=(t,t0,d)=>clamp((t-t0)/d);
const ob=x=>{const c1=1.9,c3=c1+1;return 1+c3*Math.pow(x-1,3)+c1*Math.pow(x-1,2)};
const pr=s=>s.split(',').map(Number);
const scenes=[...document.querySelectorAll('.scene')].map(e=>({el:e,t0:+e.dataset.t0,t1:+e.dataset.t1,
  anim:[...e.querySelectorAll('[data-a]')],hl:[...e.querySelectorAll('[data-hl]')],tick:[...e.querySelectorAll('[data-tick]')],
  strap:[...e.querySelectorAll('[data-strap]')],grow:[...e.querySelectorAll('[data-grow]')]}));
const band=document.getElementById('wipeband'),prog=document.getElementById('progbar'),BW=103,WB=0.15;
function upd(s,t){
  s.hl.forEach(e=>{const [a,b]=pr(e.dataset.hl);e.classList.toggle('on',t>=a&&t<b)});
  s.anim.forEach(e=>{const ta=+e.dataset.t,k=e.dataset.a,p=ob(P(t,ta,.45)),o=clamp(p*2.5),dim=e.dataset.dim?(.4+.6*(e.classList.contains('on')?1:0)):1;
    let tr='';if(k==='up')tr=`translateY(${(1-p)*140}px)`;else if(k==='left')tr=`translateX(${(1-p)*-140}px)`;else if(k==='pop')tr=`scale(${.7+.3*p})`;
    e.style.transform=tr;e.style.opacity=o*dim});
  s.tick.forEach(e=>{const p=ob(P(t,+e.dataset.tick,.35));e.style.transform=`scale(${p})`;e.style.opacity=clamp(p*3)});
  s.grow.forEach(e=>{const [a,b,h]=pr(e.dataset.grow);e.style.height=(h*P(t,a,b-a))+'px'});
  s.strap.forEach(e=>{const [a,b]=pr(e.dataset.strap),first=+e.dataset.first,last=+e.dataset.last;
    const inP=first?1:ob(P(t,a,.35)),outP=last?0:P(t,b-.01,.3),vis=t>=a-.001&&(last||t<b+.3);
    e.style.display=vis?'block':'none';e.style.transform=`translateY(${(1-inP)*120-outP*120}px)`;e.style.opacity=clamp(inP*3)*(1-outP)});
}
window.render=t=>{
  const TT=clamp(t,0,TOTAL);let bx=null,wi=-1;
  WIPES.forEach((T,i)=>{if(TT>T-WB&&TT<T+WB){wi=i;bx=-BW+(W+2*BW)*((TT-(T-WB))/(2*WB))}});
  scenes.forEach(s=>{let vis=false,clip='none';
    if(bx==null)vis=TT>=s.t0&&TT<s.t1;
    else{const T=WIPES[wi];
      if(Math.abs(s.t1-T)<1e-6){vis=true;clip=`inset(0 0 0 ${clamp(bx+BW,0,W)}px)`}
      else if(Math.abs(s.t0-T)<1e-6){vis=true;clip=`inset(0 ${clamp(W-bx,0,W)}px 0 0)`}}
    s.el.style.display=vis?'block':'none';s.el.style.clipPath=clip;s.el.style.zIndex=(wi>=0&&Math.abs(s.t0-WIPES[wi])<1e-6)?2:1;
    if(vis)upd(s,Math.max(TT,s.t0));});
  band.style.display=bx==null?'none':'block';if(bx!=null)band.style.left=bx+'px';
  prog.style.width=(W*TT/TOTAL)+'px';
};
render(0);
const tl=gsap.timeline({paused:true}),px={t:0};
tl.to(px,{t:TOTAL,duration:TOTAL,ease:'none',modifiers:{t:v=>{render(parseFloat(v));return v}}},0);
window.__timelines=window.__timelines||{};window.__timelines["root"]=tl;
