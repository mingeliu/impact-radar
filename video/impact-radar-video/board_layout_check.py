"""逐畫面量版面：內容不得超出安全區、不得壓到章節籤／結論條／字幕帶，文字不得橫向溢出。用法: layout_check.py index.html"""
import sys, os, re, json, html, subprocess
sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video')); import pipeline as P
f = os.path.abspath(sys.argv[1])
js = '''<script>window.addEventListener('load',()=>{setTimeout(()=>{const tl=window.__timelines.root,out=[];
const box=e=>e.getBoundingClientRect();const chips=box(document.querySelector('#chips')).bottom,sub=box(document.querySelector('.sub')).top,strip=document.querySelector('#strip');
for(const s of document.querySelectorAll('.beat')){const t0=+s.dataset.start,d=+s.dataset.duration;tl.seek(t0+d-0.2);
 const bi=s.querySelector('.bi'),all=[...bi.querySelectorAll('*')].filter(e=>box(e).width>0);const top=Math.min(...all.map(e=>box(e).top)),bot=Math.max(...all.map(e=>box(e).bottom));
 const vis=+getComputedStyle(strip).opacity>0.5,limit=vis?box(strip).bottom:chips;const bad=[];
 if(top<limit-1)bad.push('壓到上方 '+Math.round(limit-top)+'px');if(bot>sub+1)bad.push('壓到字幕帶 '+Math.round(bot-sub)+'px');
 for(const e of all){const r=box(e);if(r.right>942||r.left<58){bad.push('超出左右 '+e.innerText.slice(0,10));break;}}
 for(const e of bi.querySelectorAll('.hk1,.hk2,.stk,.rr,.nkw,.kwbig,.cta,.col')){if(e.scrollWidth>e.clientWidth+2){bad.push('文字溢出 '+e.innerText.slice(0,10));break;}}
 out.push({id:s.id,cls:s.className.replace(/beat | clip/g,''),bad});}
const p=document.createElement('pre');p.id='res';p.textContent=JSON.stringify(out);document.body.appendChild(p);},800)});</script>'''
h = open(f, encoding='utf-8').read(); tmp = f + '.layout.html'; open(tmp, 'w', encoding='utf-8').write(h.replace('</body>', js + '</body>'))
r = subprocess.run([P.CFG['hf_chromium'], '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files', '--window-size=1080,1920', '--virtual-time-budget=4000', '--dump-dom', 'file://' + tmp], capture_output=True, text=True, timeout=120)
res = json.loads(html.unescape(re.search(r'<pre id="res">(.*?)</pre>', r.stdout, re.S).group(1)))
bad = [x for x in res if x['bad']]
print(f'畫面 {len(res)} 個，有問題 {len(bad)} 個', *[f"\n  {x['id']} {x['cls']}: {'、'.join(x['bad'])}" for x in bad], sep='')
