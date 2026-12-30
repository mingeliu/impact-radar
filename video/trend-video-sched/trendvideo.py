#!/usr/bin/env python3 -I
"""新趨勢影音（opuscar 版式，四維度四章節）— 試點。沿用 opusvideo 的版面元件、CSS/JS 與 HyperFrames 渲染約定，只換場景編排。
介面：build(lines, roles, meta, wav_dir, outdir, src_assets) → 總秒數。HERE=產線目錄（唯讀 import，不改動）。
場景：鉤子（標題＋四維度 rundown）→ 四個章節（大羅馬數字＋章名＋重點字卡＋字幕條）→ 結尾（四維度打勾＋聲明＋網址）。"""
import sys, os, re, json, wave, shutil
PROD = os.path.expanduser('~/work/impact-radar-video'); sys.path.insert(0, PROD)
import opusvideo as O
from opusvideo import C, MX, CW, GAP, esc, div, text, th, fit, fit1, trunc, kws, tw
ZH = '一二三四'

# 新趨勢專屬配色（與晨報影音的深灰＋檸檬黃區隔：深海軍藍＋青色＋薰衣草紫；版面元件與字型沿用 opuscar）
PALETTE = {'#121417': '#0A1020', '#F4F1E8': '#EAF2FF', '#F2CF1D': '#22D3EE', '#F8DE4A': '#7DE8F8', '#D8B30C': '#0E9DB8', '#D4B064': '#A5B4FC',
           '#1B1E23': '#111A30', '#2a2f37': '#1D2B4A', '#242932': '#1D2B4A', 'rgba(212,176,100': 'rgba(165,180,252', 'rgba(242,207,29': 'rgba(34,211,238'}
def recolor(doc):
    for a, b in PALETTE.items(): doc = re.sub(re.escape(a), b, doc, flags=re.I)
    return doc

