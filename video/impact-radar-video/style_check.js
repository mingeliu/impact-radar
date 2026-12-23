// DOM 版面檢查：node style_check.js index.html [snapDir]。每個場景末與第 0 格檢查文字是否超出畫面／所屬卡片、卡片內文字是否相疊、卡片是否壓到字幕條。
const path=require('path'),fs=require('fs');
const puppeteer=require(process.env.HOME+'/work/impact-radar-video-hyperframes/node_modules/puppeteer-core');
(async()=>{
  const [html,snap]=process.argv.slice(2);
  const b=await puppeteer.launch({executablePath:process.env.HOME+'/hf-home/pw/chromium-1260/chrome-linux-arm64/chrome',args:['--no-sandbox','--allow-file-access-from-files']});
  const p=await b.newPage();await p.setViewport({width:1080,height:1920});
  await p.goto('file://'+path.resolve(html),{waitUntil:'load'});await p.evaluate(()=>document.fonts.ready);
  const times=await p.evaluate(()=>[0].concat([...document.querySelectorAll('.scene')].map(s=>Math.min(+s.dataset.t1,TOTAL)-0.2)));
  let bad=[],i=0;
  for(const t of times){
    await p.evaluate(t=>window.render(t),t);
    if(snap){fs.mkdirSync(snap,{recursive:true});await p.screenshot({path:`${snap}/${String(i).padStart(2,'0')}.png`})}
    const r=await p.evaluate(()=>{
      const out=[],vis=e=>{for(;e;e=e.parentElement){const s=getComputedStyle(e);if(s.display==='none'||+s.opacity<.05)return false}return true};
      const ink=e=>{const g=document.createRange();g.selectNodeContents(e);return g.getBoundingClientRect()};
      const els=[...document.querySelectorAll('.tx,.mono,#st-head div')].filter(e=>vis(e)&&e.textContent.trim()&&!e.querySelector('div'));
      for(const e of els){const r=ink(e),tag=e.textContent.slice(0,14);
        if(r.left<-1||r.right>1081||r.top<-1||r.bottom>1921)out.push('出畫面 '+tag);
        const c=e.closest('.card,.row,.strap');
        if(c){const q=c.getBoundingClientRect();if(r.right>q.right+2||r.left<q.left-108||r.top<q.top-6||r.bottom>q.bottom+6)out.push('超出卡片 '+tag+' '+Math.round(r.right-q.right)+'/'+Math.round(r.bottom-q.bottom))}}
      for(const c of [...document.querySelectorAll('.card')].filter(vis)){const t=[...c.querySelectorAll('.tx,.mono')].map(ink);
        for(let a=0;a<t.length;a++)for(let z=a+1;z<t.length;z++){const x=Math.min(t[a].right,t[z].right)-Math.max(t[a].left,t[z].left),y=Math.min(t[a].bottom,t[z].bottom)-Math.max(t[a].top,t[z].top);if(x>6&&y>14)out.push('卡內文字相疊 '+c.textContent.slice(0,14))}
        const s=[...document.querySelectorAll('.strap')].find(vis);if(s&&c.getBoundingClientRect().bottom>s.getBoundingClientRect().top-50)out.push('卡片壓字幕區 '+c.textContent.slice(0,14))}
      return out});
    r.forEach(m=>bad.push(`t=${t.toFixed(1)} ${m}`));i++;
  }
  console.log(JSON.stringify({scenes:times.length,problems:bad}));await b.close();
})();
