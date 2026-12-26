#!/usr/bin/env python3
"""通用手機可讀性掃描：列出 composition 內所有「有文字」元素的字級（畫布 px→手機 px），依字級由小到大。用法: phone_scan.py index.html [畫布寬=1080] [手機寬=390] [門檻=16]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 4))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, re, json, html, subprocess, os
sys.path.insert(0, '/home/ccagent/work/impact-radar-video'); import pipeline as P
f = os.path.abspath(sys.argv[1]); W = int(sys.argv[2]) if len(sys.argv) > 2 else 1080; PH = int(sys.argv[3]) if len(sys.argv) > 3 else 390; TH = float(sys.argv[4]) if len(sys.argv) > 4 else 16
h = open(f).read()
js = '''<script>window.addEventListener('load',()=>{setTimeout(()=>{try{window.__timelines.root.progress(1)}catch(e){}const R=[];document.querySelectorAll('body *').forEach(e=>{const t=[...e.childNodes].filter(n=>n.nodeType==3).map(n=>n.textContent.trim()).join('');if(!t)return;const r=e.getBoundingClientRect();R.push({fs:parseFloat(getComputedStyle(e).fontSize),t:t.slice(0,16),cls:(e.className&&e.className.baseVal===undefined?e.className:'')||e.tagName,x0:r.left,x1:r.right,y0:r.top,y1:r.bottom});});
const p=document.createElement('pre');p.id='res';p.textContent=JSON.stringify(R);document.body.appendChild(p);},800)});</script>'''
out = f + '.scan.html'; open(out, 'w').write(h.replace('</body>', js + '</body>'))
r = subprocess.run([P.CFG['hf_chromium'], '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files', f'--window-size={W},{1920 if W == 1080 else 1080}', '--virtual-time-budget=3000', '--dump-dom', 'file://' + out], capture_output=True, text=True, timeout=90)
R = json.loads(html.unescape(re.search(r'<pre id="res">(.*?)</pre>', r.stdout, re.S).group(1))); sc = PH / W
seen = {}
for e in R: seen.setdefault((e['cls'], round(e['fs'])), e)
rows = sorted(seen.values(), key=lambda e: e['fs'])
bad = 0
for e in rows:
    m = e['fs'] * sc; ok = m >= TH; bad += (not ok)
    print(f"{'OK  ' if ok else '不足'} 畫布{e['fs']:5.0f}px→手機{m:5.1f}px  [{str(e['cls'])[:18]}] {e['t']}")
print('不足', bad, '/', len(rows), '（門檻', TH, 'px）')
