#!/usr/bin/env python3 -I
"""HyperFrames 動態版：由 lines.txt + wav + 04_final 產生 composition（index.html）與 assets，版面依結構動態適應。
只用標準庫。build() 出錯一律丟例外，由 pipeline 退回靜態版 mkvideo.py。
結構（由旁白句首辨識）：[鉤子][摘要 1~N 句][受益股：…][受害股：…][時序 1~N 句][免責]；個股 1~6 檔、時序 1~4 段皆可。"""
import wave, os, json, html, re, shutil, math
GAP = 0.3
PHRASES = ['誰受益誰受害', '不構成投資建議', '結構性重塑', '供應鏈', '升息', '降息', '關稅', '營收', '獲利', '衝擊', '重塑', '受益', '受害']
NUM = re.compile(r'(?:[零一二三四五六七八九十百千萬兩]+點[零一二三四五六七八九]+(?:%|％|成|倍|億|兆)?)|(?:(?:[一二三四五六七八九十百千萬兩半\d.]|(?<=\d),(?=\d{3}(?!\d)))+(?:美元|元|億|萬|%|％|個月|個基點|週|天|成|倍|點|檔|年))')
LAT = re.compile(r'(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9\-]{1,13}(?![A-Za-z0-9])')   # 2026-12-26：整詞比對（原 {1,7} 會把 Anthropic 切成 Anthropi）


def stock_codes(final_text):
    """從 04_final 第一則事件抓 名稱→代碼；失敗回空 dict（版面只是不顯示代碼）。"""
    out = {}
    try:
        m = re.search(r'^I\.\s.*?(?=^II\.\s|\Z)', final_text, re.S | re.M)
        for l in (m.group(0) if m else '').splitlines():
            mm = re.match(r'\s*[•·\-\*]\s*(\S+?)\s+(\d{4})\b', l)
            if mm: out[mm.group(1)] = mm.group(2)
    except Exception: pass
    return out


def split_roles(lines):
    ib = next((i for i, l in enumerate(lines) if l.startswith('受益股：')), None)
    ih = next((i for i, l in enumerate(lines) if l.startswith('受害股：')), None)
    n = len(lines); found = [x for x in (ib, ih) if x is not None]   # 沒有個股的那一側沒有名單句（2026-01-02）
    if found:
        first, last = min(found), max(found)
    else:   # 兩側都沒有：以第一句時序當分界
        first = next((i for i, l in enumerate(lines[1:-1], 1) if l.startswith(('短期一週內', '一到三個月', '三個月以上'))), 0); last = first - 1
    if not (1 < first and last < n - 2) or (len(found) == 2 and not ib < ih):
        raise ValueError(f'旁白結構無法辨識 ben={ib} harm={ih} n={n}')
    return dict(hook=0, sums=list(range(1, first)), ben=ib, harm=ih, hz=list(range(last + 1, n - 1)), disc=n - 1)


def names_of(line):
    return [x.strip() for x in re.split(r'[、，,]', line.split('：', 1)[1].rstrip('。')) if x.strip()][:6]


def long_num(s):
    """帶千分位的完整數字（「38,835.27點」）：比一般關鍵詞長，不能因字數上限丟掉、改用後面的片段。"""
    return ',' in s and len(s) <= 14 and bool(NUM.fullmatch(s))


