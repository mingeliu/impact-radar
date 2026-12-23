"""新風格（02／05／07／09／19）主題層：沿用 opusvideo 的排版引擎（字寬估算、斷行、縮字，資訊結構不變），
只改配色、單一標頭、背景圖案、卡片樣式，並把進場動畫排成一次一個。不改 opusvideo 本身（01 不受影響）。
對外：build(sid, lines, wav_dir, date, final_text, outdir, src_assets) → 秒數；apply(doc, sid, date, brand, sub) → doc（新趨勢線用）。
任何結構對不上就丟例外，由呼叫端退回 01。"""
import re, html, math
import opusvideo as O

W, H = 1080, 1920
# 鍵＝opusvideo 原色；值的順序：bg, ink, acc, acc_light, acc_dark, sub, gray, card, card_on, card_dim, fin
BASE = ('#121417', '#F4F1E8', '#F2CF1D', '#F8DE4A', '#D8B30C', '#D4B064', '#9aa0aa', '#1B1E23', '#2a2f37', '#16181c', '#1d2128')
def _pal(*v):
    assert len(v) == len(BASE)
    m = {a.lower(): b for a, b in zip(BASE, v)}; m['#242932'] = v[8]; return m

def _svg(body): return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="position:absolute;left:0;top:0">{body}</svg>'
def _line(x1, y1, x2, y2, c, w=2, o=1, extra=''): return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{w}" opacity="{o}" {extra}/>'
def _rect(x, y, w, h, c, o=1): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" opacity="{o}"/>'
def _txt(x, y, s, c, fs, o=1, anchor='start', mono=True, ls=2):
    fam = "'DejaVu Sans Mono','NotoTC',monospace" if mono else "'NotoTC',sans-serif"
    return f'<text x="{x}" y="{y}" fill="{c}" font-size="{fs}" opacity="{o}" text-anchor="{anchor}" letter-spacing="{ls}" font-family="{fam}">{html.escape(s)}</text>'

def _box(x, y, w, h, style, inner=''): return f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;{style}">{inner}</div>'
def _t(x, y, s, fs, c, extra='', w=None):
    ww = f'width:{w}px;' if w else ''
    return f'<div style="position:absolute;left:{x}px;top:{y}px;{ww}font-size:{fs}px;line-height:{round(fs * 1.15)}px;white-space:nowrap;color:{c};{extra}">{html.escape(s)}</div>'
BOLD = '-webkit-text-stroke:2.4px currentColor;'
MONO = "font-family:'DejaVu Sans Mono','NotoTC',monospace;"


# ---------------- 02 財經終端機
def head_terminal(date, brand, sub):
    return (_box(0, 0, W, 196, 'background:#0C1610;box-shadow:inset 0 -3px 0 #FFB000')
            + ''.join(_box(56 + i * 34, 30, 18, 18, f'background:{c};border-radius:9px') for i, c in enumerate(('#FF5F57', '#FEBC2E', '#28C840')))
            + _t(180, 26, 'IMPACT TERMINAL ‹GO›', 22, '#4ADE80', MONO + 'letter-spacing:3px')
            + _t(56, 76, '> ' + brand, 62, '#FFB000', BOLD) + _box(56 + 62 * (len(brand) + 1) + 8, 88, 28, 54, 'background:#FFB000')
            + _t(624, 30, date, 28, '#D6F5DC', MONO + 'text-align:right', 400) + _t(624, 100, sub, 24, '#4ADE80', 'text-align:right;letter-spacing:2px', 400))
