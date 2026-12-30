#!/usr/bin/env python3
"""YT 長片（16:9 1920x1080）試點渲染器（2026-12-26）。與 Shorts 產線完全分開，不被 pipeline／timer 呼叫。
輸入 WD/{lines.txt, wav/NNNN.wav(16k mono), long.json(chapters[{title,n}], benefit/harm[(名稱,代碼,理由)])} → WD/long/index.html → hyperframes 渲染 → WD/video_long.mp4。
用法: longvideo.py WD DATE [--no-render]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--no-render'}, pos=(2, 2))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, wave, html, shutil, subprocess, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
GAP = 0.35
import subtext
import opusvideo as O   # 重用 Shorts 的斷詞／落單字重排（jieba＋財經詞表＋balance）
def sub_html(t, width=1240, height=700):
    """以子句（逗號／頓號／分號後）為斷行單位：子句放得下就不拆，避免「交／期」「依／賴」；過長子句才交給 opusvideo.wrap（含落單字重排）。"""
    import re
    cl = [c for c in re.findall(r'[^，、；：]+[，、；：]?', re.sub(r'\s+', ' ', t).strip()) if c]
    for fs in range(96, 69, -2):   # 2026-12-27 手機：字幕 60–88px（390px 寬直式約 12–18px、橫式全螢幕更大）
        if fs > 70 and max(O.tw(c, fs) for c in cl) > width: continue   # 優先縮字級讓每個子句都放得下一行
        ls, cur = [], ''
        for c in cl:
            if O.tw(c, fs) > width:
                if cur: ls.append(cur); cur = ''
                ls.extend(O.wrap(c, width, fs)); continue
            if cur and O.tw(cur + c, fs) > width: ls.append(cur); cur = c
            else: cur += c
        if cur: ls.append(cur)
        if len(ls) * fs * 1.5 <= height: break
    return fs, '<br>'.join(html.escape(subtext.clean(l)) for l in ls)   # 字幕不帶標點
def build(wd, date, outdir):
    cfg = json.load(open(f'{wd}/long.json', encoding='utf-8')); lines = [l.rstrip('\n') for l in open(f'{wd}/lines.txt', encoding='utf-8') if l.strip()]
    os.makedirs(f'{outdir}/assets', exist_ok=True); A = '/home/ccagent/work/impact-radar-video-hyperframes/assets'
    pcm, durs = b'', []
    for k in range(len(lines)):
        w = wave.open(f'{wd}/wav/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); pcm += d + b'\0\0' * int(16000 * GAP); durs.append(len(d) / 2 / 16000 + GAP)
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{A}/{f}', f'{outdir}/assets/{f}')
    starts = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    chs = cfg['chapters']; rng = []; a = 0
    for c in chs: rng.append((a, a + c['n'])); a += c['n']
    assert a == len(lines), f'章節行數 {a} ≠ 旁白 {len(lines)}'
    tl = []; T = tl.append; subs = ''; panels = ''
    for k, l in enumerate(lines):
        fs, lh = sub_html(l)
        subs += f'<div class="sub clip" id="s{k}" data-start="{starts[k]:.3f}" data-duration="{durs[k]:.3f}" data-track-index="1"><p style="font-size:{fs}px">{lh}</p></div>'
        T(f'tl.fromTo("#s{k}",{{opacity:0,y:24}},{{opacity:1,y:0,duration:0.35}},{starts[k]:.2f});'); T(f'tl.to("#s{k}",{{opacity:0,duration:0.2}},{starts[k] + durs[k] - 0.22:.2f});')
    # 右側：章節大綱（常駐）＋ 受惠／承壓章節時覆蓋的個股卡
    outl = ''.join(f'<div class="oi" id="o{i}"><b>{i + 1:02d}</b><span>{html.escape(c["title"])}</span></div>' for i, c in enumerate(chs))
    for i, (s, e) in enumerate(rng):
        cs, ce = starts[s], starts[e - 1] + durs[e - 1]
        if i: T(f'tl.to("#o{i}",{{color:"#fbbf24",x:12,duration:0.3}},{cs:.2f});')
        else: T(f'tl.set("#o0",{{color:"#fbbf24",x:12}},0);')
        if i < len(chs) - 1: T(f'tl.to("#o{i}",{{color:"#94a3b8",x:0,duration:0.25}},{ce - 0.05:.2f});')
    for key, title, cls in (('benefit', '可能受惠', 'ben'), ('harm', '可能承壓', 'harm')):
        ci = [c['title'] for c in chs].index(title); s, e = rng[ci]
        cards = ''.join(f'<div class="stk {cls}" id="{key}{j}"><div class="nm">{html.escape(n)}<small>{html.escape(code)}</small></div><div class="rs">{html.escape(r)}</div></div>' for j, (n, code, r) in enumerate(cfg[key]))
        panels += f'<div class="pnl clip" id="p_{key}" data-start="{starts[s]:.3f}" data-duration="{starts[e - 1] + durs[e - 1] - starts[s]:.3f}" data-track-index="2"><div class="pt {cls}">{"▲" if cls == "ben" else "▼"} {title}</div>{cards}</div>'
        T(f'tl.set("#side",{{opacity:0}},{starts[s]:.2f});'); T(f'tl.set("#side",{{opacity:1}},{starts[e - 1] + durs[e - 1] - 0.22:.2f});')   # 個股面板期間整個章節大綱隱藏
        T(f'tl.fromTo("#p_{key}",{{opacity:0}},{{opacity:1,duration:0.3}},{starts[s]:.2f});'); T(f'tl.to("#p_{key}",{{opacity:0,duration:0.2}},{starts[e - 1] + durs[e - 1] - 0.22:.2f});')
        for j in range(len(cfg[key])): T(f'tl.fromTo("#{key}{j}",{{opacity:0,x:60}},{{opacity:1,x:0,duration:0.4}},{starts[s + 1 + j]:.2f});')
    # 進度條
    T(f'tl.fromTo("#bar",{{width:"0%"}},{{width:"100%",duration:{TOTAL:.2f},ease:"none"}},0);')
    CSS = '''
@font-face{font-family:"NotoTC";src:url("assets/NotoSansCJKtc-Regular.otf");}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1920px;height:1080px;background:#0b1220;overflow:hidden;font-family:"NotoTC","Noto Sans CJK TC",sans-serif;color:#f1f5f9}
#root{position:relative;width:1920px;height:1080px;background:linear-gradient(135deg,#0b1220 0%,#111c33 100%);overflow:hidden}
#hdr{position:absolute;left:0;top:0;width:1920px;height:120px;display:flex;align-items:center;justify-content:space-between;padding:0 80px;border-bottom:3px solid #fbbf24}
#hdr .b{font-size:60px;font-weight:700;color:#fbbf24}#hdr .d{font-size:44px;color:#cbd5e1}
#bar{position:absolute;left:0;top:120px;height:6px;background:#fbbf24;width:0}
.sub{position:absolute;left:60px;top:180px;width:1240px;height:700px;display:flex;align-items:center}
.sub p{font-size:68px;line-height:1.55;font-weight:700;text-wrap:balance;word-break:keep-all;overflow-wrap:anywhere;line-break:strict}
#side{position:absolute;left:1360px;top:170px;width:520px;height:780px}
.oi{display:flex;align-items:center;gap:22px;height:84px;font-size:46px;color:#cbd5e1;border-bottom:1px solid #1e293b}.oi b{font-size:40px;color:#94a3b8;width:62px}
.pnl{position:absolute;left:1360px;top:170px;width:520px;height:790px;opacity:0}
.pt{font-size:56px;font-weight:700;margin-bottom:20px}.pt.ben{color:#4ade80}.pt.harm{color:#f87171}
.stk{border-radius:22px;padding:18px 28px;margin-bottom:18px;opacity:0}.stk.ben{background:#052e16;border:4px solid #16a34a}.stk.harm{background:#450a0a;border:4px solid #dc2626}
.nm{font-size:60px;font-weight:700}.nm small{font-size:38px;color:#cbd5e1;margin-left:16px;font-weight:400}.rs{font-size:38px;color:#e2e8f0;margin-top:6px;line-height:1.3}
#foot{position:absolute;left:0;right:0;top:985px;text-align:center;font-size:44px;color:#e2e8f0}
'''
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>long {date}</title><style>{CSS}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="1920" data-height="1080" data-start="0" data-duration="{TOTAL:.3f}" data-fps="30">
<div id="hdr"><span class="b">全球衝擊雷達・深度拆解</span><span class="d">{date}</span></div><div id="bar"></div>
{subs}<div id="side">{outl}</div>{panels}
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
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc); return TOTAL
def render(wd, date, total, hd, max_sec=3600):
    import pipeline as P; C = P.CFG; tmp = f'{wd}/video_long.mp4'
    env = dict(os.environ, HYPERFRAMES_CACHE_DIR=f"{C['hf_cache']}/cache", XDG_CACHE_HOME=f"{C['hf_cache']}/xdg", HYPERFRAMES_BROWSER_PATH=C['hf_chromium'], PATH=f"{C['hf_dir']}/node/bin:{C['hf_ffbin']}:/usr/bin:/bin")
    cli = os.path.realpath(f"{C['hf_dir']}/node_modules/.bin/hyperframes"); unit = f'hfrender-long-{date}-{os.getpid()}'
    cmd = ['systemd-run', '--user', '--scope', '--quiet', '-u', unit, '-p', 'MemoryMax=6G', '-p', 'MemorySwapMax=0', '-p', f'RuntimeMaxSec={max_sec}', f"{C['hf_dir']}/node/bin/node", cli, 'render', hd, '-o', tmp, '-q', 'looks', '--quiet']
    with open(f'{wd}/long_render.log', 'w') as lf: r = subprocess.run(cmd, stdout=lf, stderr=lf, timeout=max_sec + 100, env=env, cwd=hd)
    subprocess.run(['systemctl', '--user', 'kill', '--signal=SIGKILL', f'{unit}.scope'], capture_output=True)
    if r.returncode: raise RuntimeError('渲染失敗 ' + open(f'{wd}/long_render.log', errors='replace').read()[-300:])
    return tmp
if __name__ == '__main__':
    wd = os.path.abspath(sys.argv[1]); date = sys.argv[2]; hd = f'{wd}/long'; shutil.rmtree(hd, ignore_errors=True)
    total = build(wd, date, hd); print(f'composition 完成，總長 {total:.1f}s', flush=True)
    if '--no-render' not in sys.argv: t = time.time(); print('輸出', render(wd, date, total, hd), f'{time.time() - t:.0f}s', flush=True)
