#!/usr/bin/env python3
"""揭露行位置行為測試（2026-12-30）：直式三版型實際建置版面，用 headless Chrome 量 #foot 與字幕帶。只寫暫存目錄，不配音、不發布。
用法：python3 test_foot_pos.py [輸出目錄]（需本機 ~/work/impact-radar-video）；給輸出目錄時保留建置結果供抽幀。"""
import html, json, os, re, shutil, subprocess, sys, tempfile, wave

V = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [f'{V}/impact-radar-video', f'{V}/trend-video-sched', os.path.expanduser('~/work/impact-radar-video')]
sys.dont_write_bytecode = True
import redesign as RD, redesign_board as BD, redesign_trend as TR, pipeline as P

T = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='footpos-')
final = open(f'{V}/impact-radar-video/tests/sample_04_final.txt', encoding='utf-8').read()
lines = ['安碁資訊受惠，緯穎承壓。', '多家網站封鎖 AI 爬蟲流量。', '資安防護需求升溫。', '也就是說，伺服器出貨節奏恐放緩。', '受益股：安碁資訊、中華資安、精誠。', '受害股：緯穎、廣達、奇鋐。',
         '短期一週內，資安詢問度上升。', '一到三個月，訂單能見度波動。', '三個月以上，需求結構趨穩。', '以上僅供資訊參考，不構成投資建議。']

def wavs(d, n):
    os.makedirs(f'{d}/wav', exist_ok=True)
    for k in range(n):
        with wave.open(f'{d}/wav/{k:04d}.wav', 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * 32000)

def news(name, fn, *a):
    wd = f'{T}/{name}'; wavs(wd, len(lines)); open(f'{wd}/04_final.txt', 'w', encoding='utf-8').write(final)
    fn(*a, wd, '2026-12-30', f'{wd}/comp', lines=lines); return f'{wd}/comp/index.html'

def trend():
    import trend_page, trendnarr
    t = trend_page.parse_trend(f'{V}/trend-video-sched/tests/sample_trend_a.txt'); t['date'] = '2026-12-30'
    L, R = trendnarr.build(t); wd = f'{T}/trend'; wavs(wd, len(L))
    TR.build(L, R, t, f'{wd}/wav', f'{wd}/comp', '2026-12-30'); return f'{wd}/comp/index.html'

JS = '''<script>window.addEventListener('load',()=>setTimeout(()=>{const b=e=>e.getBoundingClientRect(),f=document.querySelector('#foot'),r=b(f);
const p=document.createElement('pre');p.id='res';p.textContent=JSON.stringify({top:r.top,bottom:r.bottom,left:r.left,right:r.right,h:r.height,sw:f.scrollWidth,cw:f.clientWidth,
fs:parseFloat(getComputedStyle(f).fontSize),sub:Math.max(...[...document.querySelectorAll('.sub')].map(e=>b(e).bottom))});document.body.appendChild(p)},500))</script>'''
fails = 0
for name, f in (('晨報A', news('A', RD.build, 'A')), ('晨報B', news('B', RD.build, 'B')), ('看板', news('board', BD.build)), ('趨勢RT', trend())):
    tmp = f + '.foot.html'; open(tmp, 'w', encoding='utf-8').write(open(f, encoding='utf-8').read().replace('</body>', JS + '</body>'))
    out = subprocess.run([P.CFG['hf_chromium'], '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files', '--window-size=1080,1920',
                          '--virtual-time-budget=3000', '--dump-dom', 'file://' + tmp], capture_output=True, text=True, timeout=120).stdout
    r = json.loads(html.unescape(re.search(r'<pre id="res">(.*?)</pre>', out, re.S).group(1))); os.remove(tmp)
    ok = {'字幕帶之下≥120px': r['top'] - r['sub'] >= 120, '貼近底部': r['top'] >= 1560, '下方留≥240px給平台UI': 1920 - r['bottom'] >= 240,
          '單行不溢出': r['h'] < r['fs'] * 2 and r['sw'] <= r['cw'] + 1, '左右在安全區': r['left'] >= 59 and r['right'] <= 941, '手機390px≥13px': r['fs'] * 390 / 1080 >= 13}
    bad = [k for k, v in ok.items() if not v]; fails += bool(bad)
    print(('OK  ' if not bad else 'FAIL') + f" {name} 字幕底 {r['sub']:.0f}｜揭露行 {r['top']:.0f}–{r['bottom']:.0f}｜下方 {1920 - r['bottom']:.0f}px｜{r['fs']:.0f}px {'、'.join(bad)}")
if len(sys.argv) == 1: shutil.rmtree(T)
sys.exit(bool(fails))