def build(lines, roles, meta, wav_dir, outdir, src_assets, style='01'):
    date, topic = meta['date'], (meta.get('topic_zh') or meta['topic']); names, roman = roles['names'], roles['roman']; chs = roles['chapters']
    os.makedirs(f'{outdir}/assets', exist_ok=True)
    pcm, durs = b'', []
    for k in range(len(lines)):
        w = wave.open(f'{wav_dir}/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); pcm += d + b'\0\0' * int(16000 * GAP); durs.append(len(d) / 2 / 16000 + GAP)
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{src_assets}/{f}', f'{outdir}/assets/{f}')
    ST = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    nxt = lambda k: ST[k + 1] if k + 1 < len(lines) else TOTAL
    at = lambda k, frac: ST[k] + 0.12 + frac * max(0.1, durs[k] - GAP - 0.2)

    import subtext as SUB; shown = [SUB.clean(l) for l in lines]   # 字幕不帶標點
    SW = 878; straps = {k: fit(l, SW, 5 * 58 * 1.3, 58, 54, 1.3) for k, l in enumerate(shown)}
    for k, l in enumerate(shown):
        if straps[k][0] < 54 or len(straps[k][1]) > 5 or ''.join(straps[k][1]).replace(' ', '') != re.sub(r'\s+', '', l): straps[k] = fit(l, SW, 400 - 40, 54, 40, 1.3)
    SUB.write_captions(outdir, lines, [(ST[k], durs[k], straps[k][1], k) for k in range(len(lines))], 'v1', TOTAL)
    SH = max(250, min(400, max(len(v[1]) * round(v[0] * 1.3) for v in straps.values()) + 44))
    STOP = 1636 - SH; TABTOP = STOP - 56; AB = TABTOP - 40

    def strap_html(ks, tab, first=False):
        items = ''
        for i, k in enumerate(ks):
            fs, ls = straps[k]; a, b = ST[k], ST[k] + durs[k]; tb = round(len(ls) * fs * 1.3)
            items += div('si', f'left:30px;top:0;width:{SW}px;height:{SH}px', div('abs tx b', f'left:0;top:{(SH - tb) // 2}px;font-size:{fs}px;line-height:{round(fs * 1.3)}px;color:#121417;white-space:nowrap', '<br>'.join(esc(x) for x in ls)),
                         strap=f'{a:.3f},{b:.3f}', first=1 if (i == 0 and first) else 0, last=1 if i == len(ks) - 1 else 0)
        return div('tab b', f'left:{MX}px;top:{TABTOP}px', esc(tab)) + div('strap cont', f'left:{MX}px;top:{STOP}px;width:{CW}px;height:{SH}px', items + div('end', ''))
    src_line = div('src tx', f'left:{MX}px;top:1654px;width:{CW}px', 'SOURCE: 全球衝擊雷達 · AI 彙整 · ' + esc(meta.get('source') or 'Hacker News') + ' · ' + esc(date))
    scenes = []
    def scene(t0, t1, body): scenes.append((t0, t1, f'<div class="scene" data-t0="{t0:.3f}" data-t1="{t1:.3f}"><div class="fins"></div>{body}</div>'))
    kicker = lambda s: text(s, MX, 262, 26, C['gold'], cls='mono')

    rd = [(f'維度{ZH[i]}', roman[i], trunc(names[i], 11)) for i in range(4)]
    def rundown(y0, rh, gap, fs_zh, fs_val, hl_window=None, ticks_at=None):
        out = ''
        for i, (zh, en, val) in enumerate(rd):
            y = y0 + i * (rh + gap); vfs, vt = fit1(val, CW - 104 - 28 - 190 - 120, fs_val, 26)
            inner = text(roman[i], -92, (rh - round(fs_zh * 1.25)) // 2, round(fs_zh * 1.1), C['bg'], w=80, align='center', cls='bb')
            inner += text(zh, 28, (rh - round(fs_zh * 1.25)) // 2, fs_zh, C['cream']) + text(vt, 28 + 190, (rh - round(vfs * 1.25)) // 2, vfs, C['gold'])
            if ticks_at is not None: inner += div('ok', f'right:26px;top:{(rh - 64) // 2}px', '✓', tick=f'{ticks_at + i * 0.5:.2f}')
            hl = None
            if hl_window: a, step = hl_window; hl = f'{a + i * step:.2f},{a + (i + 1) * step:.2f}'
            out += div('row cont', f'left:{MX}px;top:{y}px;width:{CW}px;height:{rh}px', inner, hl=hl)
        return out

    # ---- 場景 0：鉤子（第 0 幀即完整）
    k0 = roles['hook']
    b = kicker(f'IMPACT RADAR · NEW TREND · {date}') + text('新趨勢', 40, 300, 200, C['lemon'], lh=1.05, cls='bb', extra='letter-spacing:-4px;')
    y = 300 + round(200 * 1.05) + 14
    rh, rg = 96, 12; rb = AB - (4 * (rh + rg) - rg)
    tfs, tl_ = fit(topic, CW, max(150, rb - 30 - y), 64, 36, 1.3)
    b += text(tl_, MX, y, tfs, C['cream'], lh=1.3)
    b += rundown(rb, rh, rg, 40, 36, hl_window=(0.8, max(0.5, (durs[0] - 1.3) / 4))) + strap_html([0], '新趨勢 NEW TREND', first=True) + src_line
    scene(0, ST[1], b)

    # ---- 四個章節
    for c, (a, z) in enumerate(chs):
        t0, t1 = ST[a], nxt(z)
        b = kicker(f'DIMENSION {c + 1:02d} / 04 · {date}')
        b += text(f'0{c + 1}', 40, 276, 190, C['lemon'], lh=1.0, cls='bb', extra='letter-spacing:-4px;') + text('/ 04', 40 + 250, 276 + 120, 56, C['gold'], cls='mono')
        nfs, nl = fit(names[c], CW, 190, 88, 44, 1.2)
        b += text(nl, MX, 276 + 196, nfs, C['cream'], lh=1.2, cls='bb')
        # 重點字卡：每句取「頭子句＋說明」（以第一個逗號/冒號切開；無逗號則整句為標題），章名句去掉「第N維度，章名。」前綴
        pool = []
        for j, k in enumerate(range(a, z + 1)):
            body = lines[k].split('。', 1)[1] if (j == 0 and '。' in lines[k]) else lines[k]
            body = body.rstrip('。'); parts = re.split(r'[，：；]', body, 1); hd = parts[0]; gl = parts[1] if len(parts) > 1 else ''
            pool.append((k, hd.strip(), gl.strip(), 0.1))
        nc = len(pool); top = 276 + 196 + round(nfs * 1.2 * len(nl)) + 30; ch = min(300, (AB - top - 40 - (nc - 1) * 18) // max(1, nc))
        for i, (k, kt, cl, frac) in enumerate(pool):
            yy = top + i * (ch + 18); has = bool(cl)
            kfs, kl = fit(kt, CW - 90, ch - 40 - (90 if has else 0), 84, 44, 1.15); hk = th(kl, kfs, 1.15)
            if has: cf, cl2 = fit(cl, CW - 80, 2 * 34 * 1.3, 34, 26, 1.3); hk += 14 + th(cl2, cf, 1.3)
            y0 = max(10, (ch - 8 - hk) // 2); inner = text(kl, 40, y0, kfs, C['lemon'], lh=1.15, cls='bb') + (text(cl2, 42, y0 + th(kl, kfs, 1.15) + 14, cf, C['gold'], lh=1.3) if has else '')
            b += div('card cont', f'left:{MX}px;top:{yy}px;width:{CW}px;height:{ch}px', inner, a='up', t=f'{ST[k] + 0.25:.2f}')
        # 四維度進度點
        for i in range(4): b += div('abs', f'left:{MX + i * 64}px;top:{AB - 14}px;width:48px;height:10px;background:{C["lemon"] if i <= c else "#2a2f37"}')
        b += strap_html(list(range(a, z + 1)), f'維度{ZH[c]} · 0{c+1}/04') + src_line
        scene(t0, t1, b)

    # ---- 結尾
    k = roles['disc']; b = kicker(f'RECAP · {date}') + rundown(330, 120, 16, 46, 34, ticks_at=ST[k] + 0.3)
    wy = 330 + 4 * 136 + 40; wf, wl = fit('AI 彙整 ‧ 非投資建議', CW, 100, 66, 40, 1.25)
    b += text(wl, MX, wy, wf, C['lemon'], w=CW, align='center', cls='bb', a='pop', t=f'{ST[k] + 0.4:.2f}')
    b += text('完整四維度分析 impact-radar.mingeliu.workers.dev/trend', MX, wy + round(wf * 1.25) + 24, 28, C['gold'], w=CW, align='center')
    b += strap_html([k], '聲明 NOTICE') + div('src tx', f'left:{MX}px;top:1654px;width:{CW}px', 'SOURCE: 全球衝擊雷達 · AI 彙整')
    scene(ST[k], TOTAL + 1, b)

    scenes.sort(key=lambda s: s[0]); wipes = [s[0] for s in scenes[1:]]
    CSS = open(f'{PROD}/opusvideo.css', encoding='utf-8').read(); JS = open(f'{PROD}/opusvideo.js', encoding='utf-8').read()
    chrome = (div('abs', 'left:0;top:0;width:1080px;height:190px;z-index:50;pointer-events:none',
                  div('plate', 'left:-30px;top:62px;width:560px;height:96px') + div('abs', 'left:524px;top:62px;width:14px;height:96px;background:#121417')
                  + div('abs brand b', 'left:56px;top:62px;width:440px;height:62px;font-size:56px;line-height:62px;color:#121417;white-space:nowrap', '新趨勢')
                  + div('abs mono', 'left:58px;top:126px;font-size:19px;color:#121417;white-space:nowrap;letter-spacing:3px', 'IMPACT RADAR · NEW TREND')
                  + div('abs mono', f'left:560px;top:84px;width:{MX + CW - 560}px;text-align:right;font-size:34px;color:#D4B064;letter-spacing:3px', esc(date))
                  + div('abs mono', f'left:560px;top:132px;width:{MX + CW - 560}px;text-align:right;font-size:18px;color:#F4F1E8;opacity:.7', '4 DIMENSIONS · 全球衝擊雷達'))
              + div('', 'position:absolute;left:0;top:0;width:0;height:8px;background:#F2CF1D;z-index:51', id='progbar')
              + div('mono foot', f'left:{MX}px;top:1700px;width:{CW}px', '僅供資訊參考 · 非投資建議 · AI 彙整與合成語音'))
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>new-trend {date}</title>
<style>{CSS}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="1080" data-height="1920" data-start="0" data-duration="{TOTAL:.3f}" data-fps="30">
{''.join(s[2] for s in scenes)}
{chrome}
<div id="wipeband"><div style="left:0;width:84px;background:#F2CF1D"></div><div style="left:84px;width:5px;background:#121417"></div><div style="left:89px;width:14px;background:#D4B064"></div></div>
<audio id="nar" src="assets/all.wav" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="0" data-volume="1"></audio>
</div>
<script src="assets/gsap.min.js"></script>
<script>const TOTAL={TOTAL:.3f}, WIPES={json.dumps([round(x, 3) for x in wipes])};
{JS}</script>
</body></html>'''
    if style == '01': doc = recolor(doc)
    else:
        import style_themes; doc = style_themes.apply(doc, style, date, '新趨勢', 'NEW TREND · 全球衝擊雷達')
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc)
    return TOTAL
