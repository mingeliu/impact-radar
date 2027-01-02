"""每週長片渲染（16:9 1920×1080，A 版式語言：深藍底＋黃色欄頭＋大字數據卡）。沿用 longvideo.py 的子句斷行與 hyperframes 渲染（2026-12-26）。
輸入 wd/{wav/NNNN.wav(16k mono), script.json(lines, chapters[{title,n,panel{title,rows[[左,右,第幾句]]}}])}。"""
import html, json, os, shutil, subprocess, sys, wave
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import longvideo as L, subtext
GAP = 0.35
A = '/home/ccagent/work/impact-radar-video-hyperframes/assets'
CSS = '''
@font-face{font-family:"NotoTC";src:url("assets/NotoSansCJKtc-Regular.otf");}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1920px;height:1080px;background:#0b1d3a;overflow:hidden;font-family:"NotoTC","Noto Sans CJK TC",sans-serif;color:#fff}
#root{position:relative;width:1920px;height:1080px;background:#0b1d3a;overflow:hidden}
#top{position:absolute;left:0;top:0;width:1920px;height:120px;background:#ffd400;color:#0b1d3a;font-size:48px}
#top .b{position:absolute;left:60px;top:18px;font-size:58px;font-weight:700}
.chn{position:absolute;right:60px;top:26px;font-size:48px;font-weight:700;color:#0b1d3a}
#bar{position:absolute;left:0;top:120px;height:8px;background:#ff3b30;width:0}
.sub{position:absolute;left:60px;top:180px;width:1100px;height:740px;display:flex;align-items:center}
.sub p{line-height:1.55;font-weight:700;word-break:keep-all;overflow-wrap:anywhere;line-break:strict}
.pnl{position:absolute;left:1190px;top:160px;width:680px;height:800px;opacity:0}
.pt{font-size:52px;font-weight:700;color:#ffd400;height:80px;white-space:nowrap}
.stk{background:#fff;color:#0b1d3a;border-left:18px solid #ff3b30;border-radius:12px;padding:4px 24px;margin-bottom:10px;opacity:0;white-space:nowrap;height:108px;overflow:hidden}
.rs{font-size:40px;color:#334155;line-height:1.05}.nm{font-size:52px;font-weight:700;line-height:1.05;text-align:right}
.tight .stk{display:flex;align-items:center;justify-content:space-between;height:82px}.tight .nm{font-size:52px}
#foot{position:absolute;left:0;right:0;top:985px;text-align:center;font-size:44px;color:#e2e8f0}
'''
def durations(wd, n):
    pcm, durs = b'', []
    for k in range(n):
        w = wave.open(f'{wd}/wav/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); pcm += d + b'\0\0' * int(16000 * GAP); durs.append(len(d) / 2 / 16000 + GAP)
    return pcm, durs
def chapters_at(cfg, durs):
    t, i, out = 0.0, 0, []
    for c in cfg['chapters']: out.append((t, c['title'])); t += sum(durs[i:i + c['n']]); i += c['n']
    return out
def build(wd, date, outdir):
    cfg = json.load(open(f'{wd}/script.json', encoding='utf-8')); lines = cfg['lines']; chs = cfg['chapters']
    assert sum(c['n'] for c in chs) == len(lines)
    shutil.rmtree(outdir, ignore_errors=True); os.makedirs(f'{outdir}/assets')
    pcm, durs = durations(wd, len(lines))
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{A}/{f}', f'{outdir}/assets/{f}')
    starts = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    tl = []; T = tl.append; body = ''; e = html.escape; cues = []
    for k, l in enumerate(lines):
        fs, lh = L.sub_html(l, width=1080, height=700)
        cues.append((starts[k], durs[k], [subtext.clean(x) for x in html.unescape(lh).split('<br>')], k))
        body += f'<div class="sub clip" id="s{k}" data-start="{starts[k]:.3f}" data-duration="{durs[k]:.3f}" data-track-index="1"><p style="font-size:{fs}px">{lh}</p></div>'
        if k: T(f'tl.fromTo("#s{k}",{{opacity:0,y:20}},{{opacity:1,y:0,duration:0.25}},{starts[k]:.2f});')   # 第 0 句從第 0 幀就可見
    i = 0
    for n, c in enumerate(chs):
        s = starts[i]; end = starts[i + c['n'] - 1] + durs[i + c['n'] - 1]; p = c['panel']; tight = len(p['rows']) > 6
        cards = ''.join(f'<div class="stk" id="c{n}r{j}"><div class="rs">{e(a)}</div><div class="nm">{e(b)}</div></div>' for j, (a, b, _) in enumerate(p['rows']))
        body += f'<div class="chn clip" id="h{n}" data-start="{s:.3f}" data-duration="{end - s:.3f}" data-track-index="3">{n + 1}/{len(chs)} {e(c["title"])}</div>'
        body += f'<div class="pnl clip{" tight" if tight else ""}" id="p{n}" data-start="{s:.3f}" data-duration="{end - s:.3f}" data-track-index="2"><div class="pt">{e(p["title"])}</div>{cards}</div>'
        T(f'tl.set("#p{n}",{{opacity:1}},{s:.2f});')
        for j, (_, _, li) in enumerate(p['rows']):
            T(f'tl.fromTo("#c{n}r{j}",{{opacity:0,x:60}},{{opacity:1,x:0,duration:0.35}},{starts[i + li]:.2f});') if starts[i + li] > 0 else T(f'tl.set("#c{n}r{j}",{{opacity:1}},0);')
        i += c['n']
    T(f'tl.fromTo("#bar",{{width:"0%"}},{{width:"100%",duration:{TOTAL:.2f},ease:"none"}},0);')
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>weekly {date}</title><style>{CSS}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="1920" data-height="1080" data-start="0" data-duration="{TOTAL:.3f}" data-fps="30">
<div id="top"><span class="b">全球衝擊雷達・週末長片</span></div><div id="bar"></div>
{body}
<div id="foot">AI 彙整與合成語音・僅供參考非投資建議</div>
<audio id="nar" src="assets/all.wav" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="0" data-volume="1"></audio>
</div>
<script src="assets/gsap.min.js"></script>
<script>
const tl = gsap.timeline({{paused:true}});
{chr(10).join(tl)}
window.__timelines = window.__timelines || {{}};
window.__timelines["root"] = tl;
</script></body></html>'''
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc)
    subtext.write_captions(outdir, lines, cues, 'long', TOTAL); return TOTAL

def thumbnail(wd, texts):
    import pipeline as P
    a, b, c = (html.escape(t) for t in texts)
    doc = f'''<!DOCTYPE html><meta charset="utf-8"><style>@font-face{{font-family:N;src:url("file://{A}/NotoSansCJKtc-Regular.otf")}}
body{{margin:0;width:1280px;height:720px;overflow:hidden;background:#0b1d3a;font-family:N;font-weight:700;color:#fff;position:relative}}
div{{position:absolute;left:60px;white-space:nowrap}}</style>
<div style="top:40px;font-size:150px;background:#ffd400;color:#0b1d3a;padding:0 30px">{a}</div>
<div style="top:300px;font-size:130px">{b}</div><div style="top:500px;font-size:130px;color:#ffd400">{c}</div>'''
    f = f'{wd}/thumb.html'; open(f, 'w', encoding='utf-8').write(doc); out = f'{wd}/thumb.png'
    subprocess.run([P.CFG['hf_chromium'], '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files', '--hide-scrollbars', '--window-size=1280,720', f'--screenshot={out}', 'file://' + f], capture_output=True, timeout=90, check=True)
    return out

def render(wd, date):
    """build → hyperframes 渲染 → -14 LUFS → wd/video.mp4。回傳 composition 秒數。"""
    import redesign, loudness
    hd = f'{wd}/comp'; total = build(wd, date, hd)
    raw = L.render(wd, date, total, hd, max_sec=3 * 3600)
    lufs, tp = redesign.loud(raw, f'{wd}/video.norm.mp4')
    if abs(lufs - loudness.TARGET) > 1: raise RuntimeError(f'響度 {lufs} 超出 {loudness.TARGET:.0f}±1')
    os.replace(f'{wd}/video.norm.mp4', f'{wd}/video.mp4'); os.remove(raw)
    json.dump(dict(total=total, lufs=lufs, true_peak=tp, target=loudness.TARGET), open(f'{wd}/render.json', 'w'))
    return total