def pick_kw(text, limit=3, skip=''):
    """自動挑關鍵字（<=8 字、依出現序、不重疊）：數字單位、英文代號、固定詞組；不足再補短子句。"""
    cands = []
    for rx in (NUM, LAT):
        for m in rx.finditer(text): cands.append((m.start(), m.end()))
    for ph in PHRASES:
        i = text.find(ph)
        if i >= 0: cands.append((i, i + len(ph)))
    cands = [c for c in cands if (2 <= c[1] - c[0] <= 8 or long_num(text[c[0]:c[1]]) or (LAT.fullmatch(text[c[0]:c[1]]) and 2 <= c[1] - c[0] <= 14)) and not (skip and text[c[0]:c[1]] in skip)]
    pos = 0; clauses = []
    for part in re.split(r'([，。、？；：])', text):
        if part and part not in '，。、？；：' and 4 <= len(part) <= 8: clauses.append((text.find(part, pos), text.find(part, pos) + len(part)))
        pos += len(part)
    chosen = []
    for c in sorted(cands, key=lambda c: (c[0], -(c[1] - c[0]))):
        if all(c[0] >= o[1] or c[1] <= o[0] for o in chosen): chosen.append(c)
    if len(chosen) < 2:
        for c in clauses:
            if all(c[0] >= o[1] or c[1] <= o[0] for o in chosen): chosen.append(c); break
    chosen = sorted(chosen)
    if len(chosen) > limit:  # 均勻抽樣保留 limit 個
        chosen = [chosen[round(i * (len(chosen) - 1) / (limit - 1))] for i in range(limit)]
    return [(a, b) for a, b in chosen]


def fit_font(text, width, maxh, lo=54, hi=96, lh=1.5):
    """估算在 width 內不超過 maxh 的最大字級（CJK 全形估算，偏保守）。"""
    for fs in range(hi, lo - 1, -2):
        cpl = max(1, int(width / fs)); lines = math.ceil(len(text) / cpl) + 0.4
        if lines * fs * lh <= maxh: return fs
    return lo


import subtext as SUB


