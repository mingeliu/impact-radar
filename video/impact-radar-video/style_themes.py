"""新風格（02～30）主題層：沿用 opusvideo 的排版引擎（字寬估算、斷行、縮字，資訊結構不變），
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


# ---------------- 03 報紙頭版
SERIF = "font-family:'DejaVu Serif','NotoTC',serif;"
def head_newspaper(date, brand, sub):
    return (_box(0, 0, W, 204, 'background:#E4E1D8')
            + _box(36, 12, 1008, 3, 'background:#111111')
            + _t(56, 21, 'THE IMPACT DAILY', 22, '#111111', SERIF + 'letter-spacing:4px') + _t(624, 21, date, 24, '#111111', SERIF + 'text-align:right;letter-spacing:2px', 400)
            + _t(0, 50, brand, 104, '#111111', BOLD + 'text-align:center;letter-spacing:22px;text-indent:22px', W)
            + _box(36, 171, 1008, 6, 'background:#111111') + _box(36, 180, 1008, 2, 'background:#111111')
            + _t(0, 182, '頭版 ‧ ' + sub, 19, '#111111', 'text-align:center;letter-spacing:5px', W))
def decor_newspaper():
    s = _line(28, 222, 28, 1748, '#111111', 2, .55) + _line(1052, 222, 1052, 1748, '#111111', 2, .55) + _line(40, 222, 40, 1748, '#111111', 1, .25) + _line(1040, 222, 1040, 1748, '#111111', 1, .25)
    s += _line(36, 232, 1044, 232, '#111111', 2) + _line(36, 1760, 1044, 1760, '#111111', 6) + _line(36, 1770, 1044, 1770, '#111111', 2)
    for col in range(3):   # 版面下方的假內文欄
        x = 56 + col * 250
        for i in range(8): s += _rect(x, 1790 + i * 15, 226 if i % 4 != 3 else 150, 6, '#111111', .28)
        s += _line(x + 238, 1784, x + 238, 1906, '#111111', 1, .5)
    s += _rect(812, 1788, 212, 116, '#111111') + _txt(918, 1850, '號外', '#E4E1D8', 52, 1, 'middle', False, 10) + _txt(918, 1886, 'EXTRA', '#E4E1D8', 24, 1, 'middle', True, 8)
    return _svg(s)

# ---------------- 04 極簡白
def head_minimal(date, brand, sub):
    return (_box(0, 0, W, 204, 'background:#FFFFFF') + _box(56, 62, 14, 84, 'background:#1F5BFF')
            + _t(96, 54, brand, 62, '#111418', BOLD) + _t(98, 130, sub, 22, '#6B7280', 'letter-spacing:5px')
            + _t(624, 68, date, 30, '#111418', 'text-align:right;letter-spacing:3px', 400) + _box(56, 192, 968, 2, 'background:#E5E7EB'))
def decor_minimal():
    s = _rect(56, 1776, 968, 2, '#E5E7EB') + _rect(56, 1776, 120, 6, '#1F5BFF')
    s += _txt(56, 1838, 'GLOBAL EVENTS → TAIWAN STOCKS', '#9CA3AF', 24, 1, 'start', False, 6)
    return _svg(s)

# ---------------- 11 工程藍圖
def head_blueprint(date, brand, sub):
    frame = (_rect(0, 0, W, 204, '#0E3A6E') + '<rect x="36" y="22" width="1008" height="164" fill="none" stroke="#EAF4FF" stroke-width="3"/>'
             + _line(668, 22, 668, 186, '#EAF4FF', 2) + _line(668, 104, 1044, 104, '#EAF4FF', 2) + _line(36, 138, 668, 138, '#EAF4FF', 2))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{frame}</svg>')
            + _t(60, 45, brand, 62, '#EAF4FF', BOLD) + _t(60, 150, sub, 21, '#7FE0FF', 'letter-spacing:4px')
            + _t(690, 34, 'DATE 出圖日', 18, '#A9CBEF', 'letter-spacing:3px') + _t(690, 62, date, 30, '#EAF4FF', MONO)
            + _t(690, 116, 'DWG NO. TW-IMPACT', 18, '#A9CBEF', MONO) + _t(690, 146, 'SCALE 1:1  SHEET A', 18, '#A9CBEF', MONO))
def decor_blueprint():
    s = ''.join(_line(0, y, W, y, '#EAF4FF', 1, .16 if y % 200 == 0 else .07) for y in range(200, H, 40))
    s += ''.join(_line(x, 204, x, H, '#EAF4FF', 1, .16 if x % 200 == 0 else .07) for x in range(20, W, 40))
    def dim(x, y0, y1): return _line(x, y0, x, y1, '#7FE0FF', 2, .8) + ''.join(f'<path d="M{x} {y} l-7 {d} h14 Z" fill="#7FE0FF" opacity=".8"/>' for y, d in ((y0, 18), (y1, -18))) + _line(x - 14, y0, x + 14, y0, '#7FE0FF', 2, .8) + _line(x - 14, y1, x + 14, y1, '#7FE0FF', 2, .8)
    s += dim(28, 250, 1740) + dim(1052, 250, 1740)
    s += _rect(0, 1760, W, 160, '#0E3A6E') + '<rect x="36" y="1772" width="1008" height="120" fill="none" stroke="#EAF4FF" stroke-width="3"/>' + _line(700, 1772, 700, 1892, '#EAF4FF', 2)
    s += _txt(60, 1822, 'PROJECT: GLOBAL IMPACT → TAIWAN', '#EAF4FF', 26, .9) + _txt(60, 1866, 'DRAWN BY: AI DIGEST · REV. DAILY', '#A9CBEF', 22, .9)
    s += f'<circle cx="780" cy="1832" r="34" fill="none" stroke="#7FE0FF" stroke-width="2"/>' + _line(732, 1832, 828, 1832, '#7FE0FF', 2) + _line(780, 1784, 780, 1880, '#7FE0FF', 2) + _txt(1020, 1842, '藍圖', '#EAF4FF', 48, 1, 'end', False, 10)
    return _svg(s)

# ---------------- 12 黑金
GOLD = '#D9AE4E'
def _diamond(x, y, r, o=1): return f'<path d="M{x} {y - r} L{x + r} {y} L{x} {y + r} L{x - r} {y} Z" fill="{GOLD}" opacity="{o}"/>'
def head_blackgold(date, brand, sub):
    s = ('<defs><linearGradient id="bg12" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2A2110"/><stop offset="1" stop-color="#120E08"/></linearGradient></defs>'
         + f'<rect x="0" y="0" width="{W}" height="204" fill="url(#bg12)"/><rect x="36" y="16" width="1008" height="172" fill="none" stroke="{GOLD}" stroke-width="3"/>'
         + f'<rect x="46" y="26" width="988" height="152" fill="none" stroke="{GOLD}" stroke-width="1"/>' + _diamond(120, 90, 20) + _diamond(960, 90, 20) + _diamond(154, 90, 8) + _diamond(926, 90, 8))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(0, 40, brand, 80, '#F0CF7A', BOLD + 'text-align:center;letter-spacing:12px;text-indent:12px', W)
            + _t(64, 140, sub, 20, GOLD, 'letter-spacing:4px') + _t(616, 140, date, 24, '#F6EBCB', MONO + 'text-align:right;letter-spacing:4px', 400))
def decor_blackgold():
    s = _rect(0, 204, 8, H - 204, GOLD) + _rect(W - 8, 204, 8, H - 204, GOLD) + _line(22, 222, 22, 1746, GOLD, 2, .6) + _line(1058, 222, 1058, 1746, GOLD, 2, .6)
    for y in range(300, 1700, 280): s += _diamond(22, y, 10) + _diamond(1058, y, 10)
    s += _line(36, 1760, 1044, 1760, GOLD, 3) + _line(36, 1772, 1044, 1772, GOLD, 1)
    for i in range(13):   # 裝飾藝術放射扇
        a = math.radians(180 + i * 15); s += _line(540, 1920, round(540 + 140 * math.cos(a)), round(1920 + 140 * math.sin(a)), GOLD, 2, .8)
    for r in (50, 96, 140): s += f'<path d="M{540 - r} 1920 A{r} {r} 0 0 1 {540 + r} 1920" fill="none" stroke="{GOLD}" stroke-width="3" opacity=".85"/>'
    s += _txt(56, 1860, 'PREMIUM BRIEF', GOLD, 26, .9, 'start', False, 6) + _txt(1024, 1860, '台股影響 · 精選', GOLD, 26, .9, 'end', False, 6)
    return _svg(s)

# ---------------- 18 機場看板
def _flaps(x, y, s, w, h, fs, fg='#FFC400', bg='#101113', gap=4):
    out = ''
    for i, ch in enumerate(s):
        if ch == ' ': continue
        out += _box(x + i * (w + gap), y, w, h, f'background:{bg};border-radius:6px', _t(0, (h - round(fs * 1.15)) // 2, ch, fs, fg, MONO + 'text-align:center', w) + _box(0, h // 2 - 1, w, 2, 'background:#000000;opacity:.75'))
    return out
def head_airport(date, brand, sub):
    plane = '<path d="M92 34 c6 0 10 8 10 18 v22 l48 30 v14 l-48 -15 v30 l16 12 v11 l-26 -8 -26 8 v-11 l16 -12 v-30 l-48 15 v-14 l48 -30 v-22 c0 -10 4 -18 10 -18 Z" fill="#111111"/>'
    return (_box(0, 0, W, 204, 'background:#FFC400', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{plane}</svg>')
            + _t(184, 20, brand, 68, '#111111', BOLD) + _t(186, 102, sub, 22, '#111111', 'letter-spacing:4px')
            + _t(724, 32, 'DEPARTURES', 30, '#111111', BOLD + MONO + 'text-align:right', 300) + _t(724, 80, '國際衝擊看板', 26, '#111111', 'text-align:right;letter-spacing:4px', 300)
            + _box(0, 134, W, 70, 'background:#24272B') + _flaps(56, 141, date, 42, 56, 36) + _flaps(724, 141, 'ON TIME', 38, 56, 34, '#FFFFFF', gap=5))
def decor_airport():
    s = ''.join(_line(0, y, W, y, '#000000', 3, .55) + _line(0, y + 3, W, y + 3, '#FFFFFF', 1, .06) for y in range(300, 1760, 96))
    s += _rect(0, 204, 12, 1556, '#FFC400', .9) + _rect(W - 12, 204, 12, 1556, '#24272B')
    s += _rect(0, 1760, W, 160, '#24272B') + _rect(0, 1760, W, 6, '#FFC400')
    for i, ch in enumerate('NOW BOARDING'):
        if ch != ' ': x = 56 + i * 50; s += f'<rect x="{x}" y="1794" width="46" height="68" rx="6" fill="#101113"/>' + _txt(x + 23, 1842, ch, '#FFFFFF', 40, 1, 'middle', True, 0) + _line(x, 1828, x + 46, 1828, '#000000', 2)
    s += _rect(736, 1794, 288, 68, '#FFC400') + _txt(880, 1842, 'GATE  TW ›', '#111111', 36, 1, 'middle', True, 1)
    s += _txt(56, 1900, 'TRANSFER: GLOBAL → TAIWAN', '#8B929B', 22, 1)
    return _svg(s)

# ---------------- 06 霓虹夜
def _neon(c): return f'text-shadow:0 0 6px {c},0 0 18px {c},0 0 36px {c};'
def head_neon(date, brand, sub):
    tube = (f'<rect x="36" y="18" width="1008" height="168" rx="30" fill="none" stroke="#FF3DAE" stroke-width="14" opacity=".25"/>'
            f'<rect x="36" y="18" width="1008" height="168" rx="30" fill="none" stroke="#FF8FD0" stroke-width="4"/>')
    return (_box(0, 0, W, 204, 'background:#12082A', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{tube}</svg>')
            + _t(0, 34, brand, 80, '#FFF0FA', BOLD + _neon('#FF3DAE') + 'text-align:center;letter-spacing:12px;text-indent:12px', W)
            + _t(66, 138, sub, 22, '#35E8FF', _neon('#1AA7C4') + 'letter-spacing:4px') + _t(614, 138, date, 26, '#35E8FF', MONO + _neon('#1AA7C4') + 'text-align:right;letter-spacing:3px', 400))
def decor_neon():
    s = ''
    for i, h in enumerate((150, 260, 190, 330, 220)):   # 左右兩側的樓影（只在邊緣）
        y = 1760 - h
        s += _rect(i * 9, y, 9, h, '#35E8FF', .28 - i * .04) + _rect(W - (i + 1) * 9, y + 40, 9, h - 40, '#FF3DAE', .30 - i * .04)
    for k in range(9): y = 1760 - int(1560 * (k / 9) ** 1.0); s += _line(0, y, W, y, '#7A3CFF', 1, .12)
    s += _rect(0, 1760, W, 160, '#12082A') + _line(0, 1760, W, 1760, '#35E8FF', 14, .25) + _line(0, 1760, W, 1760, '#35E8FF', 4)
    for x in range(-1080, 2161, 180): s += _line(540 + (x - 540) * .25, 1764, x, 1920, '#FF3DAE', 2, .65)
    for y in (1778, 1800, 1832, 1878): s += _line(0, y, W, y, '#FF3DAE', 2, .55)
    return _svg(s)

# ---------------- 13 夜市招牌
def _bulbs(x0, x1, y, step=36, r=7):
    return ''.join(f'<circle cx="{x}" cy="{y}" r="{r * 2}" fill="#FFD21F" opacity=".22"/><circle cx="{x}" cy="{y}" r="{r}" fill="#FFF3B0"/>' for x in range(x0, x1 + 1, step))
def head_market(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#2A0906') + '<rect x="24" y="14" width="1032" height="176" rx="18" fill="#C8170D" stroke="#FFD21F" stroke-width="6"/>'
         + _bulbs(48, 1032, 30) + _bulbs(48, 1032, 176, r=5))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(56, 40, brand, 78, '#FFE55C', BOLD + 'text-shadow:5px 5px 0 #5A0804;letter-spacing:4px')
            + _t(58, 132, sub, 21, '#FFF6E0', 'letter-spacing:4px')
            + _box(726, 56, 296, 98, 'background:#FFF1C2;border-radius:10px', _t(0, 10, '今日開張', 34, '#B3130B', BOLD + 'text-align:center;letter-spacing:6px', 296) + _t(0, 56, date, 28, '#2A0906', MONO + 'text-align:center', 296)))
def _lantern(x, y):
    return (_line(x, y - 56, x, y - 30, '#FFD21F', 3) + f'<ellipse cx="{x}" cy="{y}" rx="22" ry="30" fill="#D8231A"/><ellipse cx="{x}" cy="{y}" rx="10" ry="30" fill="none" stroke="#FFD21F" stroke-width="2" opacity=".8"/>'
            + _rect(x - 12, y - 34, 24, 7, '#FFD21F') + _rect(x - 12, y + 27, 24, 7, '#FFD21F') + _line(x, y + 34, x, y + 58, '#FFD21F', 3))
def decor_market():
    s = ''.join(_line(x, 204, x, 1760, '#FFD21F', 2, .05) for x in range(90, W, 90))
    for y in (340, 640, 940, 1240, 1540): s += _lantern(27, y) + _lantern(1053, y + 120)
    s += _rect(0, 1760, W, 160, '#2A0906')
    for i, (lab, c, fg) in enumerate((('熱炒台股', '#FFD21F', '#B3130B'), ('現點現報', '#C8170D', '#FFF6E0'), ('每日開市', '#0E7A55', '#FFF6E0'))):
        x = 36 + i * 342; s += f'<rect x="{x}" y="1776" width="324" height="124" rx="12" fill="{c}" stroke="#FFF1C2" stroke-width="4"/>' + _txt(x + 162, 1858, lab, fg, 52, 1, 'middle', False, 8)
    s += _bulbs(30, 1050, 1760, 40, 5)
    return _svg(s)

# ---------------- 14 漫畫分鏡
def _dots(x0, y0, x1, y1, step, r, c, o, fade=False):
    out = ''
    for j, y in enumerate(range(y0, y1 + 1, step)):
        rr = r * (1 - (y - y0) / max(1, y1 - y0) * .7) if fade else r
        out += ''.join(f'<circle cx="{x}" cy="{y}" r="{rr:.1f}" fill="{c}" opacity="{o}"/>' for x in range(x0 + (j % 2) * step // 2, x1 + 1, step))
    return out
def head_comic(date, brand, sub):
    burst = ' '.join(f'{900 + (150 if i % 2 == 0 else 112) * math.cos(math.radians(i * 15)):.0f},{100 + (96 if i % 2 == 0 else 68) * math.sin(math.radians(i * 15)):.0f}' for i in range(24))
    s = (_rect(0, 0, W, 204, '#FFD93B') + _dots(12, 10, 700, 190, 22, 5, '#F29F05', .7)
         + f'<polygon points="{burst}" fill="#FFFFFF" stroke="#111111" stroke-width="5"/>' + _rect(0, 194, W, 10, '#111111'))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(48, 36, brand, 84, '#111111', BOLD + 'text-shadow:6px 6px 0 #FFFFFF')
            + _box(50, 140, 460, 40, 'background:#111111', _t(14, 6, sub, 22, '#FFFFFF', 'letter-spacing:4px'))
            + _t(770, 56, '快報！', 52, '#E02B16', BOLD + 'text-align:center', 260) + _t(770, 124, date, 24, '#111111', MONO + 'text-align:center', 260))
def decor_comic():
    s = '<rect x="18" y="222" width="1044" height="1524" fill="none" stroke="#111111" stroke-width="8"/>'
    s += _dots(36, 1560, 1044, 1736, 26, 6, '#1A56C4', .13)
    s += _rect(0, 1760, W, 160, '#FFFDF5')
    s += '<rect x="18" y="1768" width="640" height="138" fill="#1A56C4" stroke="#111111" stroke-width="8"/>' + _dots(40, 1786, 640, 1890, 24, 5, '#FFFFFF', .22)
    s += '<rect x="678" y="1768" width="384" height="138" fill="#FFD93B" stroke="#111111" stroke-width="8"/>'
    s += _txt(48, 1858, '下回預告：台股怎麼走？', '#FFFFFF', 42, 1, 'start', False, 2) + _txt(870, 1862, 'TO BE CONT.', '#111111', 40, 1, 'middle', False, 2)
    return _svg(s)

# ---------------- 16 像素電玩
PIXEL = {   # 20x20 點陣（自 Noto Sans CJK TC 取樣），每列 5 個十六進位字元
    '全': '000000000007e0007f0001980030c0060601c0383801e6fff6006000060000600006001fff8006000060000600006007fffe',
    '球': '0000000040000d87e0cc7e0c419ffe180c0180c018cc67eccc3c6ec186f8180f0181f0183d01eed87fccc718c6000c2003c0',
    '衝': '000000800018fc03273e7060063fc04c600186001bffe326cc73fccd26cc526cc13fcc1060c13fcc1060c1060c17fcc1303c',
    '擊': '00000040007fdf8041983f91e3fa003f800041fc7fd98248f0249f83ff8e3fff8006003fff800600006007fffe0060000600',
    '雷': '00000000003fffc00600006007fffe606066e676616c6036c01f670000001fff818618186181fff81861818618186181fff8',
    '達': '00000200803008011ffc18180001807fffe1c4301863031ffe30180600807dffc0c180081801bffe180803c0803708063ffe',
    '新': '00000040000401c061f87fd80119801198019180131807fdfe06198061987fd9806198069983699826d18667184631806218',
    '趨': '000000c1000c3000c3fe7f6060ced60c3f40c0847fbbc0470004300243fe27e0627e9624696343f47c1847c73c4fffe43ffe',
    '勢': '0000004040040403f840041f87fc4c1b0cc33fcc440cc3f8fc041af07f0e7fa0600600006003fff800c08018180f0187c0f0',
}
def _bitmap(x, y, s, px, c, gap=4):
    out = ''
    for i, ch in enumerate(s):
        v = PIXEL[ch]; ox = x + i * (20 * px + gap)
        for r in range(20):
            bits = int(v[r * 5:r * 5 + 5], 16)
            out += ''.join(_rect(ox + k * px, y + r * px, px, px, c) for k in range(20) if bits >> (19 - k) & 1)
    return out
_HEART = ('0110110', '1111111', '1111111', '0111110', '0011100', '0001000')
def _sprite(x, y, rows, px, c): return ''.join(_rect(x + k * px, y + r * px, px, px, c) for r, row in enumerate(rows) for k, b in enumerate(row) if b == '1')
def head_pixel(date, brand, sub):
    px = 5; wd = len(brand) * (20 * px + 4) - 4; x = 48
    s = _rect(0, 0, W, 204, '#26267A') + _rect(0, 196, W, 8, '#5CFF7A')
    if all(ch in PIXEL for ch in brand): s += _bitmap(x + 5, 37, brand, px, '#B0207A') + _bitmap(x, 32, brand, px, '#FFFFFF'); title = ''
    else: title = _t(x, 40, brand, 76, '#FFFFFF', BOLD)
    for i in range(3): s += _sprite(880 + i * 52, 46, _HEART, 6, '#FF4D6D')
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" shape-rendering="crispEdges" style="position:absolute;left:0;top:0">{s}</svg>') + title
            + _t(48, 150, sub, 22, '#5CD6FF', 'letter-spacing:4px') + _t(624, 104, 'STAGE ' + date, 26, '#5CFF7A', MONO + 'text-align:right', 400))
def decor_pixel():
    s, seed = '', 5
    for i in range(90):
        seed = (seed * 1103515245 + 12345) % 2147483648; x = (seed >> 8) % 134 * 8
        seed = (seed * 1103515245 + 12345) % 2147483648; y = 216 + (seed >> 8) % 190 * 8
        s += _rect(x, y, 8, 8, ('#FFFFFF', '#5CD6FF', '#FF4D9D')[i % 3], .28)
    s += _rect(0, 1760, W, 160, '#8A3B12')
    for r in range(4):
        for x in range(-(r % 2) * 45, W, 90): s += _rect(x + 3, 1784 + r * 34, 84, 28, '#C4621F')
    s += _rect(0, 1760, W, 20, '#5CFF7A') + ''.join(_rect(x, 1780, 16, 8, '#5CFF7A') for x in range(0, W, 48))
    s += _rect(230, 1814, 620, 72, '#05051C') + _txt(540, 1864, 'PRESS START ▶ TW', '#FFFFFF', 44, 1, 'middle', True, 4)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" shape-rendering="crispEdges" style="position:absolute;left:0;top:0">{s}</svg>'

# ---------------- 28 包浩斯
def head_bauhaus(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#F2EBDA') + '<circle cx="104" cy="96" r="60" fill="#D5321F"/>' + _rect(836, 0, 122, 122, '#1D4E9E')
         + '<path d="M958 122 L1080 122 L1019 0 Z" fill="#F2B705"/>' + _rect(958, 122, 122, 70, '#D5321F') + _rect(0, 192, W, 12, '#141414') + _rect(836, 122, 122, 70, '#141414'))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(196, 40, brand, 80, '#141414', BOLD) + _t(198, 144, sub, 22, '#141414', 'letter-spacing:6px')
            + _t(580, 144, date, 26, '#141414', MONO + 'text-align:right', 236))
def decor_bauhaus():
    s = '<circle cx="1080" cy="760" r="300" fill="#F2B705" opacity=".13"/><path d="M0 1760 L0 1300 A460 460 0 0 1 460 1760 Z" fill="#1D4E9E" opacity=".09"/>'
    s += _rect(0, 204, 22, 520, '#1D4E9E') + _rect(0, 724, 22, 320, '#F2B705') + _rect(0, 1044, 22, 716, '#D5321F') + _line(1052, 240, 1052, 1736, '#141414', 4)
    s += _rect(0, 1760, W, 160, '#141414') + _rect(0, 1772, 270, 148, '#D5321F') + '<circle cx="135" cy="1846" r="54" fill="#F2EBDA"/>'
    s += _rect(270, 1772, 270, 148, '#F2B705') + '<path d="M325 1900 L405 1790 L485 1900 Z" fill="#141414"/>' + _rect(540, 1772, 270, 148, '#1D4E9E') + _rect(620, 1790, 110, 110, '#F2EBDA')
    s += _rect(810, 1772, 270, 148, '#F2EBDA') + _txt(945, 1864, 'FORM·DATA', '#141414', 36, 1, 'middle', False, 3)
    return _svg(s)

# ---------------- 08 筆記本
def head_notebook(date, brand, sub):
    s = _rect(0, 0, W, 204, '#2F5D8C') + _rect(36, 30, 1008, 174, '#FBF8EE') + ''.join(_line(36, y, 1044, y, '#9FC0E0', 2, .8) for y in (142, 186)) + _line(172, 30, 172, 204, '#E2574C', 3)
    for x in range(70, 1040, 62):   # 線圈
        s += f'<circle cx="{x}" cy="42" r="9" fill="#1B2A3A"/><rect x="{x - 6}" y="4" width="12" height="40" rx="6" fill="#D9DEE4" stroke="#5A6673" stroke-width="2"/>'
    s += '<path d="M70 92 l13 27 30 4 -22 21 6 30 -27 -15 -27 15 6 -30 -22 -21 30 -4 Z" fill="#F2B705"/>'
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(196, 60, brand, 72, '#1F2A44', BOLD) + _t(198, 152, sub, 22, '#A8321F', 'letter-spacing:4px')
            + _box(770, 68, 250, 52, 'background:#FFE879;transform:rotate(-2deg)', _t(0, 10, date, 28, '#1F2A44', MONO + 'text-align:center', 250)))
def decor_notebook():
    s = ''.join(_line(0, y, W, y, '#7FA8D0', 2, .30) for y in range(262, 1760, 56)) + _line(42, 204, 42, 1760, '#E2574C', 3, .7)
    for y in range(300, 1760, 180): s += f'<circle cx="20" cy="{y}" r="11" fill="#C9C3B2" stroke="#8A8470" stroke-width="2"/>'
    s += _rect(0, 1760, W, 160, '#2F5D8C')
    for i, (lab, c) in enumerate((('重點筆記', '#FFE879'), ('台股影響', '#FBF8EE'), ('記得複習', '#FFC2B8'))):
        x = 56 + i * 330; s += _rect(x, 1786, 308, 134, c) + _rect(x + 104, 1774, 100, 26, '#FFFFFF', .6) + _txt(x + 154, 1868, lab, '#1F2A44', 48, 1, 'middle', False, 8)
    return _svg(s)

# ---------------- 10 粉彩卡片
def head_pastel(date, brand, sub):
    s = ('<defs><linearGradient id="bg10" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFC9DA"/><stop offset=".55" stop-color="#E4D4FF"/><stop offset="1" stop-color="#C6ECE0"/></linearGradient></defs>'
         + f'<rect width="{W}" height="204" fill="url(#bg10)"/><circle cx="1010" cy="30" r="90" fill="#FFFFFF" opacity=".35"/><circle cx="640" cy="196" r="56" fill="#FFFFFF" opacity=".3"/>'
         + '<rect x="28" y="22" width="1024" height="160" rx="54" fill="#FFFFFF" opacity=".78"/>')
    for x, y, c in ((88, 74, '#FF9DBB'), (122, 108, '#B79CF5'), (80, 130, '#8FD8BF')): s += f'<circle cx="{x}" cy="{y}" r="24" fill="{c}"/>'
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(176, 42, brand, 70, '#3B2F4A', BOLD) + _t(178, 134, sub, 22, '#7A4FD0', 'letter-spacing:4px')
            + _box(760, 70, 256, 56, 'background:#FFE3EC;border-radius:28px', _t(0, 12, date, 28, '#8E2F54', MONO + 'text-align:center', 256)))
def decor_pastel():
    s = ''
    for x, y, r, c in ((1060, 330, 130, '#C6ECE0'), (20, 620, 100, '#E4D4FF'), (1070, 1010, 90, '#FFE1B8'), (10, 1330, 140, '#C9E4FF'), (1050, 1660, 120, '#FFC9DA')):
        s += f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity=".75"/>'
    for i, (x, y) in enumerate(((30, 300), (1048, 560), (28, 960), (1052, 1320), (34, 1690))): s += f'<circle cx="{x}" cy="{y}" r="12" fill="{("#FF9DBB", "#B79CF5", "#8FD8BF")[i % 3]}"/>'
    for i, (lab, c) in enumerate((('今日重點', '#FFC9DA'), ('台股影響', '#E4D4FF'), ('輕鬆看懂', '#C6ECE0'))):
        x = 36 + i * 342; s += f'<rect x="{x}" y="1782" width="324" height="112" rx="56" fill="{c}"/>' + _txt(x + 162, 1855, lab, '#3B2F4A', 46, 1, 'middle', False, 6)
    return _svg(s)

# ---------------- 15 等高線地圖
def _contours(cx, cy, n, step, o, seed):
    s = ''
    for k in range(1, n + 1):
        pts = []
        for i in range(72):
            a = math.radians(i * 5)
            r = k * step * (1 + .17 * math.sin(3 * a + seed + k * .21) + .09 * math.sin(5 * a + seed * 2 - k * .17))
            pts.append(f'{cx + r * math.cos(a):.0f},{cy + r * math.sin(a):.0f}')
        s += f'<polygon points="{" ".join(pts)}" fill="none" stroke="#9A7440" stroke-width="{4 if k % 4 == 0 else 2}" opacity="{o * (1.6 if k % 4 == 0 else 1):.2f}"/>'
    return s
def head_contour(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#1E5A42') + ''.join(f'<ellipse cx="900" cy="150" rx="{r * 2}" ry="{r}" fill="none" stroke="#BFE3C6" stroke-width="2" opacity=".28" transform="rotate(-12 900 150)"/>' for r in range(24, 170, 24))
         + _rect(0, 196, W, 8, '#E8A13C') + '<path d="M100 40 L132 140 L100 118 L68 140 Z" fill="#FFF7E0"/><path d="M100 40 L100 118 L68 140 Z" fill="#E8A13C"/>')
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(88, 148, 'N', 30, '#FFF7E0', BOLD + MONO) + _t(172, 40, brand, 74, '#FFF7E0', BOLD) + _t(174, 140, sub, 22, '#F6C56B', 'letter-spacing:4px')
            + _t(724, 50, date, 30, '#FFF7E0', MONO + 'text-align:right', 300) + _t(724, 96, '23.5°N 121.0°E', 22, '#BFE3C6', MONO + 'text-align:right', 300))
def decor_contour():
    s = _contours(1010, 420, 14, 34, .24, 1) + _contours(60, 1420, 17, 36, .24, 4) + _contours(760, 1700, 6, 34, .2, 2)
    s += ''.join(_line(x, 204, x, 1760, '#3F6E8C', 1, .16) for x in range(180, W, 180)) + ''.join(_line(0, y, W, y, '#3F6E8C', 1, .16) for y in range(384, 1760, 180))
    s += _rect(0, 1760, W, 160, '#1E5A42') + _rect(0, 1760, W, 8, '#E8A13C')
    for i in range(6): s += _rect(56 + i * 66, 1806, 66, 22, '#FFF7E0' if i % 2 == 0 else '#E8A13C')
    s += _txt(56, 1876, '比例尺 0 ─ 500 km', '#FFF7E0', 26, .9, 'start', False, 2) + _txt(1024, 1832, '衝擊地形圖', '#FFF7E0', 46, 1, 'end', False, 8) + _txt(1024, 1882, 'GLOBAL → TAIWAN', '#F6C56B', 26, 1, 'end', True, 3)
    return _svg(s)

# ---------------- 17 水墨
def _seal(x, y, w, h): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#B02A1E"/><rect x="{x + 6}" y="{y + 6}" width="{w - 12}" height="{h - 12}" rx="4" fill="none" stroke="#F6EFE0" stroke-width="2"/>'
def head_ink(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#E7E1D2')
         + '<path d="M28 58 C160 20 330 40 520 30 C690 22 800 38 872 30 L846 52 L884 60 L852 84 L878 112 C760 134 640 122 500 134 C340 146 190 128 40 142 L62 112 L24 96 Z" fill="#161614"/>'
         + '<path d="M870 38 l40 -6 M880 72 l52 -4 M872 118 l34 4 M60 154 C260 146 420 158 560 148" stroke="#161614" stroke-width="5" opacity=".45" fill="none"/>'
         + _seal(918, 40, 108, 108) + _line(36, 200, 1044, 200, '#161614', 3, .7))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(80, 40, brand, 74, '#F6EFE0', BOLD + 'letter-spacing:10px')
            + _t(918, 52, '衝擊', 34, '#F6EFE0', BOLD + 'text-align:center', 108) + _t(918, 96, '台股', 34, '#F6EFE0', BOLD + 'text-align:center', 108)
            + _t(60, 164, sub, 22, '#2B2A26', 'letter-spacing:5px') + _t(624, 164, date, 24, '#2B2A26', MONO + 'text-align:right;letter-spacing:3px', 400))
def decor_ink():
    s = ''
    for x, y, r in ((1040, 360, 120), (30, 900, 90), (1060, 1300, 140)):   # 暈染墨點
        for k in (1.0, .72, .46): s += f'<circle cx="{x}" cy="{y}" r="{r * k:.0f}" fill="#161614" opacity=".035"/>'
    s += '<path d="M0 1760 L0 1560 C90 1520 130 1440 210 1500 C280 1560 330 1610 420 1600 C520 1590 560 1680 660 1700 C760 1690 830 1560 920 1530 C990 1500 1030 1570 1080 1550 L1080 1760 Z" fill="#161614" opacity=".10"/>'
    s += '<path d="M0 1760 L0 1680 C120 1650 190 1700 300 1690 C430 1680 520 1745 660 1735 C800 1725 880 1660 980 1670 L1080 1700 L1080 1760 Z" fill="#161614" opacity=".22"/>'
    for y in range(330, 700, 92):   # 左緣竹節與竹葉
        s += _line(18, y, 18, y + 84, '#161614', 9, .5) + f'<path d="M20 {y + 20} q17 -3 20 24 q-15 -5 -20 -24 Z" fill="#161614" opacity=".5"/>'
    s += _rect(0, 1760, W, 160, '#161614') + _txt(56, 1866, '觀天下 · 知台股', '#F6EFE0', 52, 1, 'start', False, 10) + _seal(912, 1784, 112, 112) + _txt(968, 1858, '墨', '#F6EFE0', 58, 1, 'middle', False, 0)
    return _svg(s)

# ---------------- 27 郵票明信片
def _airmail(y, h):
    return _rect(0, y, W, h, '#FFFBF0') + ''.join(f'<path d="M{x} {y} h34 l-{h} {h} h-34 Z" fill="{("#C0392B", "#1E4E8C")[i % 2]}"/>' for i, x in enumerate(range(0, W + h + 60, 60)))
def head_postcard(date, brand, sub):
    holes = ''.join(f'<circle cx="{x}" cy="{y}" r="7" fill="#F3E9D2"/>' for x in range(792, 1041, 31) for y in (38, 188)) + ''.join(f'<circle cx="{x}" cy="{y}" r="7" fill="#F3E9D2"/>' for x in (792, 1040) for y in range(68, 189, 30))
    s = (_rect(0, 0, W, 204, '#F3E9D2') + _airmail(0, 24) + '<rect x="792" y="38" width="248" height="150" fill="#1E4E8C"/>' + holes
         + '<rect x="808" y="54" width="216" height="118" fill="none" stroke="#FFFBF0" stroke-width="3"/>'
         + '<circle cx="740" cy="128" r="54" fill="none" stroke="#8C2F27" stroke-width="3" opacity=".55"/><circle cx="740" cy="128" r="42" fill="none" stroke="#8C2F27" stroke-width="2" opacity=".55"/>'
         + ''.join(f'<path d="M662 {y} q20 -10 40 0 t40 0 t40 0 t40 0" fill="none" stroke="#8C2F27" stroke-width="3" opacity=".45"/>' for y in (170, 182))
         + _line(36, 196, 640, 196, '#2B2420', 2, .5))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(48, 50, brand, 76, '#2B2420', BOLD) + _t(50, 154, sub, 21, '#1E4E8C', 'letter-spacing:4px')
            + _t(808, 70, 'TAIWAN 郵票', 24, '#FFFBF0', 'text-align:center;letter-spacing:2px', 216) + _t(808, 118, date, 28, '#FFE9A8', MONO + 'text-align:center', 216))
def decor_postcard():
    s = _rect(14, 222, 1052, 1520, '#FFFBF0', .35) + '<rect x="14" y="222" width="1052" height="1520" fill="none" stroke="#2B2420" stroke-width="2" opacity=".35"/>'
    s += _airmail(1760, 26) + _rect(0, 1786, W, 134, '#F3E9D2')
    s += _txt(56, 1850, 'POST CARD', '#2B2420', 50, 1, 'start', True, 6) + _txt(56, 1896, 'PAR AVION · 航空郵件', '#1E4E8C', 28, 1, 'start', False, 4)
    s += ''.join(_line(640, y, 1024, y, '#2B2420', 2, .5) for y in (1832, 1868, 1904)) + _txt(648, 1826, '寄自世界 → 台灣股市', '#8C2F27', 30, 1, 'start', False, 2)
    return _svg(s)

# ---------------- 20 衛星雲圖
def _clouds(cx, cy, R, o):
    s = ''
    for arm in range(3):
        for i in range(26):
            a = arm * 2.094 + i * .2; r = 16 + i * R / 27
            s += f'<ellipse cx="{cx + r * math.cos(a):.0f}" cy="{cy + r * math.sin(a):.0f}" rx="{20 + i * 3}" ry="{9 + i}" fill="#FFFFFF" opacity="{o * (1 - i / 34):.3f}" transform="rotate({math.degrees(a) + 100:.0f} {cx + r * math.cos(a):.0f} {cy + r * math.sin(a):.0f})"/>'
    return s + f'<circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="#FFFFFF" stroke-width="5" opacity="{o * 3:.2f}"/>'
def head_satellite(date, brand, sub):
    sat = ''.join(_rect(x, 72, 44, 60, '#3D8BE0') + _line(x + 15, 72, x + 15, 132, '#BFE3FF', 2) + _line(x + 29, 72, x + 29, 132, '#BFE3FF', 2) + _line(x, 102, x + 44, 102, '#BFE3FF', 2) for x in (34, 146))
    s = (_rect(0, 0, W, 204, '#16426F') + sat + _line(78, 102, 146, 102, '#E8EEF5', 6) + '<rect x="92" y="80" width="40" height="44" rx="6" fill="#FFB02E"/>'
         + '<path d="M96 140 Q112 162 128 140 Z" fill="#E8EEF5"/><path d="M100 168 q12 10 24 0 M90 180 q22 18 44 0" fill="none" stroke="#7FD4FF" stroke-width="3"/>' + _rect(0, 198, W, 6, '#7FD4FF'))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(220, 42, brand, 72, '#F2F8FF', BOLD) + _t(222, 140, sub + ' · 衛星觀測', 22, '#7FD4FF', 'letter-spacing:4px')
            + _t(724, 52, date, 30, '#F2F8FF', MONO + 'text-align:right', 300) + _t(724, 100, 'SAT-IR  10.4μm', 22, '#FFB02E', MONO + 'text-align:right', 300))
def decor_satellite():
    s = ''.join(f'<path d="M0 {y} Q540 {y - 90} 1080 {y}" fill="none" stroke="#7FD4FF" stroke-width="2" opacity=".16"/>' for y in range(340, 1800, 180))
    s += ''.join(f'<path d="M{x} 204 Q{540 + (x - 540) * 1.35:.0f} 980 {x} 1760" fill="none" stroke="#7FD4FF" stroke-width="2" opacity=".16"/>' for x in range(90, W, 180))
    for d in ('M0 420 L90 450 L150 540 L110 640 L170 720 L120 820 L40 860 L0 960 Z', 'M1080 1180 L990 1220 L960 1330 L1010 1420 L940 1500 L990 1620 L1080 1660 Z',
              'M870 1560 L912 1590 L900 1680 L866 1734 L846 1660 Z'):
        s += f'<path d="{d}" fill="#3E7A5A" opacity=".35" stroke="#BFE3C6" stroke-width="3"/>'
    s += _clouds(1000, 420, 330, .17) + _clouds(70, 1400, 300, .13)
    s += _rect(0, 1760, W, 160, '#16426F') + _rect(0, 1760, W, 5, '#7FD4FF')
    for i, c in enumerate(('#2C6FB7', '#35B6C9', '#5CCB6A', '#F2CF1D', '#FF8A2E', '#E5453B')): s += _rect(56 + i * 70, 1800, 70, 24, c)
    s += _txt(56, 1876, '雲頂溫度 COLD → WARM', '#F2F8FF', 26, .9) + _txt(1024, 1836, '衛星雲圖', '#F2F8FF', 48, 1, 'end', False, 8) + _txt(1024, 1886, '23.5°N 121.0°E · LIVE', '#FFB02E', 26, 1, 'end', True, 2)
    return _svg(s)

# ---------------- 21 復古電視
BARS = ('#E8E4D8', '#E6C83A', '#3FBFC4', '#4DB15A', '#B9559E', '#D2503F', '#3A62B5')
def _bars(y, h): return ''.join(_rect(i * W / 7, y, W / 7 + 1, h, c) for i, c in enumerate(BARS))
def head_tv(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#8A4F28') + ''.join(f'<path d="M0 {y} C270 {y - 14} 540 {y + 16} 1080 {y - 6}" fill="none" stroke="#5E3216" stroke-width="3" opacity=".5"/>' for y in range(14, 190, 22))
         + '<rect x="28" y="20" width="700" height="162" rx="42" fill="#143D3A" stroke="#E9D9B4" stroke-width="8"/>'
         + '<rect x="750" y="20" width="302" height="162" rx="18" fill="#E9D9B4"/>'
         + ''.join(f'<circle cx="{x}" cy="128" r="34" fill="#4A2A16" stroke="#B98A4A" stroke-width="6"/>' + _line(x, 128, x + dx, 104, '#FFF3D6', 6) for x, dx in ((826, 14), (976, -18)))
         + ''.join(_line(878, y, 924, y, '#8A4F28', 5) for y in range(108, 160, 12)) + _bars(194, 10))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(70, 44, brand, 72, '#FFF3D6', BOLD) + _t(72, 138, sub + ' · CH 07', 22, '#FFB13B', 'letter-spacing:4px')
            + _t(750, 40, date, 30, '#4A2A16', MONO + 'text-align:center', 302))
def decor_tv():
    s = ''.join(_line(0, y, W, y, '#9FE6C8', 2, .07) for y in range(210, 1760, 12))
    s += ''.join(f'<rect x="{i}" y="{204 + i}" width="{W - 2 * i}" height="{1556 - 2 * i}" rx="70" fill="none" stroke="#9FE6C8" stroke-width="2" opacity="{o}"/>' for i, o in ((20, .35), (30, .18)))
    s += _rect(0, 204, 14, 1556, '#8A4F28') + _rect(1066, 204, 14, 1556, '#8A4F28')
    s += _bars(1760, 46) + _rect(0, 1806, W, 114, '#8A4F28')
    for x in range(56, 480, 22): s += f'<rect x="{x}" y="1826" width="10" height="74" rx="5" fill="#4A2A16"/>'
    s += _txt(1024, 1868, '懷舊頻道', '#FFF3D6', 48, 1, 'end', False, 10) + _txt(1024, 1904, 'ON AIR · LIVE FROM TAIWAN', '#FFE2A8', 24, 1, 'end', True, 2)
    return _svg(s)

# ---------------- 22 便利貼牆
def _pin(x, y, c): return f'<circle cx="{x + 4}" cy="{y + 6}" r="13" fill="#000000" opacity=".22"/><circle cx="{x}" cy="{y}" r="13" fill="{c}"/><circle cx="{x - 4}" cy="{y - 4}" r="4" fill="#FFFFFF" opacity=".75"/>'
def _note(x, y, w, h, c, rot, o=1): return f'<g transform="rotate({rot} {x + w / 2} {y + h / 2})" opacity="{o}"><rect x="{x + 6}" y="{y + 8}" width="{w}" height="{h}" fill="#000000" opacity=".16"/><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/></g>'
def head_sticky(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#9C6B3F') + _note(34, 26, 640, 154, '#FFF27A', -1) + _note(716, 34, 320, 66, '#FFB7C9', 2) + _note(724, 118, 312, 66, '#BDEBFF', -2)
         + _pin(354, 36, '#D2372B') + _pin(876, 32, '#2F6FD0') + _pin(748, 134, '#2E9E5B'))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(64, 54, brand, 74, '#2A2118', BOLD) + _t(66, 146, sub, 22, '#A3150E', 'letter-spacing:4px')
            + _t(716, 52, date, 28, '#2A2118', MONO + 'text-align:center', 320) + _t(724, 134, '今日便利貼', 26, '#123A6B', BOLD + 'text-align:center;letter-spacing:4px', 312))
def decor_sticky():
    s, seed = '', 5
    for i in range(900):   # 軟木顆粒（固定亂數）
        seed = (seed * 1103515245 + 12345) % 2147483648; x = (seed >> 8) % W
        seed = (seed * 1103515245 + 12345) % 2147483648; y = 204 + (seed >> 8) % 1556
        s += f'<circle cx="{x}" cy="{y}" r="{2 + i % 4}" fill="{("#8A5A2E", "#F0D3A4", "#A8743F")[i % 3]}" opacity=".45"/>'
    for x, y, c, r, pc in ((-50, 300, '#BDEBFF', 8, '#D2372B'), (1038, 640, '#FFF27A', -7, '#2F6FD0'), (-56, 1020, '#FFB7C9', -6, '#2E9E5B'), (1040, 1380, '#C8F2A8', 6, '#D2372B'), (-44, 1620, '#FFF27A', 5, '#2F6FD0')):
        s += _note(x, y, 96, 100, c, r) + _pin(34 if x < 0 else 1052, y + 14, pc)
    s += _rect(0, 1760, W, 160, '#9C6B3F')
    for i, (lab, c) in enumerate((('待辦清單', '#FFF27A'), ('台股影響', '#FFB7C9'), ('別忘了看', '#BDEBFF'))):
        x = 44 + i * 342; s += _note(x, 1786, 308, 112, c, (-2, 1.5, -1)[i]) + _pin(x + 154, 1790, ('#D2372B', '#2F6FD0', '#2E9E5B')[i]) + _txt(x + 154, 1864, lab, '#2A2118', 46, 1, 'middle', False, 8)
    return _svg(s)

# ---------------- 23 工業銘牌
def _rivet(x, y, r=11): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#8B949C" stroke="#3A4046" stroke-width="3"/><circle cx="{x - r // 3}" cy="{y - r // 3}" r="{r // 3}" fill="#F4F7F9"/>'
def head_plate(date, brand, sub):
    s = ('<defs><linearGradient id="al23" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E3E7EA"/><stop offset=".5" stop-color="#AEB6BD"/><stop offset="1" stop-color="#CDD3D8"/></linearGradient></defs>'
         + f'<rect width="{W}" height="204" fill="url(#al23)"/>' + ''.join(_line(0, y, W, y, '#FFFFFF' if y % 8 else '#5F676E', 1, .3) for y in range(3, 204, 5))
         + '<rect x="30" y="22" width="1020" height="160" rx="12" fill="none" stroke="#2B2F33" stroke-width="5"/>' + _line(706, 22, 706, 182, '#2B2F33', 3) + _line(706, 102, 1050, 102, '#2B2F33', 3)
         + ''.join(_rivet(x, y) for x in (54, 682, 1026) for y in (46, 158)) + _rect(0, 196, W, 8, '#FFC21A'))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(84, 40, brand, 72, '#1C2024', BOLD + 'text-shadow:0 2px 0 #F4F7F9') + _t(86, 136, sub, 22, '#33383D', 'letter-spacing:5px')
            + _t(728, 32, 'MFG. DATE 製造日期', 18, '#33383D', 'letter-spacing:2px') + _t(728, 60, date, 30, '#1C2024', MONO)
            + _t(728, 112, 'TYPE  TW-IMPACT', 18, '#33383D', MONO) + _t(728, 142, 'RATED 台股規格', 20, '#33383D', 'letter-spacing:2px'))
def decor_plate():
    s = ''.join(_line(0, y, W, y, '#FFFFFF', 1, .05 if y % 12 else .1) for y in range(206, 1760, 6))
    s += _rect(0, 204, 22, 1556, '#4A525A') + _rect(1058, 204, 22, 1556, '#4A525A') + ''.join(_rivet(x, y, 8) for x in (11, 1069) for y in range(250, 1750, 150))
    s += _rect(0, 1760, W, 160, '#B9C0C6') + ''.join(f'<path d="M{x} 1760 h30 l-22 22 h-30 Z" fill="#1C2024"/>' for x in range(0, W + 60, 60)) + _rect(0, 1782, W, 3, '#1C2024')
    s += ''.join(_rivet(x, y) for x in (30, 1050) for y in (1812, 1892))
    s += _txt(64, 1840, 'SERIAL No. GLOBAL→TW', '#1C2024', 30, 1) + _txt(64, 1888, 'INSPECTED · AI DIGEST · QC PASS', '#33383D', 24, 1) + _txt(1010, 1866, '工業銘牌', '#1C2024', 52, 1, 'end', False, 10)
    return _svg(s)

# ---------------- 26 交通號誌
def head_traffic(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#FFD100') + '<rect x="18" y="18" width="1044" height="168" rx="22" fill="none" stroke="#17181A" stroke-width="6"/>'
         + '<rect x="42" y="30" width="78" height="144" rx="24" fill="#26292E"/>'
         + ''.join(f'<circle cx="81" cy="{y}" r="19" fill="{c}"/>' for y, c in ((58, '#FF4438'), (102, '#FFB400'), (146, '#2FD46E')))
         + '<rect x="752" y="44" width="284" height="116" rx="14" fill="#0B6B43" stroke="#FFFFFF" stroke-width="5"/>')
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(148, 42, brand, 72, '#17181A', BOLD) + _t(150, 138, sub + ' · 路況', 22, '#17181A', 'letter-spacing:4px')
            + _t(752, 58, date, 30, '#FFFFFF', MONO + 'text-align:center', 284) + _t(752, 108, '前方注意 →', 26, '#FFFFFF', BOLD + 'text-align:center;letter-spacing:3px', 284))
def decor_traffic():
    s = _rect(14, 204, 8, 1556, '#FFD100', .9) + _rect(26, 204, 8, 1556, '#FFD100', .9) + ''.join(_rect(1056, y, 8, 80, '#FFFFFF', .7) for y in range(230, 1700, 150))
    s += _rect(0, 1760, W, 160, '#4A4F56') + _rect(0, 1760, W, 8, '#FFD100')
    for x in range(30, W, 96): s += _rect(x, 1786, 54, 56, '#FFFFFF', .92)
    s += _rect(0, 1854, W, 66, '#0B6B43') + _rect(0, 1854, W, 4, '#FFFFFF')
    s += _txt(56, 1900, '國道 1 號 · 全球 → 台股', '#FFFFFF', 34, 1, 'start', False, 4) + _txt(1024, 1900, 'DRIVE SAFE', '#FFD100', 34, 1, 'end', True, 4)
    return _svg(s)

# ---------------- 24 櫻花粉
def _bloom(x, y, r, c='#FF9DBB', o=1):
    p = ''.join(f'<path d="M0 0 C{-r * .75:.1f} {-r * .35:.1f} {-r * .6:.1f} {-r * 1.15:.1f} {-r * .16:.1f} {-r:.1f} L0 {-r * .82:.1f} L{r * .16:.1f} {-r:.1f} C{r * .6:.1f} {-r * 1.15:.1f} {r * .75:.1f} {-r * .35:.1f} 0 0 Z" fill="{c}" transform="rotate({a})"/>' for a in range(0, 360, 72))
    return f'<g transform="translate({x} {y})" opacity="{o}">{p}<circle r="{r * .18:.1f}" fill="#B8325F"/></g>'
def _petal(x, y, r, rot, o=.8): return f'<path transform="translate({x} {y}) rotate({rot})" d="M0 {-r} C{r} {-r * .5:.0f} {r * .5:.0f} {r} 0 {r * .6:.0f} C{-r * .5:.0f} {r} {-r} {-r * .5:.0f} 0 {-r} Z" fill="#FF9DBB" opacity="{o}"/>'
def head_sakura(date, brand, sub):
    s = (_rect(0, 0, W, 204, '#FFC9D9')
         + '<path d="M1090 28 C940 40 860 66 760 40 M930 48 C900 90 850 110 800 112" fill="none" stroke="#6B3A3F" stroke-width="9" stroke-linecap="round"/>'
         + ''.join(_bloom(x, y, r, c) for x, y, r, c in ((768, 40, 30, '#FF8FB1'), (858, 52, 22, '#FFF0F4'), (806, 112, 26, '#FF8FB1'), (1010, 34, 26, '#FFF0F4'), (940, 46, 18, '#FF8FB1')))
         + _bloom(90, 92, 48, '#FF7FA6') + _rect(0, 198, W, 6, '#B8325F'))
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(162, 44, brand, 72, '#4A1830', BOLD) + _t(164, 146, sub + ' · 花見', 22, '#8A2448', 'letter-spacing:4px')
            + _t(624, 136, date, 34, '#4A1830', MONO + 'text-align:right', 400))
def decor_sakura():
    s = ''.join(_petal(x, y, r, a) for x, y, r, a in ((22, 300, 16, 30), (1060, 420, 18, -40), (30, 640, 12, 75), (1052, 800, 14, 15), (24, 1010, 18, -20), (1058, 1190, 12, 60), (28, 1390, 14, -65), (1050, 1540, 18, 35), (34, 1700, 14, 10), (300, 232, 12, 50), (690, 228, 10, -30)))
    s += _bloom(1040, 250, 46, '#FFB3C8', .8) + _bloom(20, 1600, 60, '#FFB3C8', .7)
    s += f'<path d="M0 1810 C200 1750 380 1800 540 1776 C760 1742 900 1800 1080 1762 L1080 1920 L0 1920 Z" fill="#F7AFC4"/>'
    s += ''.join(_petal(x, 1800 + (x * 7) % 34, 13, (x * 13) % 180, .95) for x in range(40, W, 90))
    s += _txt(56, 1892, '櫻花前線 · 全球 → 台股', '#4A1830', 34, 1, 'start', False, 4) + _txt(1024, 1892, 'SAKURA EDITION', '#8A2448', 30, 1, 'end', True, 4)
    return _svg(s)

# ---------------- 25 深海聲納
def _wave(x0, x1, y, amp, step, c, sw, o):
    pts = ' '.join(f'{x},{y + amp * math.sin(x / step) * math.sin(x / (step * 4.3)):.1f}' for x in range(x0, x1 + 1, 6))
    return f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="{sw}" opacity="{o}"/>'
def head_sonar(date, brand, sub):
    s = _rect(0, 0, W, 204, '#06283F') + '<circle cx="62" cy="102" r="14" fill="#35D6FF"/>'
    s += ''.join(f'<path d="M{62 + r * .5:.0f} {102 - r * .866:.0f} A{r} {r} 0 0 1 {62 + r * .5:.0f} {102 + r * .866:.0f}" fill="none" stroke="#35D6FF" stroke-width="7" stroke-linecap="round" opacity="{o}"/>' for r, o in ((34, 1), (56, .7), (78, .4)))
    s += _wave(0, W, 188, 13, 11, '#35D6FF', 3, .9)
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(160, 40, brand, 72, '#E8FAFF', BOLD) + _t(162, 134, sub + ' · 深海探測', 22, '#7FE6FF', 'letter-spacing:4px')
            + _t(624, 62, date, 32, '#9FD8EA', MONO + 'text-align:right', 400))
def decor_sonar():
    s = ''.join(f'<circle cx="540" cy="1960" r="{r}" fill="none" stroke="#35D6FF" stroke-width="3" opacity="{.26 - i * .022:.3f}"/>' for i, r in enumerate(range(260, 1900, 180)))
    for i, y in enumerate(range(260, 1740, 74)):
        s += _line(0, y, 26 if i % 5 == 0 else 14, y, '#7FE6FF', 3, .6)
        if i % 5 == 0: s += _txt(30, y + 6, f'{i * 100}m', '#7FE6FF', 16, .45, 'start', True, 0)
    for x, y, r in ((1050, 330, 9), (1062, 380, 5), (1046, 760, 12), (1064, 812, 6), (1052, 1280, 8), (1040, 1620, 11), (1062, 1668, 5)):
        s += f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="#B8F1FF" stroke-width="2" opacity=".55"/>'
    s += '<path d="M0 1800 L110 1752 L230 1796 L360 1768 L520 1812 L700 1760 L820 1800 L950 1748 L1080 1790 L1080 1920 L0 1920 Z" fill="#0A3A4F"/>'
    s += _wave(0, W, 1836, 24, 14, '#35D6FF', 3, .75)
    s += _txt(56, 1896, 'SONAR PING · 全球 → 台股', '#E8FAFF', 30, .95, 'start', False, 4) + _txt(1024, 1896, 'DEPTH SCAN', '#35D6FF', 28, .95, 'end', True, 4)
    return _svg(s)

# ---------------- 29 森林
def _pine(x, base, w, h, c, o=1):
    return ''.join(f'<path d="M{x} {base - h + i * h * .24:.0f} L{x + w * (.55 + i * .22) / 2:.0f} {base - h * (.52 - i * .24):.0f} L{x - w * (.55 + i * .22) / 2:.0f} {base - h * (.52 - i * .24):.0f} Z" fill="{c}" opacity="{o}"/>' for i in range(3)) + _rect(x - w * .06, round(base - h * .06), round(w * .12), round(h * .06), '#5A3B22', o)
def _leaf(x, y, r, rot, c, o=1): return f'<g transform="translate({x} {y}) rotate({rot})" opacity="{o}"><path d="M0 {-r} C{r * .9:.0f} {-r * .4:.0f} {r * .7:.0f} {r * .6:.0f} 0 {r} C{-r * .7:.0f} {r * .6:.0f} {-r * .9:.0f} {-r * .4:.0f} 0 {-r} Z" fill="{c}"/><line x1="0" y1="{-r * .7:.0f}" x2="0" y2="{r * 1.3:.0f}" stroke="#2C4A22" stroke-width="3"/></g>'
def head_forest(date, brand, sub):
    s = _rect(0, 0, W, 204, '#5A3B22') + ''.join(_line(0, y, W, y, '#3E2816', 4, .8) for y in (50, 150))
    s += ''.join(f'<ellipse cx="1000" cy="100" rx="{r * 1.3:.0f}" ry="{r}" fill="none" stroke="#8C6340" stroke-width="4" opacity=".55"/>' for r in (18, 36, 54, 72))
    s += _leaf(62, 82, 42, -34, '#8FCB5A') + _leaf(106, 118, 34, 38, '#5FA845') + _rect(0, 196, W, 8, '#8FCB5A')
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(160, 42, brand, 72, '#FFF6E3', BOLD) + _t(162, 138, sub + ' · 林間', 22, '#D9EFB0', 'letter-spacing:4px')
            + _t(624, 66, date, 32, '#FFF6E3', MONO + 'text-align:right', 400))
def decor_forest():
    s = ''.join(_pine(x, 1790, 96, h, '#1F4A2E') for x, h in ((20, 300), (1060, 340)))
    s += ''.join(_leaf(x, y, r, a, c, .75) for x, y, r, a, c in ((26, 320, 18, 40, '#8FCB5A'), (1056, 540, 20, -50, '#E8A33D'), (22, 820, 14, 110, '#E8A33D'), (1058, 1010, 16, 25, '#8FCB5A'), (28, 1220, 18, -30, '#8FCB5A'), (1052, 1330, 14, 70, '#E8A33D')))
    s += ''.join(_pine(x, 1850, 110, 96 + (x * 7) % 60, '#2F6B3C') for x in range(30, W + 60, 82))
    s += _rect(0, 1846, W, 74, '#3E2816') + _rect(0, 1846, W, 5, '#8FCB5A')
    s += _txt(56, 1896, '森林觀測站 · 全球 → 台股', '#FFF6E3', 32, 1, 'start', False, 4) + _txt(1024, 1896, 'FOREST LOG', '#D9EFB0', 28, 1, 'end', True, 4)
    return _svg(s)

# ---------------- 30 星圖
def _star(x, y, r, c='#FFF3C4', o=1): return f'<path d="M{x} {y - r} Q{x} {y} {x + r} {y} Q{x} {y} {x} {y + r} Q{x} {y} {x - r} {y} Q{x} {y} {x} {y - r} Z" fill="{c}" opacity="{o}"/>'
def _constellation(pts, o=.7):
    return f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="#9DB4FF" stroke-width="2" opacity="{o * .7:.2f}"/>' + ''.join(_star(x, y, 13, '#FFF3C4', o) for x, y in pts)
def head_stars(date, brand, sub):
    s = _rect(0, 0, W, 204, '#171C45') + ''.join(f'<circle cx="86" cy="100" r="{r}" fill="none" stroke="#E8C872" stroke-width="3" opacity=".85"/>' for r in (58, 40))
    s += ''.join(_line(86 + 40 * math.cos(math.radians(a)), 100 + 40 * math.sin(math.radians(a)), 86 + 58 * math.cos(math.radians(a)), 100 + 58 * math.sin(math.radians(a)), '#E8C872', 2) for a in range(0, 360, 30))
    s += _star(86, 100, 34, '#FFF3C4') + _constellation(((724, 44), (792, 30), (858, 58), (930, 36), (1032, 52)), .9)
    s += _rect(0, 196, W, 3, '#E8C872') + _rect(0, 202, W, 2, '#E8C872', .6)
    return (_box(0, 0, W, 204, '', f'<svg width="{W}" height="204" style="position:absolute;left:0;top:0">{s}</svg>')
            + _t(170, 42, brand, 72, '#F5F0DC', BOLD) + _t(172, 138, sub + ' · 星象', 22, '#E8C872', 'letter-spacing:4px')
            + _t(624, 100, date, 32, '#C9D4FF', MONO + 'text-align:right', 400))
def decor_stars():
    s = ''.join(f'<circle cx="540" cy="980" r="{r}" fill="none" stroke="#9DB4FF" stroke-width="2" opacity=".16" stroke-dasharray="{d}"/>' for r, d in ((420, '2 10'), (610, 'none'), (800, '2 10'), (990, 'none')))
    s += ''.join(_line(540, 980, round(540 + 1100 * math.cos(math.radians(a))), round(980 + 1100 * math.sin(math.radians(a))), '#9DB4FF', 1, .10) for a in range(15, 360, 45))
    seed = 29
    for i in range(150):
        seed = (seed * 1103515245 + 12345) % 2147483648; x = (seed >> 8) % W; seed = (seed * 1103515245 + 12345) % 2147483648; y = 214 + (seed >> 8) % 1690
        s += f'<circle cx="{x}" cy="{y}" r="{1 + i % 3}" fill="#FFFFFF" opacity="{.25 + (i % 4) * .15:.2f}"/>'
    s += _constellation(((24, 330), (44, 420), (20, 520), (40, 600))) + _constellation(((1056, 760), (1036, 860), (1062, 950), (1040, 1040))) + _constellation(((22, 1300), (46, 1420), (24, 1500)))
    s += _rect(0, 1760, W, 160, '#171C45') + _line(0, 1760, W, 1760, '#E8C872', 3) + _constellation(((60, 1812), (200, 1788), (330, 1826), (470, 1796), (610, 1820), (760, 1790), (900, 1816), (1020, 1794)), .95)
    s += _txt(56, 1892, '星圖導航 · 全球 → 台股', '#F5F0DC', 32, 1, 'start', False, 4) + _txt(1024, 1892, 'STAR ATLAS', '#E8C872', 28, 1, 'end', True, 4)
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
    '03': dict(pal=_pal('#E4E1D8', '#111111', '#111111', '#2E2E2E', '#000000', '#4A4030', '#66645E', '#F4F2EB', '#D6D0BC', '#D9D6CC', '#F4F2EB'),
               head=head_newspaper, decor=decor_newspaper,
               css='.card{border-radius:0;box-shadow:inset 0 0 0 2px #111111}.row{border-radius:0;box-shadow:inset 0 0 0 2px #111111}.strap{background:#F4F2EB!important;box-shadow:inset 0 0 0 3px #111111,inset 0 0 0 8px #F4F2EB,inset 0 0 0 10px #111111}.strap .tx{color:#111111!important}.strap .end{display:none}.tab{border-radius:0}.ok{border-radius:0}'),
    '04': dict(pal=_pal('#FFFFFF', '#111418', '#1F5BFF', '#4A7BFF', '#1746C4', '#4B5563', '#9CA3AF', '#F4F5F7', '#E5ECFF', '#FAFAFB', '#FFFFFF'),
               head=head_minimal, decor=decor_minimal,
               css='.card{border-radius:20px;box-shadow:inset 0 0 0 2px #E5E7EB}.row{border-radius:20px}.strap{border-radius:20px;background:#F4F5F7!important}.strap .tx{color:#111418!important}.strap .end{background:#1F5BFF}.tab{border-radius:14px 14px 0 0}'),
    '11': dict(pal=_pal('#0E3A6E', '#EAF4FF', '#7FE0FF', '#B5EEFF', '#49B8DE', '#BFD9F5', '#9DB7D4', '#124478', '#1D5C9C', '#0F3C70', '#124478'),
               head=head_blueprint, decor=decor_blueprint,
               css='.card{border-radius:0;box-shadow:inset 0 0 0 2px rgba(234,244,255,.6)}.row{border-radius:0;box-shadow:inset 0 0 0 2px rgba(234,244,255,.6)}.strap{border-radius:0;background:#0E3A6E!important;box-shadow:inset 0 0 0 4px #EAF4FF}.strap .tx{color:#EAF4FF!important}.strap .end{background:#7FE0FF}.tab{border-radius:0}.ok{border-radius:0}'),
    '12': dict(pal=_pal('#0C0A07', '#F6EBCB', '#D9AE4E', '#F0CF7A', '#9C7726', '#C9A862', '#8F8778', '#18140C', '#2C2413', '#110F0B', '#18140C'),
               head=head_blackgold, decor=decor_blackgold,
               css='.card{border-radius:2px;box-shadow:inset 0 0 0 2px rgba(217,174,78,.65)}.row{border-radius:2px;box-shadow:inset 0 0 0 2px rgba(217,174,78,.65)}.strap{background:#18140C!important;box-shadow:inset 0 0 0 3px #D9AE4E,inset 0 0 0 9px #18140C,inset 0 0 0 10px #D9AE4E}.strap .tx{color:#F6EBCB!important}.strap .end{display:none}.tab{border-radius:0}'),
    '18': dict(pal=_pal('#15171A', '#FFFFFF', '#FFC400', '#FFD84D', '#C99A00', '#F2DC8F', '#8B929B', '#24272B', '#363B41', '#1B1D20', '#24272B'),
               head=head_airport, decor=decor_airport,
               css='.card{border-radius:10px;box-shadow:inset 0 0 0 2px #3A3F45}.row{border-radius:10px}.strap{border-radius:10px;background:#0B0C0E!important;box-shadow:inset 0 0 0 4px #3A3F45}.strap .tx{color:#FFC400!important}.strap .end{background:#FFC400}.tab{border-radius:10px 10px 0 0}#progbar{background:#111111!important}'),
    '06': dict(pal=_pal('#0D0620', '#F8F0FF', '#FF4DB8', '#FF8FD0', '#C41C80', '#35E8FF', '#9A8FB8', '#180D36', '#2D1659', '#120A27', '#180D36'),
               head=head_neon, decor=decor_neon,
               css='.card{border-radius:22px;box-shadow:inset 0 0 0 3px #7A3CFF,0 0 22px rgba(122,60,255,.55)}.row{border-radius:22px;box-shadow:0 0 18px rgba(255,77,184,.35)}.strap{border-radius:22px;background:#12082A!important;box-shadow:inset 0 0 0 4px #35E8FF,inset 0 0 28px rgba(53,232,255,.45)}.strap .tx{color:#F8F0FF!important}.strap .end{display:none}.tab{border-radius:16px 16px 0 0;background:#35E8FF}'),
    '13': dict(pal=_pal('#4A100A', '#FFF6E0', '#FFD21F', '#FFE55C', '#D9A800', '#FFC98A', '#C7A79B', '#6E1A10', '#93271A', '#57140D', '#6E1A10'),
               head=head_market, decor=decor_market,
               css='.card{border-radius:14px;box-shadow:inset 0 0 0 3px #FFD21F,0 10px 0 #2A0906}.row{border-radius:14px;box-shadow:0 6px 0 #2A0906}.strap{border-radius:14px;background:#FFF1C2!important;box-shadow:inset 0 0 0 7px #C8170D}.strap .tx{color:#7A0F08!important}.strap .end{display:none}.tab{border-radius:12px 12px 0 0;background:#FFD21F;color:#7A0F08}'),
    '14': dict(pal=_pal('#FFFDF5', '#111111', '#E02B16', '#F0503C', '#A91D0C', '#1A56C4', '#5F6672', '#FFFFFF', '#FFF0A3', '#F0EEE6', '#FFFFFF'),
               head=head_comic, decor=decor_comic,
               css='.card{border-radius:0;box-shadow:inset 0 0 0 3px #111111,6px 6px 0 #111111}.row{border-radius:0;box-shadow:inset 0 0 0 3px #111111,6px 6px 0 #111111}.strap{border-radius:44px;background:#FFFFFF!important;box-shadow:inset 0 0 0 6px #111111,10px 10px 0 #111111}.strap .tx{color:#111111!important}.strap .end{display:none}.tab{border-radius:0;background:#111111;color:#FFD93B}.ok{box-shadow:0 0 0 3px #111111}'),
    '16': dict(pal=_pal('#10103A', '#FFFFFF', '#5CFF7A', '#9CFFAE', '#2FB84C', '#5CD6FF', '#9A9AC8', '#1E1E5A', '#34348A', '#17174A', '#1E1E5A'),
               head=head_pixel, decor=decor_pixel,
               css='.card{border-radius:0;box-shadow:-6px 0 0 #FFFFFF,6px 0 0 #FFFFFF,0 6px 0 #FFFFFF,0 -6px 0 #FFFFFF}.row{border-radius:0;box-shadow:0 6px 0 #05051C}.strap{border-radius:0;background:#05051C!important;box-shadow:inset 0 0 0 6px #FFFFFF,inset 0 0 0 12px #05051C,inset 0 0 0 16px #5CD6FF}.strap .tx{color:#FFFFFF!important}.strap .end{display:none}.tab{border-radius:0}.ok{border-radius:0}.sym{border-radius:0!important}.dot{border-radius:0!important}'),
    '28': dict(pal=_pal('#F2EBDA', '#141414', '#1D4E9E', '#3B6FC4', '#143872', '#A8261A', '#5E5A52', '#FBF7EC', '#FBDD80', '#E7E0CF', '#FBF7EC'),
               head=head_bauhaus, decor=decor_bauhaus,
               css='.card{border-radius:0;box-shadow:inset 0 0 0 2px #141414,8px 8px 0 #F2B705}.row{border-radius:0 52px 52px 0;box-shadow:inset 0 0 0 3px #141414}.strap{border-radius:0;background:#FBF7EC!important;box-shadow:inset 0 0 0 5px #141414,12px 12px 0 #D5321F}.strap .tx{color:#141414!important}.strap .end{background:#F2B705}.tab{border-radius:0;background:#141414;color:#F2EBDA}'),
    '08': dict(pal=_pal('#FBF8EE', '#1F2A44', '#1F4FBF', '#3D6DDB', '#163A8C', '#A8321F', '#5F6B7A', '#FFFFFF', '#FFF3A8', '#EFEBDD', '#FFFFFF'),
               head=head_notebook, decor=decor_notebook,
               css='.card{border-radius:4px;box-shadow:inset 0 0 0 2px #8FAED0,8px 10px 0 rgba(31,42,68,.14)}.row{border-radius:4px;box-shadow:inset 0 0 0 2px #8FAED0}.strap{border-radius:8px;background:#FFF3A8!important;box-shadow:inset 0 0 0 3px #1F2A44}.strap .tx{color:#1F2A44!important}.strap .end{display:none}.tab{border-radius:0}'),
    '10': dict(pal=_pal('#FFF5F7', '#3B2F4A', '#7A4FD0', '#9A75E0', '#5B35A8', '#A8386A', '#6E6480', '#FFFFFF', '#DDF3E9', '#F6ECF1', '#FFFFFF'),
               head=head_pastel, decor=decor_pastel,
               css='.card{border-radius:40px;box-shadow:inset 0 0 0 4px #FFD3E0,0 12px 28px rgba(122,79,208,.18)}.row{border-radius:52px;box-shadow:inset 0 0 0 3px #E4D4FF}.strap{border-radius:48px;background:#FFFFFF!important;box-shadow:inset 0 0 0 6px #B79CF5,0 10px 24px rgba(122,79,208,.2)}.strap .tx{color:#3B2F4A!important}.strap .end{display:none}.tab{border-radius:24px 24px 0 0}'),
    '15': dict(pal=_pal('#ECE7D0', '#1E2A1C', '#A8480C', '#C86A24', '#7E3406', '#2A6038', '#5F6355', '#F9F6E8', '#F4E2B0', '#E2DDC4', '#F9F6E8'),
               head=head_contour, decor=decor_contour,
               css='.card{border-radius:10px;box-shadow:inset 0 0 0 3px #7A8B5A}.row{border-radius:10px;box-shadow:inset 0 0 0 2px #7A8B5A}.strap{border-radius:10px;background:#F9F6E8!important;box-shadow:inset 0 0 0 5px #1E5A42,inset 0 0 0 9px #F9F6E8,inset 0 0 0 11px #9A7440}.strap .tx{color:#1E2A1C!important}.strap .end{display:none}.tab{border-radius:8px 8px 0 0}'),
    '17': dict(pal=_pal('#EFEADD', '#1A1A18', '#A8261A', '#C4402F', '#7E1C13', '#3F3B32', '#66635A', '#F9F6ED', '#E6DCC3', '#E2DED2', '#F9F6ED'),
               head=head_ink, decor=decor_ink,
               css='.card{border-radius:3px;box-shadow:inset 0 0 0 2px #1A1A18,0 0 0 6px rgba(26,26,24,.08)}.row{border-radius:3px;box-shadow:inset 0 0 0 2px rgba(26,26,24,.7)}.strap{border-radius:3px;background:#F9F6ED!important;box-shadow:inset 0 0 0 4px #1A1A18,inset 0 0 0 10px #F9F6ED,inset 0 0 0 12px #A8261A}.strap .tx{color:#1A1A18!important}.strap .end{display:none}.tab{border-radius:0;background:#1A1A18;color:#F6EFE0}.ok{border-radius:4px}'),
    '20': dict(pal=_pal('#0A2340', '#F2F8FF', '#FFB02E', '#FFCA6B', '#C47F0C', '#7FD4FF', '#93A9C2', '#102E52', '#1D4A7C', '#0C2746', '#102E52'),
               head=head_satellite, decor=decor_satellite,
               css='.card{border-radius:18px;box-shadow:inset 0 0 0 2px rgba(127,212,255,.6)}.row{border-radius:18px;box-shadow:inset 0 0 0 2px rgba(127,212,255,.45)}.strap{border-radius:18px;background:#0C2746!important;box-shadow:inset 0 0 0 4px #7FD4FF}.strap .tx{color:#F2F8FF!important}.strap .end{display:none}.tab{border-radius:14px 14px 0 0}'),
    '21': dict(pal=_pal('#143D3A', '#FFF3D6', '#FFB13B', '#FFC96E', '#C9801A', '#9FE6C8', '#A9BDB4', '#1F524C', '#2F6E64', '#19463F', '#1F524C'),
               head=head_tv, decor=decor_tv,
               css='.card{border-radius:34px;box-shadow:inset 0 0 0 5px #E9D9B4,inset 0 0 36px rgba(0,0,0,.35)}.row{border-radius:34px;box-shadow:inset 0 0 0 3px #E9D9B4}.strap{border-radius:34px;background:#4A2A16!important;box-shadow:inset 0 0 0 6px #E9D9B4}.strap .tx{color:#FFF3D6!important}.strap .end{display:none}.tab{border-radius:22px 22px 0 0}'),
    '22': dict(pal=_pal('#D9B382', '#2A2118', '#A3150E', '#C22A20', '#7C0E09', '#123A6B', '#4E4438', '#FFF7A8', '#FFC4D3', '#F1E3C0', '#FFF7A8'),
               head=head_sticky, decor=decor_sticky,
               css='.card{border-radius:2px;box-shadow:8px 12px 0 rgba(60,35,10,.28)}.row{border-radius:2px;box-shadow:6px 9px 0 rgba(60,35,10,.28)}.strap{border-radius:2px;background:#FFFDF4!important;box-shadow:inset 0 0 0 4px #2A2118,10px 12px 0 rgba(60,35,10,.28)}.strap .tx{color:#2A2118!important}.strap .end{display:none}.tab{border-radius:0}'),
    '23': dict(pal=_pal('#2B2F33', '#F1F3F4', '#FFC21A', '#FFD45C', '#C79200', '#C9D6E0', '#A3ABB2', '#3A4046', '#4E5760', '#32373C', '#3A4046'),
               head=head_plate, decor=decor_plate,
               css='.card{border-radius:8px;box-shadow:inset 0 0 0 2px #AEB6BD,0 6px 0 #15181A}.row{border-radius:8px;box-shadow:inset 0 0 0 3px #AEB6BD}.strap{border-radius:8px;background:#1C2024!important;box-shadow:inset 0 0 0 5px #FFC21A,inset 0 0 0 10px #1C2024,inset 0 0 0 12px #AEB6BD}.strap .tx{color:#F1F3F4!important}.strap .end{display:none}.tab{border-radius:6px 6px 0 0}'),
    '26': dict(pal=_pal('#33373D', '#FFFFFF', '#FFD100', '#FFE04D', '#C9A400', '#FFE89A', '#B4BAC2', '#0B5C3B', '#11804F', '#2A453A', '#0B5C3B'),
               head=head_traffic, decor=decor_traffic,
               css='.card{border-radius:26px;box-shadow:inset 0 0 0 3px #FFFFFF}.row{border-radius:20px;box-shadow:inset 0 0 0 4px #FFFFFF}.strap{border-radius:20px;background:#FFD100!important;box-shadow:inset 0 0 0 6px #17181A}.strap .tx{color:#17181A!important}.strap .end{display:none}.tab{border-radius:14px 14px 0 0;background:#FFD100;color:#17181A}'),
    '27': dict(pal=_pal('#E6D6B4', '#2B2420', '#A82F25', '#C4483C', '#7C1F18', '#1E4E8C', '#665C50', '#FFFBF0', '#FFE9A8', '#EDE1C4', '#FFFBF0'),
               head=head_postcard, decor=decor_postcard,
               css='.card{border-radius:6px;box-shadow:inset 0 0 0 3px #FFFBF0,inset 0 0 0 5px #8A7A5C,8px 10px 0 rgba(43,36,32,.18)}.row{border-radius:6px;box-shadow:inset 0 0 0 2px #8A7A5C}.strap{border-radius:6px;background:#FFFBF0!important;box-shadow:inset 0 0 0 5px #1E4E8C,inset 0 0 0 9px #FFFBF0,inset 0 0 0 13px #C0392B}.strap .tx{color:#2B2420!important}.strap .end{display:none}.tab{border-radius:0}'),
    '24': dict(pal=_pal('#FFE6EE', '#4A1830', '#B81E5B', '#D63A75', '#8E1244', '#7A3E8C', '#7E5C69', '#FFF9FB', '#FFD0DF', '#F8E1E8', '#FFF9FB'),
               head=head_sakura, decor=decor_sakura,
               css='.card{border-radius:30px;box-shadow:inset 0 0 0 2px #F28AAC,0 8px 0 rgba(184,30,91,.14)}.row{border-radius:30px 8px 30px 8px;box-shadow:inset 0 0 0 2px #F28AAC}.strap{border-radius:30px 8px 30px 8px;background:#FFF9FB!important;box-shadow:inset 0 0 0 5px #B81E5B}.strap .tx{color:#4A1830!important}.strap .end{display:none}.tab{border-radius:22px 6px 0 0}'),
    '25': dict(pal=_pal('#031622', '#E8FAFF', '#35D6FF', '#7FE6FF', '#1598BF', '#7FF0D0', '#86A6B5', '#082C41', '#0F4763', '#051F30', '#082C41'),
               head=head_sonar, decor=decor_sonar,
               css='.card{border-radius:6px 40px 6px 40px;box-shadow:inset 0 0 0 2px rgba(53,214,255,.65),inset 0 -18px 40px rgba(53,214,255,.14)}.row{border-radius:6px 40px 6px 40px;box-shadow:inset 0 0 0 2px rgba(53,214,255,.5)}.strap{border-radius:6px 40px 6px 40px;background:#06283F!important;box-shadow:inset 0 0 0 4px #35D6FF}.strap .tx{color:#E8FAFF!important}.strap .end{display:none}.tab{border-radius:6px 30px 0 0}'),
    '29': dict(pal=_pal('#14301F', '#FFF6E3', '#F2B84B', '#FFCF74', '#C08A22', '#BFE38A', '#A8B5A0', '#22472C', '#33623D', '#1B3825', '#22472C'),
               head=head_forest, decor=decor_forest,
               css='.card{border-radius:16px;box-shadow:inset 0 0 0 2px #8C6340,0 8px 0 #0A1A10}.row{border-radius:16px;box-shadow:inset 0 0 0 3px #8C6340}.strap{border-radius:16px;background:#FFF1D2!important;box-shadow:inset 0 0 0 7px #5A3B22}.strap .tx{color:#3E2816!important}.strap .end{display:none}.tab{border-radius:12px 12px 0 0}'),
    '30': dict(pal=_pal('#0B0F2B', '#F5F0DC', '#E8C872', '#F6DC97', '#B5943F', '#B9C6FF', '#9298B8', '#171C45', '#2A3270', '#111535', '#171C45'),
               head=head_stars, decor=decor_stars,
               css='.card{border-radius:12px;box-shadow:inset 0 0 0 2px rgba(157,180,255,.6)}.row{border-radius:52px;box-shadow:inset 0 0 0 2px rgba(157,180,255,.6)}.strap{border-radius:52px;background:#111535!important;box-shadow:inset 0 0 0 3px #E8C872,inset 0 0 0 9px #111535,inset 0 0 0 10px #9DB4FF}.strap .tx{color:#F5F0DC!important}.strap .end{display:none}.tab{border-radius:40px 40px 0 0}'),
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