def decor_terminal():
    s = ''.join(_line(0, y, W, y, '#4ADE80', 1, .07) for y in range(200, H, 48)) + ''.join(_line(x, 196, x, H, '#4ADE80', 1, .05) for x in range(0, W + 1, 135))
    s += _txt(56, 236, 'TWSE  2330  2317  2454  2382  3711  6669  2881  2412', '#4ADE80', 20, .45)
    for i in range(20): s += _txt(20, 300 + i * 68, f'{i + 1:02d}', '#4ADE80', 18, .28)
    s += _rect(0, 1760, W, 160, '#0C1610') + _line(0, 1760, W, 1760, '#FFB000', 2, .8)
    s += _txt(56, 1822, '$ impact --market TW --scan global', '#4ADE80', 30, .75) + _txt(56, 1872, 'STATUS: LIVE FEED · AI DIGEST', '#FFB000', 24, .6)
    return _svg(s)

# ---------------- 05 雷達掃描
def head_radar(date, brand, sub):
    c, r = 122, 70
    s = ''.join(f'<circle cx="{c}" cy="100" r="{rr}" fill="none" stroke="#2EF2A6" stroke-width="3" opacity=".85"/>' for rr in (r, 46, 22))
    s += f'<path d="M{c} 100 L{c} 30 A{r} {r} 0 0 1 {c + 61} 65 Z" fill="#2EF2A6" opacity=".45"/><circle cx="{c + 26}" cy="78" r="7" fill="#E6FFF7"/>'
    return (_box(0, 0, W, 200, '', f'<svg width="{W}" height="200" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(224, 48, brand, 68, '#E6FFF7', BOLD) + _t(226, 140, sub, 24, '#2EF2A6', 'letter-spacing:4px')
            + _t(624, 70, date, 30, '#7FD8C4', MONO + 'text-align:right', 400) + _box(56, 196, 968, 3, 'background:#2EF2A6;opacity:.6'))
def decor_radar():
    cx, cy, R = 540, 1010, 900
    s = ''.join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#2EF2A6" stroke-width="2" opacity=".17"/>' for r in range(150, 1051, 150))
    for a in range(0, 360, 30): s += _line(cx, cy, round(cx + R * 1.2 * math.cos(math.radians(a))), round(cy + R * 1.2 * math.sin(math.radians(a))), '#2EF2A6', 1, .13)
    for i in range(10):   # 靜態掃描扇形（漸淡）
        a0, a1 = math.radians(-70 + i * 4), math.radians(-70 + (i + 1) * 4)
        s += f'<path d="M{cx} {cy} L{cx + R * math.cos(a0):.0f} {cy + R * math.sin(a0):.0f} A{R} {R} 0 0 1 {cx + R * math.cos(a1):.0f} {cy + R * math.sin(a1):.0f} Z" fill="#2EF2A6" opacity="{.015 + i * .014:.3f}"/>'
    for x, y, r in ((948, 250, 9), (40, 700, 7), (1040, 1180, 10), (30, 1560, 8), (900, 1800, 12), (720, 1880, 7)):
        s += f'<circle cx="{x}" cy="{y}" r="{r}" fill="#2EF2A6" opacity=".8"/><circle cx="{x}" cy="{y}" r="{r * 3}" fill="none" stroke="#2EF2A6" opacity=".35"/>'
    s += _txt(56, 1822, 'SCANNING · GLOBAL IMPACT → TAIWAN', '#2EF2A6', 26, .55)
    return _svg(s)

# ---------------- 07 雜誌封面
def head_magazine(date, brand, sub):
    n = len(brand); fs = 124 if n > 4 else 132
    return (_box(0, 0, W, 204, 'background:#D6231F')
            + _t(0, 22, brand, fs, '#FFFFFF', BOLD + 'text-align:center;letter-spacing:10px', W)
            + _box(56, 166, 968, 2, 'background:#FFFFFF;opacity:.7')
            + _t(56, 172, sub, 22, '#FFFFFF', 'letter-spacing:5px') + _t(624, 172, date + ' 號', 22, '#FFFFFF', 'text-align:right;letter-spacing:3px', 400))
def decor_magazine():
    s = _line(36, 224, 1044, 224, '#17140F', 6) + _line(36, 236, 1044, 236, '#17140F', 2)
    s += _line(28, 224, 28, 1748, '#17140F', 2, .5) + _line(1052, 224, 1052, 1748, '#17140F', 2, .5)
    s += _rect(56, 1760, 968, 6, '#17140F')
    x = 56
    for i, w in enumerate((6, 2, 2, 8, 4, 2, 6, 2, 10, 2, 4, 4, 2, 8, 2, 6, 4, 2, 2, 8, 6, 2, 4)):
        s += _rect(x, 1784, w, 72, '#17140F'); x += w + 5
    s += _txt(1024, 1826, 'SPECIAL REPORT', '#D6231F', 44, 1, 'end', False, 4) + _txt(1024, 1872, '台股影響 · 封面故事', '#17140F', 28, .85, 'end', False, 4)
    return _svg(s)

# ---------------- 09 紅黑警報
def _hazard(y, h):
    return _rect(0, y, W, h, '#FF2A2A') + ''.join(f'<path d="M{x} {y} h40 l-{h} {h} h-40 Z" fill="#0B0506"/>' for x in range(0, W + h + 80, 80))
def head_alert(date, brand, sub):
    tri = f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{_hazard(0, 26)}<path d="M108 46 L164 148 L52 148 Z" fill="#FF2A2A"/><rect x="101" y="80" width="14" height="36" fill="#FFF4F0"/><rect x="101" y="124" width="14" height="13" fill="#FFF4F0"/>{_rect(0, 170, W, 30, "#B30F0F")}</svg>'
    return (_box(0, 0, W, 204, '', tri) + _t(196, 56, brand, 74, '#FFF4F0', BOLD)
            + _t(624, 70, date, 32, '#FFB4A8', MONO + 'text-align:right', 400)
            + _t(56, 172, 'ALERT  衝擊警報', 22, '#FFF4F0', 'letter-spacing:4px') + _t(624, 172, sub, 22, '#FFF4F0', 'text-align:right;letter-spacing:3px', 400))
def decor_alert():
    s = f'<path d="M540 560 L1150 1620 L-70 1620 Z" fill="none" stroke="#FF2A2A" stroke-width="46" opacity=".10"/>'
    s += _rect(0, 204, 14, 1556, '#FF2A2A', .85) + _rect(1066, 204, 14, 1556, '#FF2A2A', .85) + _hazard(1760, 56) + _rect(0, 1816, W, 104, '#B30F0F')
    s += _txt(540, 1884, '警戒  WARNING  警戒  WARNING', '#FFF4F0', 36, .9, 'middle', True, 3)
    return _svg(s)

# ---------------- 19 K線盤面
def _candles(x0, x1, mid, amp, step, o, seed=7):
    s, px, v = '', x0, 0.0
    pts = []
    while px < x1:
        seed = (seed * 1103515245 + 12345) % 2147483648; d = ((seed >> 16) % 201 - 92) / 100.0
        op = v; v = max(-1.0, min(1.0, v + d * .38)); cl = v
        yo, yc = mid - op * amp, mid - cl * amp; up = cl >= op; c = '#FF4D4F' if up else '#2FC56B'
        top, h = min(yo, yc), max(6, abs(yo - yc))
        s += _line(px + step * .35, round(top - amp * .12), px + step * .35, round(top + h + amp * .12), c, 3, o) + _rect(px, round(top), round(step * .7), round(h), c, o)
        pts.append(f'{px + step * .35:.0f},{(yo + yc) / 2 + amp * .2:.0f}'); px += step
    return s + f'<polyline points="{" ".join(pts)}" fill="none" stroke="#F5C451" stroke-width="3" opacity="{min(1, o * 1.6):.2f}"/>'
def head_kline(date, brand, sub):
    k = f'<svg width="{W}" height="200" style="position:absolute;left:0;top:0">{_candles(700, 1020, 138, 40, 27, .95, 11)}</svg>'
    return (_box(0, 0, W, 200, 'background:#161B23;box-shadow:inset 0 -3px 0 #F5C451', k)
            + _t(56, 36, brand, 72, '#EEF2F7', BOLD) + _t(58, 138, sub + ' · 盤面', 24, '#F5C451', 'letter-spacing:4px')
            + _t(624, 30, date, 30, '#EEF2F7', MONO + 'text-align:right', 400))
def decor_kline():
    s = ''.join(_line(0, y, W, y, '#8FA0B8', 1, .10, 'stroke-dasharray="6 8"') for y in range(300, 1760, 160)) + ''.join(_line(x, 200, x, 1760, '#8FA0B8', 1, .08) for x in range(135, W, 135))
    s += _candles(10, 1070, 1000, 520, 44, .13)
    s += _rect(0, 1760, W, 160, '#161B23') + _candles(30, 1060, 1850, 56, 30, .75, 3)
    return _svg(s)


# 卡片／字幕條樣式（只用 color／background／box-shadow／radius，不改幾何，避免版面位移）
THEMES = {
    '02': dict(pal=_pal('#050A07', '#D6F5DC', '#FFB000', '#FFCB52', '#B87F00', '#4ADE80', '#8A9A90', '#0C1610', '#163020', '#0A120D', '#0C1610'),
               head=head_terminal, decor=decor_terminal,
               css='.card,.row{border-radius:0;box-shadow:inset 0 0 0 2px rgba(74,222,128,.45)}.strap{background:#0C1610!important;box-shadow:inset 0 0 0 4px #FFB000}.strap .tx{color:#D6F5DC!important}.strap .end{background:#FFB000}.tab{border-radius:0}.ok{border-radius:0}'),
    '05': dict(pal=_pal('#02120F', '#E6FFF7', '#2EF2A6', '#8FFFD0', '#12B77A', '#7FD8C4', '#8FA8A2', '#07241E', '#0E3A30', '#051A16', '#07241E'),
               head=head_radar, decor=decor_radar,
               css='.card{border-radius:36px;box-shadow:inset 0 0 0 3px rgba(46,242,166,.40)}.row{border-radius:52px}.strap{border-radius:40px;background:#07241E!important;box-shadow:inset 0 0 0 4px #2EF2A6}.strap .tx{color:#E6FFF7!important}.strap .end{display:none}.tab{border-radius:28px 28px 0 0}'),
    '07': dict(pal=_pal('#F3EDE0', '#17140F', '#D6231F', '#E8433F', '#A81815', '#6B5320', '#55606B', '#FFFDF7', '#FBE9C9', '#E9E4DA', '#FFFDF7'),
               head=head_magazine, decor=decor_magazine,
               css='.card{border-radius:0;box-shadow:inset 0 0 0 2px #17140F,12px 12px 0 #17140F}.row{border-radius:0;box-shadow:inset 0 0 0 2px #17140F}.strap{box-shadow:12px 12px 0 #D6231F}.strap .end{background:#D6231F}.tab{border-radius:0}.src{opacity:1}'),
    '09': dict(pal=_pal('#0B0506', '#FFF4F0', '#FF2A2A', '#FF6B5E', '#B30F0F', '#FFB4A8', '#C9BDBD', '#1C0B0D', '#3A1216', '#141011', '#1C0B0D'),
               head=head_alert, decor=decor_alert,
               css='.card{border-radius:0;box-shadow:inset 0 0 0 3px rgba(255,42,42,.55)}.row{border-radius:0}.strap{background:#B30F0F!important;box-shadow:inset 0 0 0 5px #FFF4F0}.strap .tx{color:#FFF4F0!important}.strap .end{background:#0B0506}'),
    '19': dict(pal=_pal('#0E1116', '#EEF2F7', '#FF4D4F', '#FF7A7C', '#C9363A', '#F5C451', '#2FC56B', '#161B23', '#243042', '#12201A', '#161B23'),
               head=head_kline, decor=decor_kline,
               css='.card{border-radius:4px;box-shadow:inset 0 0 0 2px #2b3444}.strap{background:#161B23!important;box-shadow:inset 0 0 0 3px #F5C451}.strap .tx{color:#EEF2F7!important}.strap .end{background:#F5C451}.tab{background:#F5C451}'),
}

STEP = 0.46          # opusvideo.js 進場動畫 0.45s；間隔 >= 它＝一次只動一個

def serialize(doc):
    """每個場景內的卡片進場／打勾排成佇列（過場帶掃過後才開始），不同時動。"""
    parts = re.split(r'(?=<div class="scene" data-t0=)', doc)
    for i, seg in enumerate(parts):
        m = re.match(r'<div class="scene" data-t0="([\d.]+)" data-t1="([\d.]+)"', seg)
        if not m: continue
        t0, t1 = float(m.group(1)), float(m.group(2))
        hits = sorted(re.finditer(r' data-(?:t|tick)="([\d.]+)"', seg), key=lambda h: float(h.group(1)))
        if not hits: continue
        lo, hi = t0 + 0.2, t1 - 0.45; step = min(STEP, max(0.0, hi - lo) / max(1, len(hits) - 1))
        prev, new = None, {}
        for j, h in enumerate(hits):
            v = min(float(h.group(1)), hi - (len(hits) - 1 - j) * step)
            v = max(v, lo if prev is None else prev + step); new[h.start(1)] = (h.end(1), f'{v:.2f}'); prev = v
        for s in sorted(new, reverse=True): e, v = new[s]; seg = seg[:s] + v + seg[e:]
        parts[i] = seg
    return ''.join(parts)

def _sub1(doc, old, new, what):
    if old not in doc: raise ValueError(f'主題套用失敗：找不到 {what}')
    return doc.replace(old, new)

def apply(doc, sid, date, brand='全球衝擊雷達', sub='AI NEWS · 台股影響'):
    th = THEMES[sid]; pal = th['pal']
    # 1 單次掃描換色（避免連鎖取代）
    doc = re.sub('|'.join(map(re.escape, pal)), lambda m: pal[m.group(0).lower()], doc, flags=re.I)
    rgb = lambda h: ','.join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    for a, b in (('212,176,100', pal['#d4b064']), ('242,207,29', pal['#f2cf1d'])): doc = doc.replace(f'rgba({a}', f'rgba({rgb(b)}')
    # 2 時間軸線改靜態、字幕條改直接切換（不與卡片同時動）
    doc = re.sub(r'height:0px;(background:#[0-9A-Fa-f]{6})"([^>]*?) data-grow="[\d.]+,[\d.]+,(\d+)"', r'height:\3px;\1"\2', doc)
    doc = _sub1(doc, "outP=last?0:P(t,b-.01,.3),vis=t>=a-.001&&(last||t<b+.3)", "outP=0,vis=t>=a-.001&&(last||t<b-.001)", '字幕條程式')
    doc = _sub1(doc, "const inP=first?1:ob(P(t,a,.35)),", "const inP=1,", '字幕條進場程式')
    doc = serialize(doc)
    # 3 背景、樣式、單一標頭
    doc = _sub1(doc, '<div class="fins"></div>', '<div class="fins">' + th['decor']() + '</div>', '背景層')
    bg = pal['#121417']
    doc = _sub1(doc, '</style>', f'\n.fins{{background:{bg}}}\n#root>.abs{{display:none}}\n#st-head{{position:absolute;left:0;top:0;width:1080px;height:204px;z-index:50;overflow:hidden}}\n{th["css"]}\n</style>', 'style')
    return _sub1(doc, '<div id="wipeband">', f'<div id="st-head">{th["head"](date, brand, sub)}</div>\n<div id="wipeband">', '過場層')

def build(sid, lines, wav_dir, date, final_text, outdir, src_assets):
    if sid not in THEMES: raise ValueError(f'風格 {sid} 尚無模板')
    total = O.build(lines, wav_dir, date, final_text, outdir, src_assets)
    p = f'{outdir}/index.html'; doc = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(apply(doc, sid, date))
    return total
