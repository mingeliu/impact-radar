#!/usr/bin/env python3
"""手機可讀性量測（2026-12-27）：以 headless Chrome 量 composition 內各文字元素的實際字級，換算成手機寬度（預設 390 css px）上的字級，對照門檻。
用法: phone_check.py index.html 畫布寬(1080|1920) [手機寬=390]   門檻：字幕>=22px、主標>=30px、數字>=48px、次要文字>=16px、頁尾聲明>=13px（皆為手機 css px）"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(2, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, re, json, html, subprocess
sys.path.insert(0, '/home/ccagent/work/impact-radar-video'); import pipeline as P
f, W = sys.argv[1], int(sys.argv[2]); PH = int(sys.argv[3]) if len(sys.argv) > 3 else 390; H = int(1920 if W == 1080 else 1080)
h = open(f).read()
js = '''<script>window.addEventListener('load',()=>{setTimeout(()=>{window.__timelines.root.progress(1);const R=[];const q=(s,k)=>document.querySelectorAll(s).forEach(e=>{const r=e.getBoundingClientRect();R.push({k,fs:parseFloat(getComputedStyle(e).fontSize),x0:r.left,x1:r.right,y0:r.top,y1:r.bottom,t:e.innerText.slice(0,14)});});
const S=%s;for(const k in S)q(S[k],k);const p=document.createElement('pre');p.id='res';p.textContent=JSON.stringify(R);document.body.appendChild(p);},800)});</script>'''
SEL = {'sub': '.sub p', 'headline': '.hk1,.hk2', 'number': '.n b', 'kw': '.kwbig', 'kwsub': '.kwsub', 'stock_name': '.stk .nm', 'stock_code': '.stk .cd', 'label': '.lt', 'strip': '#strip', 'top': '#top', 'foot': '#foot', 'when': '.when b,.when span', 'n_label': '.n span', 'outline': '.oi span', 'card_name': '.stk .nm', 'card_reason': '.rs'}
use = {k: v for k, v in SEL.items()}
out = f + '.chk.html'; open(out, 'w').write(h.replace('</body>', js % json.dumps(use) + '</body>'))
r = subprocess.run([P.CFG['hf_chromium'], '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files', f'--window-size={W},{H}', '--virtual-time-budget=3000', '--dump-dom', 'file://' + __import__('os').path.abspath(out)], capture_output=True, text=True, timeout=90)
R = json.loads(html.unescape(re.search(r'<pre id="res">(.*?)</pre>', r.stdout, re.S).group(1))); sc = PH / W
LAND = PH >= 800
if W == 1920:   # 16:9 長片：直式內嵌（390px）無法達到 22px（需 108px 字）；以 字幕>=14px（直式）／>=28px（橫式全螢幕）為目標，次要文字直式 >=8px／橫式 >=14px
    TH = {k: (14 if (k == 'sub' and not LAND) else 28 if k == 'sub' else 8 if not LAND else 14) for k in SEL}
else: TH = {'sub': 22, 'headline': 30, 'number': 48, 'kw': 30, 'kwsub': 16, 'stock_name': 22, 'stock_code': 16, 'label': 22, 'strip': 16, 'top': 14, 'foot': 13, 'when': 16, 'n_label': 16, 'outline': 14, 'card_name': 22, 'card_reason': 14}
agg = {}
for e in R: agg.setdefault(e['k'], []).append(e['fs'] * sc)
bad = 0
for k, v in agg.items():
    m = min(v); ok = m >= TH.get(k, 14); bad += (not ok)
    print(f"{k:12s} 畫布最小 {min(v) / sc:5.0f}px → 手機 {m:5.1f}px  門檻 {TH.get(k, 14):>3}  {'OK' if ok else '不足'}")
print('不足項', bad)