def build(lines, wav_dir, date, final_text, outdir, src_assets):
    """寫 outdir/index.html、outdir/assets/*；回傳總秒數。"""
    roles = split_roles(lines)
    os.makedirs(f'{outdir}/assets', exist_ok=True)
    pcm, durs = b'', []
    for k in range(len(lines)):
        w = wave.open(f'{wav_dir}/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); pcm += d + b'\0\0' * int(16000 * GAP); durs.append(len(d) / 2 / 16000 + GAP)
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{src_assets}/{f}', f'{outdir}/assets/{f}')
    starts = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    codes = stock_codes(final_text)
    tl = []; T = tl.append

    def mark(k, text, skip=''):
        out, pos = '', 0
        for kid, (a, b) in enumerate(pick_kw(text, skip=skip)):
            pu = text[b] if b < len(text) and text[b] in '，。、？；：！' else ''
            out += html.escape(SUB.soft(text[pos:a])) + f'<span style="white-space:nowrap"><span class="kw" id="kw{k}_{kid}">{html.escape(SUB.clean(text[a:b]))}<i class="box" id="bx{k}_{kid}"></i></span></span>{SUB.SP if pu else ""}'
            t = starts[k] + 0.15 + (durs[k] - GAP) * (a / len(text)) * 0.97
            T(f'tl.fromTo("#bx{k}_{kid}",{{opacity:0,scale:1.35}},{{opacity:1,scale:1,duration:0.28,ease:"back.out(2.2)"}},{t:.2f});')
            T(f'tl.to("#kw{k}_{kid}",{{color:"#1d4ed8",duration:0.2}},{t:.2f});')
            pos = b + len(pu)
        rest = SUB.clean(text[pos:])
        return out + ((html.escape(rest[:-3]) + '<span style="white-space:nowrap">' + html.escape(rest[-3:]) + '</span>') if len(rest) > 3 else html.escape(rest))

    scenes = ''
    def scene(sid, s, d, inner, fade=True):
        nonlocal scenes
        scenes += f'<div class="scene clip" data-start="{s:.3f}" data-duration="{d:.3f}" data-track-index="1" id="{sid}">{inner}</div>'
        if fade: T(f'tl.to("#{sid}",{{opacity:0,duration:0.2}},{s + d - 0.22:.2f});')

    # 鉤子
    k = roles['hook']; text = lines[k]; mm = NUM.search(text)
    big = html.escape(mm.group(0)) if mm else '今日事件'
    bigfs = 230 if mm and len(mm.group(0)) <= 4 else (150 if mm else 120)
    hfs = fit_font(text, 940, 900, 60, 100, 1.45)
    scene('sc0', starts[k], durs[k], f'<div class="big title"><div class="bignum" id="s0n" style="font-size:{bigfs}px">{big}</div><p class="sent" id="s0t" style="font-size:{hfs}px">{mark(k, text, big if mm else "")}</p></div>')
    # 摘要（第一句=事件，其後=衝擊）
    for n, k in enumerate(roles['sums']):
        tag = '事件' if n == 0 else '衝擊'; fs = fit_font(lines[k], 890, 1040)
        scene(f'sc{k}', starts[k], durs[k], f'<div class="card" id="c{k}"><span class="tag">{tag}</span><p class="sent" style="font-size:{fs}px">{mark(k, lines[k])}</p></div>')
        T(f'tl.fromTo("#c{k}",{{opacity:0,scale:0.6,y:80}},{{opacity:1,scale:1,y:0,duration:0.55,ease:"back.out(1.8)"}},{starts[k] + 0.05:.2f});')
    # 個股
    for key, ben in (('ben', True), ('harm', False)):
        if roles[key] is None: continue
        k = roles[key]; items = names_of(lines[k]); n = len(items); s, d = starts[k], durs[k]
        fs = 100 if n <= 3 else (88 if n == 4 else 76)
        li = ''.join(f'<div class="stock {"ben" if ben else "harm"}" id="st{k}_{j}" style="font-size:{fs}px"><b class="ck" id="ck{k}_{j}">{"✓" if ben else "✗"}</b>'
                     + (f'<span class="code" style="font-size:{round(fs * .62)}px">{codes[nm]}</span>' if nm in codes else '') + f'<span class="nm">{html.escape(nm)}</span></div>' for j, nm in enumerate(items))
        scene(f'sc{k}', s, d, f'<div class="stocks"><div class="lt {"ben" if ben else "harm"}" id="lt{k}">{"受益股" if ben else "受害股"}</div><div class="rows">{li}</div></div>')
        T(f'tl.fromTo("#lt{k}",{{opacity:0,scale:0.5}},{{opacity:1,scale:1,duration:0.45,ease:"back.out(2)"}},{s + 0.05:.2f});')
        for j in range(n):
            t = s + 0.5 + j * 0.45
            T(f'tl.fromTo("#st{k}_{j}",{{opacity:0,y:120,scale:0.7}},{{opacity:1,y:0,scale:1,duration:0.5,ease:"back.out(2)"}},{t:.2f});')
            T(f'tl.fromTo("#ck{k}_{j}",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:0.35,ease:"back.out(3)"}},{t + 0.35:.2f});')
    # 時間軸（一個舞台橫跨全部時序句）
    hz = roles['hz']; nh = len(hz); rows = ''
    for i, k in enumerate(hz):
        when, _, desc = lines[k].partition('，')
        if not desc: when, desc = f'第{i + 1}階段', lines[k]
        dfs = (58 if max(len(x) for x in lines[hz[0]:hz[-1] + 1]) <= 34 else 50) if nh <= 3 else 42; wfs = 70 if nh <= 3 else 52
        rows += f'<div class="stage" id="sg{i}"><b class="ck sck" id="sck{i}">✓</b><div class="stxt"><div class="when" style="font-size:{wfs}px">{html.escape(when)}</div><div class="desc" style="font-size:{dfs}px">{html.escape(desc[:-3])}<span style="white-space:nowrap">{html.escape(desc[-3:])}</span></div></div></div>'
    S0, E0 = starts[hz[0]], starts[hz[-1]] + durs[hz[-1]]
    scene('sc_hz', S0, E0 - S0, f'<div class="stages">{rows}</div>')
    for i, k in enumerate(hz):
        t = starts[k] + 0.05
        T(f'tl.fromTo("#sg{i}",{{opacity:0,x:-160,scale:0.9}},{{opacity:0.4,x:0,scale:1,duration:0.5,ease:"back.out(1.7)"}},{S0 + 0.1 + i * 0.2:.2f});')  # 全部階段先淡入佔滿版面，輪到時高亮
        T(f'tl.to("#sg{i}",{{opacity:1,scale:1.04,duration:0.3}},{t + 0.7:.2f});')
        te = starts[k] + durs[k] - 0.35
        T(f'tl.fromTo("#sck{i}",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:0.35,ease:"back.out(3)"}},{te:.2f});')
        T(f'tl.to("#sg{i}",{{scale:1,duration:0.25}},{te:.2f});')
    # 聲明
    k = roles['disc']; fs = fit_font(lines[k], 890, 900, 54, 84)
    scene(f'sc{k}', starts[k], durs[k], f'<div class="card disc" id="c{k}"><p class="sent" style="font-size:{fs}px">{mark(k, lines[k])}</p></div>')
    T(f'tl.fromTo("#c{k}",{{opacity:0,scale:0.7,y:60}},{{opacity:1,scale:1,y:0,duration:0.5,ease:"back.out(1.6)"}},{starts[k] + 0.05:.2f});')
    # 章節進度條：事件(鉤子+首句) / 衝擊(其餘摘要，若有) / 個股 / 時間軸 / 聲明
    CH = [('事件', [0] + roles['sums'][:1])] + ([('衝擊', roles['sums'][1:])] if len(roles['sums']) > 1 else []) \
        + [('個股', [roles[x] for x in ('ben', 'harm') if roles[x] is not None]), ('時間軸', hz), ('聲明', [roles['disc']])]
    chap = ''
    for i, (name, idx) in enumerate(CH):
        cs = starts[idx[0]]; ce = starts[idx[-1]] + durs[idx[-1]]
        chap += f'<div class="seg" id="seg{i}"><div class="fill" id="fill{i}"></div><span class="sl" id="sl{i}"{" style=\"color:#1d4ed8;transform:scale(1.18)\"" if i == 0 else ""}>{name}</span></div>'
        T(f'tl.to("#fill{i}",{{width:"100%",duration:{ce - cs:.2f},ease:"none"}},{cs:.2f});')
        if i: T(f'tl.to("#sl{i}",{{color:"#1d4ed8",scale:1.18,duration:0.3,ease:"back.out(2)"}},{cs:.2f});')
        if i < len(CH) - 1: T(f'tl.to("#sl{i}",{{color:"#0f172a",scale:1,duration:0.25}},{ce - 0.05:.2f});')

    CSS = '''
@font-face{font-family:"NotoTC";src:url("assets/NotoSansCJKtc-Regular.otf");}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;background:#fff;overflow:hidden;font-family:"NotoTC","Noto Sans CJK TC",sans-serif;color:#0f172a}
#root{position:relative;width:1080px;height:1920px;background:#fff;overflow:hidden}
#hdr{position:absolute;left:0;top:0;width:1080px;height:150px;background:#7c3aed;color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 56px;z-index:10}
#hdr .brand{font-size:68px;font-weight:700}#hdr .date{font-size:40px;opacity:.85}
#prog{position:absolute;left:56px;right:56px;top:190px;height:110px;display:flex;gap:14px;z-index:10}
.seg{flex:1;position:relative;height:100%}
.seg:before{content:"";position:absolute;left:0;right:0;bottom:0;height:16px;border-radius:8px;background:#e2e8f0}
.fill{position:absolute;left:0;bottom:0;height:16px;border-radius:8px;background:#2563eb;width:0}
.sl{position:absolute;left:0;right:0;top:6px;text-align:center;font-size:40px;font-weight:700;color:#0f172a;transform-origin:50% 50%}
.scene{position:absolute;left:0;top:330px;width:1080px;height:1450px;display:flex;align-items:center;justify-content:center;padding:0 45px}
.sent{line-break:strict;font-weight:700;line-height:1.5;text-wrap:balance;word-break:keep-all;overflow-wrap:anywhere;text-align:left}
.kw{position:relative;display:inline-block;white-space:nowrap;padding:0 4px}
.box{position:absolute;left:-8px;right:-8px;top:2px;bottom:2px;border:7px solid #2563eb;border-radius:14px;background:rgba(37,99,235,.08);opacity:0;pointer-events:none}
.big.title{width:960px;text-align:left}
.bignum{line-height:1.05;font-weight:700;color:#7c3aed;margin-bottom:40px}
.card{width:990px;min-height:1180px;display:flex;align-items:center;background:#f1f5f9;border-radius:48px;padding:80px 48px;position:relative;opacity:0;box-shadow:0 14px 0 #cbd5e1}
.card.disc{background:#fef3c7;box-shadow:0 14px 0 #fcd34d;min-height:900px}
.tag{position:absolute;top:-34px;left:48px;background:#7c3aed;color:#fff;font-size:44px;font-weight:700;padding:6px 38px;border-radius:30px}
.stocks{width:990px;height:1400px;display:flex;flex-direction:column;gap:30px}
.lt{font-size:110px;line-height:1.1;font-weight:700;text-align:center;opacity:0}
.lt.ben{color:#15803d}.lt.harm{color:#b91c1c}
.rows{flex:1;display:flex;flex-direction:column;justify-content:center;gap:30px;min-height:0}
.stock{flex:1;max-height:400px;display:flex;align-items:center;gap:36px;border-radius:40px;padding:0 50px;font-weight:700;opacity:0}
.stock.ben{background:#dcfce7;border:6px solid #16a34a}
.stock.harm{background:#fee2e2;border:6px solid #dc2626}
.ck{display:inline-flex;align-items:center;justify-content:center;flex:none;width:120px;height:120px;border-radius:60px;font-size:80px;color:#fff;opacity:0}
.ben .ck{background:#16a34a}.harm .ck{background:#dc2626}
.code{color:#475569;font-weight:400}
.stages{width:990px;height:1400px;display:flex;flex-direction:column;justify-content:center;gap:40px}
.stage{flex:1;max-height:430px;display:flex;align-items:center;gap:36px;background:#eff6ff;border:6px solid #2563eb;border-radius:40px;padding:0 40px;opacity:0}
.sck{background:#16a34a;width:100px;height:100px;border-radius:50px;font-size:68px}
.stxt{display:flex;flex-direction:column;gap:14px}
.when{font-weight:700;color:#1d4ed8;white-space:nowrap}
.desc{line-break:strict;line-height:1.4;font-weight:700;text-wrap:balance;word-break:keep-all;overflow-wrap:anywhere}
#foot{position:absolute;left:0;right:0;top:1830px;text-align:center;font-size:36px;color:#64748b}
'''
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>impact-radar {date}</title>
<style>{CSS}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="1080" data-height="1920" data-start="0" data-duration="{TOTAL:.3f}" data-fps="30">
<div id="hdr"><span class="brand">全球衝擊雷達</span><span class="date">{date}</span></div>
<div id="prog">{chap}</div>
{scenes}
<div id="foot">僅供資訊參考，非投資建議</div>
<audio id="nar" src="assets/all.wav" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="0" data-volume="1"></audio>
</div>
<script src="assets/gsap.min.js"></script>
<script>
const tl = gsap.timeline({{paused:true}});
{chr(10).join(tl)}
window.__timelines = window.__timelines || {{}};
window.__timelines["root"] = tl;
</script>
</body></html>'''
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc)
    SUB.write_captions(outdir, lines, [(starts[k], durs[k], [SUB.clean(l)], k) for k, l in enumerate(lines)], 'v1', TOTAL)
    return TOTAL
