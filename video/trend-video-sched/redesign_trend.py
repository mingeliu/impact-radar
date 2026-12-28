#!/usr/bin/env python3
"""新趨勢（14:00）專用版式 RT（2026-12-27）：沿用晨報 A 版（redesign.py）的大字卡引擎與手機可讀規格，但結構改為「鉤子＋四維度＋結尾」。
手機 390px：字幕 64px（≥23px）、主標 ≥84px（≥30px）、維度章節 52px、頁尾 40px；字幕每行 ≤11 字；內容全在安全區 x60–940／y250–1500；-16 LUFS。
介面：make(L, R, meta, wavd, tmp, WD, date) → 旁白總秒數；失敗丟例外（trend_video_daily 退回原版式）。"""
import os, sys, re, json, wave, html, shutil, subprocess
PROD = os.path.expanduser('~/work/impact-radar-video'); sys.path.insert(0, PROD)
import redesign as RD, hfvideo as HF, opusvideo as O
GAP = 0.3; SAFE = RD.SAFE; ZH = '一二三四'

def kwof(line, txt, off):
    sp = [(a, b) for a, b in (HF.pick_kw(line, limit=3) if line else []) if b - a <= 6]
    seg = [x for x in sp if off <= x[0] < off + len(txt)]
    pick = (seg or sp or [None])[0]
    if pick: return line[pick[0]:pick[1]]
    cl = [x for x in re.split(r'[，。；：]', line) if 2 <= len(x) <= 8]
    if cl: return min(cl, key=len)
    out = ''
    for t in O.tokens(txt):
        if len(out + t) > 6: break
        out += t
    return out or txt[:6]

