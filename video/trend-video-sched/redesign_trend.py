#!/usr/bin/env python3
"""新趨勢（14:00）專用版式 RT（2026-12-27）：沿用晨報 A 版（redesign.py）的大字卡引擎與手機可讀規格，但結構改為「鉤子＋四維度＋結尾」。
手機 390px：字幕 64px（≥23px）、主標 ≥84px（≥30px）、維度章節 52px、頁尾揭露行位置／字級見 redesign.FOOT；字幕每行 ≤11 字；內容全在安全區 x60–940／y250–1500（揭露行例外，貼底）；-16 LUFS。
介面：make(L, R, meta, wavd, tmp, WD, date) → 旁白總秒數；失敗丟例外（trend_video_daily 退回原版式）。"""
import os, sys, re, json, wave, html, shutil, subprocess
PROD = os.path.expanduser('~/work/impact-radar-video'); sys.path.insert(0, PROD)
import redesign as RD, hfvideo as HF, opusvideo as O, subtext as ST, retention as RT
GAP = 0.3; SAFE = RD.SAFE; ZH = '一二三四'

def kwof(line, txt, off):
    return RD.card_word(line, txt, off)   # 與晨報同一套選詞（不單獨顯示 AI／IC／第N維度）

def build(L, R, meta, wav_dir, outdir, date, rhythm='v1'):
    os.makedirs(f'{outdir}/assets', exist_ok=True); A = '/home/ccagent/work/impact-radar-video-hyperframes/assets'
    pcm, durs, voice, gp = b'', [], [], ST.gaps(L, rhythm)
    ins = []
    for k in range(len(L)):
        w = wave.open(f'{wav_dir}/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); x, add = ST.stretch(d, L[k], rhythm); voice.append(d); ins.append(add)
        pcm += x + b'\0\0' * int(16000 * gp[k]); durs.append(len(x) / 2 / 16000 + gp[k])
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{A}/{f}', f'{outdir}/assets/{f}')
    st = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    chs = R['chapters']; names = R['names']; hook = R['hook']; disc = R['disc']
    chap_of = {}
    for ci, (a, b) in enumerate(chs):
        for k in range(a, b + 1): chap_of[k] = ci
    tl = []; T = tl.append; subs = ''; stage = ''; nseg = 0; bi = 0
    cues = []; pace = RT.enabled(); used = []
    for k, l in enumerate(L):
        head, tail = RD.follow_split(l) if k == disc else (l, '')
        parts = [(p, ST.segments(p, (), rhythm)) for p in RT.split_q(head) if p]
        hs = [x for _, s in parts for x in s]; ts = ST.segments(tail, (), rhythm) if tail else []
        segs = hs + ts; times = ST.timing(segs, durs[k] - gp[k], voice[k] if rhythm == 'v2' else None, ins[k])
        if rhythm == 'v2': times[-1] = (times[-1][0], durs[k] - times[-1][0])   # 停頓期間字幕與字卡留在畫面上（數字停留），不留白
        for n, (s, (rel, share)) in enumerate(zip(segs, times)):
            t0 = st[k] + rel
            shown = TOTAL - t0 if tail and n == len(segs) - 1 else share   # 追蹤句停到片尾格
            subs += f'<div class="sub clip" id="u{nseg}" data-start="{t0:.3f}" data-duration="{shown:.3f}" data-track-index="5"><p>{ST.html_rows(s)}</p></div>'
            if nseg: T(f'tl.fromTo("#u{nseg}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:0.18}},{t0:.2f});')   # 第 0 格要完整可讀
            cues.append((t0, shown, ST.show(s), k)); nseg += 1
        if k == hook: continue
        if rhythm == 'v2':
            vb, at = [], 0
            for part, ps in parts:
                ask = part.startswith(RT.Q_MARK)
                vb += [b + (ask,) for b in ST.beats(ps, times[at:at + len(ps)], k == disc or ask)]; at += len(ps)
            vb += [b + (False,) for b in ST.beats(ts, times[len(hs):], True)]
        else:
            asks = [p.startswith(RT.Q_MARK) for p, ps in parts for _ in ps] + [False] * len(ts)
            vb = [(rel, share, ''.join(s), None, a) for s, (rel, share), a in zip(segs, times, asks)]
        words = [None] * len(vb)
        if pace:   # 挑不出沒用過的字卡 → 併進前一拍（用節拍取代重複換卡）
            off, merged = 0, []
            for rel, share, txt, num, ask in vb:
                w, keep = None, False
                if ask or (tail and txt in tail) or k == disc: keep = not merged or merged[-1][4] != ask or bool(tail and txt in tail)
                elif num and not any(num in u for u in used): used.append(num); keep = True
                else: num, w = None, RT.next_card(RT.split_q(l)[0], txt, off, used); keep = bool(w) or not merged or merged[-1][4]
                off += len(txt)
                if keep: merged.append([rel, share, txt, num, ask, w])
                else: merged[-1][1] = rel + share - merged[-1][0]
            vb = [tuple(x[:5]) for x in merged]; words = [x[5] for x in merged]
        off = 0
        for n, (rel, share, txt, num, ask) in enumerate(vb):
            t0 = st[k] + rel
            last = bool(tail) and n == len(vb) - 1; shown = TOTAL - t0 if last else share
            if tail and txt in tail: inner = RD.follow_card(tail)
            elif ask: inner = '<div class="kwbig" style="font-size:96px">接下來看什麼</div><div class="kwsub">答案最後揭曉</div>'
            elif k == disc: inner = '<div class="kwbig" style="font-size:108px;white-space:nowrap">完整四維度分析</div><div class="kwsub">全球衝擊雷達・新趨勢頁</div>'
            elif num: inner = f'<div class="kwbig num" style="font-size:{ST.numsize(num)}px;white-space:nowrap">{RD.esc(num)}</div>'
            else: inner = RD.kwbig(words[n] or kwof(RT.split_q(l)[0], txt, off))
            if pace:
                span = (st[k] + vb[n + 1][0] if n + 1 < len(vb) else st[k + 1] if k + 1 < len(L) else TOTAL) - t0
                if 'class="kwbig' in inner:
                    tl.extend(RT.flip(f'#b{bi} .kwbig', t0, span, ('#ffffff', '#0b1d3a'), ('#22d3ee', '#0b1d3a')))
                html_dots, tw = RT.dots(f'b{bi}', t0, span); inner += html_dots; tl.extend(tw)
            stage += f'<div class="beat clip" id="b{bi}" data-start="{t0:.3f}" data-duration="{shown:.3f}" data-track-index="2"><div class="bi" id="b{bi}i">{inner}</div></div>'
            T(f'tl.fromTo("#b{bi}i",{{opacity:0,x:80}},{{opacity:1,x:0,duration:0.3,ease:"power2.out"}},{t0:.2f});')
            if num: T(f'tl.fromTo("#b{bi} .num",{{scale:1.35}},{{scale:1,duration:0.4,ease:"back.out(2)"}},{t0:.2f});')
            if not last: T(f'tl.to("#b{bi}i",{{opacity:0,duration:0.15}},{t0 + share - 0.17:.2f});')
            if share > 3.6: T(f'tl.to("#b{bi}i",{{scale:1.06,duration:{share / 2:.2f},ease:"sine.inOut",yoyo:true,repeat:1}},{t0 + 0.3:.2f});')
            bi += 1; off += len(txt)
    ST.write_captions(outdir, L, cues, rhythm, TOTAL)
    # 鉤子（前 3+ 秒大字）：「新趨勢」標籤＋結論句＋「4 個維度」大數字
    h = re.sub(r'^(今日)?新趨勢[：:]', '', L[hook]).rstrip('。')
    ls = RD.wrap_head(h, (), 11); fs = max(72, min(84, int(880 / (1.04 * max([len(x) for x in ls] or [1])))))   # 大字卡不帶標點、按詞分行
    if pace:
        tl.extend(RT.flip('#hk .hkt', 0, durs[hook], ('#22d3ee', '#0b1d3a'), ('transparent', '#ffffff')))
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
{RT.DOTS_CSS}
.sub{{position:absolute;left:60px;top:1150px;width:880px;height:250px;display:flex;align-items:center;justify-content:center}}
.sub p{{white-space:nowrap;background:rgba(0,0,0,.92);color:#fff;font-size:64px;font-weight:700;line-height:1.36;padding:12px 20px;border-radius:18px;text-align:center}}
#foot{{position:absolute;left:60px;top:{RD.FOOT['top']}px;width:880px;text-align:center;font-size:{RD.FOOT['size']}px;color:#fff}}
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
    """build → 渲染 → -16 LUFS → 驗證（1080x1920、音視訊長度）→ 寫入 tmp。回傳旁白總秒數。節奏 v2 失敗退 v1。"""
    return ST.attempt(lambda rhythm: _make(L, R, meta, wavd, tmp, WD, date, rhythm))

def _make(L, R, meta, wavd, tmp, WD, date, rhythm):
    import pipeline as P
    hd = f'{WD}/hf_rt'; shutil.rmtree(hd, ignore_errors=True)
    total = build(L, R, meta, wavd, hd, date, rhythm)
    if rhythm == 'v2' and total > 89: raise ValueError(f'v2 總長 {total:.1f}s 超過 FB Reels 上限')
    raw = RD.render(WD, date, 'T', hd)   # → WD/video_rdT.mp4
    RD.loud16(raw, tmp); bad = P.hf_validate(tmp, total)
    if bad: raise RuntimeError(f'成品驗證不過: {bad}')
    return total