def build(L, R, meta, wav_dir, outdir, date):
    os.makedirs(f'{outdir}/assets', exist_ok=True); A = '/home/ccagent/work/impact-radar-video-hyperframes/assets'
    pcm, durs = b'', []
    for k in range(len(L)):
        w = wave.open(f'{wav_dir}/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); pcm += d + b'\0\0' * int(16000 * GAP); durs.append(len(d) / 2 / 16000 + GAP)
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{A}/{f}', f'{outdir}/assets/{f}')
    st = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    chs = R['chapters']; names = R['names']; hook = R['hook']; disc = R['disc']
    chap_of = {}
    for ci, (a, b) in enumerate(chs):
        for k in range(a, b + 1): chap_of[k] = ci
    tl = []; T = tl.append; subs = ''; stage = ''; nseg = 0; bi = 0
    for k, l in enumerate(L):
        segs = RD.seg_text(l); tot = sum(len(''.join(s)) for s in segs) or 1; t0 = st[k]; avail = durs[k] - GAP; off = 0
        for s in segs:
            txt = ''.join(s); share = len(txt) / tot * avail
            subs += f'<div class="sub clip" id="u{nseg}" data-start="{t0:.3f}" data-duration="{share:.3f}" data-track-index="5"><p>{"<br>".join(RD.esc(x) for x in s)}</p></div>'
            if nseg: T(f'tl.fromTo("#u{nseg}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:0.18}},{t0:.2f});')   # 第 0 格要完整可讀
            if k == hook: inner = None
            elif k == disc: inner = '<div class="kwbig">完整四維度分析</div><div class="kwsub">全球衝擊雷達・新趨勢頁</div>'
            else: inner = f'<div class="kwbig">{RD.esc(kwof(l, txt, off))}</div>'
            if inner:
                stage += f'<div class="beat clip" id="b{bi}" data-start="{t0:.3f}" data-duration="{share:.3f}" data-track-index="2"><div class="bi" id="b{bi}i">{inner}</div></div>'
                T(f'tl.fromTo("#b{bi}i",{{opacity:0,x:80}},{{opacity:1,x:0,duration:0.3,ease:"power2.out"}},{t0:.2f});'); T(f'tl.to("#b{bi}i",{{opacity:0,duration:0.15}},{t0 + share - 0.17:.2f});')
                if share > 3.6: T(f'tl.to("#b{bi}i",{{scale:1.06,duration:{share / 2:.2f},ease:"sine.inOut",yoyo:true,repeat:1}},{t0 + 0.3:.2f});')
                bi += 1
            t0 += share; nseg += 1; off += len(txt)
    # 鉤子（前 3+ 秒大字）：「新趨勢」標籤＋結論句＋「4 個維度」大數字
    h = re.sub(r'^(今日)?新趨勢[：:]', '', L[hook]).rstrip('。')
    fs, ls = O.fit(h, 880, 4 * 72 * 1.25, 84, 72, 1.25)
    hk = f'''<div class="beat clip" id="hk" data-start="0" data-duration="{durs[hook]:.3f}" data-track-index="2" style="top:{SAFE['y0'] + 110}px;height:880px;align-items:flex-start"><div class="bi">
<div class="tag">新趨勢</div><div class="hkt" style="font-size:{fs}px">{"<br>".join(RD.esc(x) for x in ls)}</div>
<div class="n4"><b>4</b><span>個維度拆解</span></div></div></div>'''
    T(f'tl.fromTo("#hk .bi",{{opacity:1,y:0}},{{opacity:1,y:0,duration:0.35}},0);'); T(f'tl.to("#hk .bi",{{opacity:0,duration:0.15}},{durs[hook] - 0.17:.2f});')
    # 章節條：維度 N/4＋章名（各章範圍內常駐）
    chip = ''
    for ci, (a, b) in enumerate(chs):
        s0 = st[a]; e0 = st[b] + durs[b]
        dots = ''.join(f'<i class="{"on" if j <= ci else ""}"></i>' for j in range(len(chs)))
        chip += f'<div class="chip clip" id="c{ci}" data-start="{s0:.3f}" data-duration="{e0 - s0:.3f}" data-track-index="3"><b>維度 {ci + 1}/{len(chs)}</b><span>{RD.esc(names[ci])}</span><u>{dots}</u></div>'
        T(f'tl.fromTo("#c{ci}",{{opacity:0,y:-20}},{{opacity:1,y:0,duration:0.35}},{s0:.2f});')
    T(f'tl.fromTo("#bar",{{width:"0%"}},{{width:"100%",duration:{TOTAL:.2f},ease:"none"}},0);')
    CSS = f'''
@font-face{{font-family:"NotoTC";src:url("assets/NotoSansCJKtc-Regular.otf");}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1080px;height:1920px;background:#0b1d3a;overflow:hidden;font-family:"NotoTC","Noto Sans CJK TC",sans-serif;color:#fff}}
#root{{position:relative;width:1080px;height:1920px;background:#0b1d3a;overflow:hidden}}
#top{{position:absolute;left:60px;top:250px;width:880px;height:70px;display:flex;align-items:center;justify-content:space-between;font-size:46px;font-weight:700;background:#22d3ee;color:#0b1d3a;padding:0 12px}}
#bar{{position:absolute;left:60px;top:322px;height:8px;background:#ffd400;width:0;border-radius:4px}}
.chip{{position:absolute;left:60px;top:350px;width:880px;padding:14px 24px;border-radius:14px;background:#22d3ee;color:#0b1d3a;font-size:52px;font-weight:700;line-height:1.25;display:flex;gap:18px;align-items:center;opacity:0}}
.chip b{{flex:none;background:#0b1d3a;color:#22d3ee;padding:4px 16px;border-radius:10px;font-size:44px}}
.chip span{{flex:1}}.chip u{{display:flex;gap:8px;text-decoration:none}}.chip i{{width:18px;height:18px;border-radius:9px;background:rgba(11,29,58,.3)}}.chip i.on{{background:#0b1d3a}}
.beat{{position:absolute;left:60px;top:{SAFE['y0'] + 320}px;width:880px;height:610px;display:flex;align-items:center}}
.beat .bi{{width:100%;opacity:0}}
.tag{{display:inline-block;background:#22d3ee;color:#0b1d3a;font-size:64px;font-weight:700;padding:6px 28px;border-radius:12px;margin-bottom:26px}}
.hkt{{font-weight:700;line-height:1.25;color:#fff;text-shadow:0 5px 0 #000}}
.n4{{display:flex;align-items:baseline;gap:16px;margin-top:26px;background:#ffd400;color:#0b1d3a;border-radius:24px;padding:6px 28px;width:max-content}}.n4 b{{font-size:130px;line-height:1}}.n4 span{{font-size:56px;font-weight:700}}
.kwbig{{font-size:132px;font-weight:700;color:#0b1d3a;background:#22d3ee;padding:20px 36px;border-radius:12px;display:inline-block;line-height:1.2;box-shadow:12px 12px 0 #000}}
.kwsub{{font-size:56px;color:#f1f5f9;margin-top:34px;line-height:1.45}}
.sub{{position:absolute;left:60px;top:1150px;width:880px;height:250px;display:flex;align-items:center;justify-content:center}}
.sub p{{white-space:nowrap;background:rgba(0,0,0,.92);color:#fff;font-size:64px;font-weight:700;line-height:1.36;padding:12px 20px;border-radius:18px;text-align:center}}
#foot{{position:absolute;left:60px;top:1420px;width:880px;text-align:center;font-size:40px;color:#fff}}
'''
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>trend RT {date}</title><style>{CSS}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="1080" data-height="1920" data-start="0" data-duration="{TOTAL:.3f}" data-fps="30">
<div id="top"><span>全球衝擊雷達・新趨勢</span><span>{date}</span></div><div id="bar"></div>
{chip}{hk}{stage}{subs}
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

def make(L, R, meta, wavd, tmp, WD, date):
    """build → 渲染 → -16 LUFS → 驗證（1080x1920、音視訊長度）→ 寫入 tmp。回傳旁白總秒數。"""
    import pipeline as P
    hd = f'{WD}/hf_rt'; shutil.rmtree(hd, ignore_errors=True)
    total = build(L, R, meta, wavd, hd, date)
    raw = RD.render(WD, date, 'T', hd)   # → WD/video_rdT.mp4
    RD.loud16(raw, tmp); bad = P.hf_validate(tmp, total)
    if bad: raise RuntimeError(f'成品驗證不過: {bad}')
    return total
