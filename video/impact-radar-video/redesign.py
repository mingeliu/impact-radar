#!/usr/bin/env python3
"""版式改版試點（2026-12-26）：A 新聞大字卡／B 終端機數據牆／C 吉祥物播報。同一素材（lines＋wav＋04_final），只換視覺。**試點，不發布、不被產線呼叫。**
規格（任務文字）：前 3 秒大字結論（主標>=72px、數字>=96px）；字幕<=14 字/行、>=48px、對比>=4.5；內容在安全區內；響度 -14 LUFS；每 3–5 秒一次視覺變化。
安全區假設（wiki 規格我讀不到，用 Shorts/Reels 通用值）：x 60–940、y 250–1500（上 250 留平台標題列、下 420 留說明/按鈕、右 140 留互動按鈕）。
用法: redesign.py WD DATE A|B|C  → WD/rd_X/index.html ＋渲染 WD/video_rdX.mp4（未響度處理；用 loud() 另做）"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--no-render'}, pos=(3, 3), pos_re=[None, r'\d{4}-\d{2}-\d{2}', r'[ABC]'])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, re, json, wave, html, shutil, subprocess, time, math
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import hfvideo as HF, opusvideo as O, subtext as ST, retention as RT, frame_words, narration
GAP = 0.3; W, HT = 1080, 1920
SAFE = dict(x0=60, x1=940, y0=250, y1=1500)
# 揭露行（晨報 A/B、看板、新趨勢 RT 共用）：貼近畫面底部、字幕帶（底 1400）之下。刻意低於 y1：原 1420 下方約 440px 全空、看起來浮在中下（使用者 2026-12-30 指正）。
# 下方留 260px 給平台標題／說明列；各 App 實際遮擋高度未實測。38px 在 390px 寬手機約 13.7px（phone_check 門檻 13）。
FOOT = dict(top=1600, size=38)
NUMRX = HF.NUM

def wrap_head(head, keep=(), maxn=10):
    """大字卡分行：不帶標點（與字幕同一套清法），子句能併就併，超過 maxn 字按詞分行，不切名稱與詞。"""
    n = lambda x: len(ST.bare(x))
    rows = []
    for c in re.findall(r'[^，。；：？！、]+[，。；：？！、]*', head):
        c = ST.clean(c)
        if not c: continue
        if rows and n(rows[-1] + c) <= maxn: rows[-1] += ST.SP + c
        else: rows += [ST.clean(x) for x in ST.wrap(c, maxn, keep) if ST.clean(x)]
    return rows

JOIN = ('與', '和', '及', '跟')   # 退路選詞遇連接詞就收，避免「技術根因與」

def weak_word(w):
    """沒有資訊量、不該單獨當大字卡的詞：3 字母以內的裸英文（AI、IC）與段落編號（第四維度）。"""
    return bool(re.fullmatch(r'[A-Za-z]{1,3}|第[一二三四五六七八九]維度|一點', w.strip()))

def card_word(line, txt, off=0):
    """關鍵詞卡文字：先以整句 pick_kw（數字單位／英文代號／固定詞組，≤6 字），取落在本段範圍內者；沒有就取該句第一個；
    再沒有就顯示本段所在的完整子句（長的由 kwbig 分行縮字）。不取字幕段開頭幾個字，那會把詞組截半（「我判斷這條」「AI智慧」）。"""
    sp = HF.pick_kw(line, limit=3) if line else []
    sp = [(a, b) for a, b in sp if (b - a <= 6 or HF.long_num(line[a:b])) and not weak_word(line[a:b])]
    inseg = [x for x in sp if off <= x[0] < off + len(txt)]
    pick = (inseg or sp or [None])[0]
    if pick: return line[pick[0]:pick[1]]
    best = None
    for m in re.finditer(r'[^，。；：、？！]+', line or txt):
        c = m.group(0).strip()
        if len(c) < 2 or weak_word(c): continue
        overlap = min(m.end(), off + len(txt)) - max(m.start(), off)   # 與本段重疊最多的子句
        if best is None or overlap > best[0]: best = (overlap, c)
    return best[1] if best else txt.strip('，。；：、？！ ')

def kwbig(t):
    """關鍵詞大字卡：超過 7 字就縮字；超過 9 字按詞分行（不拆詞、不折出一兩個字的孤行）。"""
    t = ST.clean(t)
    if ST.NUMCARD.fullmatch(t): return f'<div class="kwbig" style="font-size:{ST.numsize(t)}px;white-space:nowrap">{html.escape(t)}</div>'   # 數字與單位不分行
    if len(t) <= 6: return f'<div class="kwbig">{html.escape(t)}</div>'
    rows = ST.wrap(t, 9) if len(t) > 9 else [t]
    size = min(ST.numsize(r, 800, 114) for r in rows)
    return f'<div class="kwbig" style="font-size:{size}px;white-space:nowrap">{"<br>".join(map(html.escape, rows))}</div>'

def follow_split(line):
    try:
        import follow_hook
        return follow_hook.split(line)
    except Exception: return line, ''

def follow_card(tail):
    """片尾追蹤理由大字卡（沿用 kwbig 樣式，縮字、按詞分行）。"""
    return f'<div class="kwbig" style="font-size:80px;white-space:nowrap">{"<br>".join(map(html.escape, wrap_head(tail.rstrip("。"), ("追蹤我", "開盤前", "新趨勢"), 9)))}</div>'

def hook_fit(rows, hfs):
    """A 版開場鉤子：5 行以上（英文專名較長時）縮鉤子字級與大數字，避免大數字壓到字幕帶；4 行以內不變。回傳 (鉤子字級, 大數字字級上限)。"""
    return (hfs, 230) if rows < 5 else (min(hfs, int(460 / (1.25 * rows))), 170)

def hz_tag(lines, hz, k):
    """時序標籤看句首（中期句可能移到結尾當答案，不能用序號推）。"""
    for p, t in (('短期', '短期'), ('一到三個月', '中期'), ('三個月以上', '長期')):
        if lines[k].startswith(p): return t
    return '短期' if k == hz[0] else ('中期' if len(hz) > 2 and k == hz[1] else '長期')

def seg_text(text, keep=()):
    """v1 字幕分段（每段最多兩行、每行 <=11 字）；斷行規則在 subtext.py。"""
    return ST.segments(text, keep)

def amp_env(pcm_bytes, step=0.08):
    import array
    a = array.array('h'); a.frombytes(pcm_bytes); n = int(16000 * step); env = []
    for i in range(0, len(a) - n, n):
        seg = a[i:i + n]; env.append(math.sqrt(sum(x * x for x in seg) / n) / 32768)
    m = max(env) or 1; return [round(min(1, e / (m * 0.6)), 2) for e in env]

STYLE = {
 'A': dict(bg='#0b1d3a', fg='#ffffff', acc='#ffd400', acc2='#ff3b30', card='#ffffff', cardfg='#0b1d3a', sub_bg='rgba(0,0,0,.92)', ben='#22c55e', harm='#ff3b30', font='NotoTC'),
 'B': dict(bg='#04070d', fg='#d1fae5', acc='#34d399', acc2='#fbbf24', card='#0a1424', cardfg='#d1fae5', sub_bg='rgba(0,0,0,.92)', ben='#34d399', harm='#fb7185', font='NotoTC'),
 'C': dict(bg='#fff3c4', fg='#1f2937', acc='#0ea5a4', acc2='#f97316', card='#ffffff', cardfg='#1f2937', sub_bg='rgba(17,24,39,.94)', ben='#16a34a', harm='#dc2626', font='NotoTC'),
}
MASCOT = '''<svg viewBox="0 0 400 420" width="400" height="420"><g id="mas">
<line x1="200" y1="40" x2="200" y2="90" stroke="#0f766e" stroke-width="10" stroke-linecap="round"/>
<g id="dish"><path d="M150 40 Q200 -10 250 40 Z" fill="#f97316"/><circle cx="200" cy="44" r="10" fill="#fde68a"/></g>
<rect x="60" y="90" rx="70" ry="70" width="280" height="250" fill="#14b8a6" stroke="#0f766e" stroke-width="10"/>
<rect x="95" y="125" rx="44" ry="44" width="210" height="150" fill="#ecfeff"/>
<g id="eyes"><ellipse id="eyeL" cx="155" cy="190" rx="22" ry="28" fill="#0f172a"/><ellipse id="eyeR" cx="245" cy="190" rx="22" ry="28" fill="#0f172a"/>
<circle cx="163" cy="180" r="7" fill="#fff"/><circle cx="253" cy="180" r="7" fill="#fff"/></g>
<ellipse id="mouth" cx="200" cy="250" rx="34" ry="22" fill="#be123c" style="transform-box:fill-box;transform-origin:50% 30%"/>
<circle cx="115" cy="240" r="14" fill="#fda4af" opacity=".8"/><circle cx="285" cy="240" r="14" fill="#fda4af" opacity=".8"/>
<rect x="150" y="335" width="100" height="40" rx="14" fill="#0f766e"/></g></svg>'''

def esc(s): return html.escape(s)
def lum(h):
    h = h.lstrip('#'); r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
def contrast(a, b):
    la, lb = lum(a), lum(b); la, lb = max(la, lb), min(la, lb); return (la + 0.05) / (lb + 0.05)

def build(variant, wd, date, outdir, lines=None, rhythm='v1'):
    S = STYLE[variant]; lines = lines or json.load(open(f'{wd}/meta.json', encoding='utf-8'))['lines']; final_text = open(f'{wd}/04_final.txt', encoding='utf-8').read()
    roles = HF.split_roles(lines); codes = HF.stock_codes(final_text)
    os.makedirs(f'{outdir}/assets', exist_ok=True); A = '/home/ccagent/work/impact-radar-video-hyperframes/assets'
    pcm, durs, voice, gp = b'', [], [], ST.gaps(lines, rhythm)
    ins = []
    for k in range(len(lines)):
        w = wave.open(f'{wd}/wav/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); x, add = ST.stretch(d, lines[k], rhythm); voice.append(d); ins.append(add)
        pcm += x + b'\0\0' * int(16000 * gp[k]); durs.append(len(x) / 2 / 16000 + gp[k])
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{A}/{f}', f'{outdir}/assets/{f}')
    starts = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    tl = []; T = tl.append; stage = ''; subs = ''
    narration.check_stocks(lines, final_text)
    ben, harm = (HF.names_of(lines[roles[x]]) if roles[x] is not None else [] for x in ('ben', 'harm'))
    # ---- 字幕（所有版共用）----
    nseg = 0; beats = []; cues = []; tags_of = {}   # beats: (start, dur, line_idx, text, sub_idx, offset, number)
    for k, l in enumerate(lines):
        head, tail = follow_split(l) if k == roles['disc'] else (l, '')   # 追蹤句自成字幕段
        parts = [(p, ST.segments(p, ben + harm, rhythm)) for p in (RT.split_a(head) if k == roles['disc'] else RT.split_q(head)) if p]
        hs = [x for _, s in parts for x in s]; ts = ST.segments(tail, (), rhythm) if tail else []
        segs = hs + ts; times = ST.timing(segs, durs[k] - gp[k], voice[k] if rhythm == 'v2' else None, ins[k])
        if rhythm == 'v2': times[-1] = (times[-1][0], durs[k] - times[-1][0])   # 停頓期間字幕與字卡留在畫面上（數字停留），不留白
        for n, (s, (rel, share)) in enumerate(zip(segs, times)):
            t0 = starts[k] + rel
            shown = TOTAL - t0 if tail and n == len(segs) - 1 else share   # 追蹤句停到片尾格
            subs += f'<div class="sub clip" id="u{nseg}" data-start="{t0:.3f}" data-duration="{shown:.3f}" data-track-index="5"><p>{ST.html_rows(s)}</p></div>'
            if nseg: T(f'tl.fromTo("#u{nseg}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:0.18}},{t0:.2f});')   # 第 0 格要完整可讀
            cues.append((t0, shown, ST.show(s), k)); nseg += 1
        if rhythm == 'v2':
            one = k in (roles['hook'], roles['ben'], roles['harm'], roles['disc'])   # 名單／鉤子整句一拍，卡片不重播
            vb, at = [], 0
            for part, ps in parts:   # 問題／答案各自成拍
                tag = 'q' if part.startswith(RT.ASKS) else 'a' if k == roles['disc'] and part == RT.split_a(head)[0] else ''
                vb += [b + (tag,) for b in ST.beats(ps, times[at:at + len(ps)], one or bool(tag))]; at += len(ps)
            vb += [b + ('',) for b in ST.beats(ts, times[len(hs):], True)]
        else:
            tags = ['q' if p.startswith(RT.ASKS) else 'a' if k == roles['disc'] and p == RT.split_a(head)[0] else '' for p, ps in parts for _ in ps] + [''] * len(ts)
            vb = [(rel, share, ''.join(s), None, tg) for s, (rel, share), tg in zip(segs, times, tags)]
        off = 0
        for rel, share, txt, num, tag in vb:
            beats.append((starts[k] + rel, share, k, txt, len(beats), off, num)); tags_of[len(beats) - 1] = tag; off += len(txt)
    ST.write_captions(outdir, lines, cues, rhythm, TOTAL)
    # ---- 舞台：每個 beat 一個視覺（每 3–5 秒變化；超過 4.5 秒的 beat 再拆內部動畫）----
    pace = RT.enabled()
    if pace:   # 同一句裡挑不出沒用過的字卡 → 併進前一拍（用節拍取代重複換卡）
        used, merged = [], []
        for t0, dur, k, txt, ns, off, num in beats:
            fixed = k in (roles['hook'], roles['ben'], roles['harm'])
            card = None
            if not fixed:
                if tags_of[ns]: card = (tags_of[ns],)
                elif k == roles['disc']: card = ('tail',) if txt in follow_split(lines[k])[1] and follow_split(lines[k])[1] else ('disc',)
                elif num and not any(num in u for u in used): used.append(num); card = ('num', num)
                else:
                    body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，?', '', RT.split_q(lines[k])[0]); cut = len(RT.split_q(lines[k])[0]) - len(body)
                    w = RT.next_card(body, txt, max(0, off - cut), used); card = ('kw', w) if w else None
            prev = merged[-1] if merged else None
            if prev and prev[2] == k and not fixed and (card is None or card == prev[6]):
                prev[1] = t0 + dur - prev[0]; continue
            merged.append([t0, dur, k, txt, off, num, card or ('kw', card_word(RT.split_q(lines[k])[0], txt, off))])
        beats = [(t0, dur, k, txt, i, off, card) for i, (t0, dur, k, txt, off, num, card) in enumerate(merged)]
    nb = len(beats)
    def beat_html(i, t0, dur, k, txt, off, num):
        card = num if pace else None
        if pace: num = card[1] if card and card[0] == 'num' else None
        role = 'hook' if k == roles['hook'] else 'ben' if k == roles['ben'] else 'harm' if k == roles['harm'] else 'disc' if k == roles['disc'] else 'hz' if k in roles['hz'] else 'sum'
        bid = f'b{i}'
        if role == 'hook':
            a, b = (lines[k].split('，') + [''])[:2]
            ra = wrap_head(a + ('，' if b else ''), ben + harm); rb = wrap_head(b, ben + harm)
            hfs = max(72, min(96, int(880 / (1.04 * (max([len(x) for x in ra + rb] or [1]))))))   # 手機 390px 下主標 ≥30px（畫布 ≥84px 為目標）
            hfs, hero_max = hook_fit(len(ra) + len(rb), hfs)
            nums = ''.join(f'<div class="n {c}"><b>{len(v)}</b><span>檔{w}</span></div>' for c, v, w in (('ben', ben, '受惠 ▲'), ('harm', harm, '承壓 ▼')) if v)
            nums = f'<div class="nums">{nums}</div>' if nums else ''
            inner = f'''<style>.hk1,.hk2{{font-size:{hfs}px !important}}</style><div class="hk1">{"<br>".join(map(esc, ra))}</div><div class="hk2">{"<br>".join(map(esc, rb))}</div>
{nums}'''
            hero = ST.numbers(lines[k]) if pace else None
            if hero:   # 開頭先給結果：鉤子有重點數字就放大當第 0 格主角，取代檔數框
                inner = inner.split('<div class="nums">')[0] + f'<div class="nums"><div class="hero" style="font-size:{ST.numsize(hero, 820, hero_max)}px">{esc(hero)}</div></div>'
        elif role in ('ben', 'harm'):
            names = HF.names_of(lines[k]); cls = role
            cards = ''.join(f'<div class="stk {cls}" id="{bid}c{j}"><span class="mk">{"▲" if role == "ben" else "▼"}</span><span class="nm">{esc(n)}</span><span class="cd">{esc(codes.get(n, ""))}</span></div>' for j, n in enumerate(names))
            inner = f'<div class="lt {cls}">{"受益股" if role == "ben" else "受害股"}</div><div class="stks{" tight" if len(names) > 3 else ""}">{cards}</div>'
            for j in range(len(names)): T(f'tl.fromTo("#{bid}c{j}",{{opacity:0,x:{-60 if variant != "C" else 0},scale:{1 if variant != "C" else 0.7}}},{{opacity:1,x:0,scale:1,duration:0.32,ease:"back.out(1.6)"}},{t0 + 0.15 + j * min(1.0, dur / (len(names) + 1)):.2f});')
        elif role == 'hz':
            tag = hz_tag(lines, roles['hz'], k)
            body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，?', '', lines[k]); when = {'短期': '1 週內', '中期': '1–3 個月', '長期': '3 個月以上'}[tag]
            word = card[1] if card and card[0] == 'kw' else None
            inner = f'<div class="when"><b>{tag}</b><span>{when}</span></div>{numcard(num) if num else kwbig(word or kwof(re.sub(r"^(短期一週內|一到三個月|三個月以上)，?", "", lines[k]), None, 0))}'
        elif card and card[0] == 'q':
            inner = '<div class="ask"><b>？</b><span>' + '<br>'.join(map(esc, wrap_head(RT.split_q(lines[k])[1].split('？')[0] + '？', (), 8))) + '</span></div>'
        elif card and card[0] == 'a':
            body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，?', '', RT.split_a(lines[k])[0]).rstrip('。')
            rows = wrap_head(body, (), 11)
            inner = f'<div class="ans"><div style="font-size:{min(80, int(560 / max(len(rows), 1) / 1.3))}px">{"<br>".join(map(esc, rows))}</div></div>'
        elif role == 'disc':
            tail = follow_split(lines[k])[1]
            inner = follow_card(tail) if tail and txt in tail else '<div class="kwbig" style="font-size:104px;white-space:nowrap">僅供資訊參考<br>不構成投資建議</div>'
        else:
            inner = numcard(num) if num else kwbig(card[1] if card else kwof(txt, k, off))
        shown = TOTAL - t0 if role == 'disc' and i == nb - 1 and follow_split(lines[k])[1] else dur
        if pace:
            span = (beats[i + 1][0] if i + 1 < nb else TOTAL) - t0   # 到下一拍為止（含句間停頓、片尾定格）
            if role in ('ben', 'harm') and names:
                tl.extend(RT.spotlight([f'{bid}c{j}' for j in range(len(names))], t0, span, S['acc']))
            else:
                if role == 'hook':
                    tl.extend(RT.flip(f'#{bid} .hk2', t0, span, (S['acc'], S['bg']), ('transparent', {'A': '#ffd400', 'B': '#fbbf24', 'C': '#f97316'}[variant])))   # 鉤子後半反白／還原交替
                elif 'class="kwbig' in inner:
                    base = {'A': ('#ffd400', '#0b1d3a'), 'B': ('#0a1424', '#34d399'), 'C': ('transparent', '#1f2937')}[variant]
                    tl.extend(RT.flip(f'#{bid} .kwbig', t0, span, ('#ffffff', '#0b1d3a'), base))
                else:
                    tl.extend(RT.flip(f'#{bid}i', t0, span, ('rgba(127,127,127,.35)', S['fg']), ('transparent', S['fg'])))
                if role not in ('hook', 'ben', 'harm'):   # 鉤子與名單高度已滿，不加進度點
                    html_dots, tw = RT.dots(bid, t0, span); inner += html_dots; tl.extend(tw)
        return f'<div class="beat clip" id="{bid}" data-start="{t0:.3f}" data-duration="{shown:.3f}" data-track-index="2"><div class="bi {role}" id="{bid}i">{inner}</div></div>', role
    def numcard(num):
        return f'<div class="kwbig num" style="font-size:{ST.numsize(num)}px;white-space:nowrap">{html.escape(num)}</div>'
    def kwof(txt, k=None, off=0):
        return card_word(lines[k] if k is not None else txt, txt, off)
    roles_of = {}
    for i, (t0, dur, k, txt, ns, off, num) in enumerate(beats):
        h, role = beat_html(i, t0, dur, k, txt, off, num); stage += h; roles_of[i] = role
        if (num and num[0] == 'num' if pace else num) and role in ('sum', 'hz'): T(f'tl.fromTo("#b{i} .num",{{scale:1.35}},{{scale:1,duration:0.4,ease:"back.out(2)"}},{t0:.2f});')   # 數字重拍
        T(f'tl.fromTo("#b{i}i",{{opacity:{0 if i else 1},{ {"A":"x:80","B":"y:40","C":"scale:.85"}[variant] if i else "x:0" }}},{{opacity:1,x:0,y:0,scale:1,duration:0.3,ease:"power2.out"}},{t0:.2f});')   # 首畫面（鉤子）第 0 格即完整
        if not (role == 'disc' and i == nb - 1 and follow_split(lines[k])[1]):   # 追蹤卡不淡出，片尾格看得到
            T(f'tl.to("#b{i}i",{{opacity:0,duration:0.15}},{t0 + dur - 0.17:.2f});')
        if dur > 3.6 and roles_of[i] not in ('hook',): T(f'tl.to("#b{i}i",{{scale:1.06,duration:{dur / 2:.2f},ease:"sine.inOut",yoyo:true,repeat:1}},{t0 + 0.3:.2f});')   # 長 beat 內部再動一次，避免靜止 >4s
    # 結論條（hook 之後常駐）
    hk = lines[roles['hook']]; hkend = starts[0] + durs[0]
    srows = ST.rows_of(hk, ben + harm, 13); small = ''
    if pace and len(srows) > 3: srows, small = RT.pack(srows), ' style="font-size:40px"'
    strip = f'<div id="strip" class="clip" data-start="{hkend:.3f}" data-duration="{TOTAL - hkend:.3f}" data-track-index="3"><b>結論</b><span{small}>{ST.html_rows(srows)}</span></div>'
    T(f'tl.fromTo("#strip",{{opacity:0,y:-20}},{{opacity:1,y:0,duration:0.35}},{hkend:.2f});')
    # 章節進度
    prog = ''
    T(f'tl.fromTo("#bar",{{width:"0%"}},{{width:"100%",duration:{TOTAL:.2f},ease:"none"}},0);')
    # 吉祥物口型：由旁白振幅
    extra_js = ''
    if variant == 'C':
        env = amp_env(pcm); extra_js = f'const AMP={json.dumps(env)};for(let i=0;i<AMP.length;i++){{tl.set("#mouth",{{scaleY:0.25+AMP[i]*1.1,scaleX:0.9+AMP[i]*0.3}},i*0.08);}}for(let t=2;t<{TOTAL:.0f};t+=3.4){{tl.to("#eyeL,#eyeR",{{scaleY:0.1,duration:0.08,yoyo:true,repeat:1,transformOrigin:"50% 50%"}},t);}}tl.to("#dish",{{rotation:14,transformOrigin:"50% 100%",duration:0.9,yoyo:true,repeat:{int(TOTAL // 0.9)},ease:"sine.inOut"}},0);'
    css_variant = {
 'A': '''
#top{background:#ffd400;color:#0b1d3a;padding:0 12px}#top .d{color:#0b1d3a !important;opacity:1 !important}
.hk1,.hk2{white-space:nowrap;font-size:76px;font-weight:700;line-height:1.25;color:#fff;text-shadow:0 5px 0 #000}
.hk2{color:#ffd400}
.nums{display:flex;gap:28px;margin-top:40px}.n{flex:1;border-radius:24px;padding:18px 26px;display:flex;align-items:baseline;gap:14px}.n b{font-size:190px;line-height:1}.n span{font-size:64px;font-weight:700}
.n.ben{background:#22c55e;color:#052e16}.n.harm{background:#ff3b30;color:#fff}
.kwbig{font-size:132px;font-weight:700;color:#0b1d3a;background:#ffd400;padding:20px 36px;border-radius:12px;display:inline-block;line-height:1.2;box-shadow:12px 12px 0 #000}
.kwsub{font-size:56px;color:#f1f5f9;margin-top:34px;line-height:1.45}
#strip{background:#ffd400;color:#0b1d3a}#strip b{background:#0b1d3a;color:#ffd400}
.stk{background:#fff;color:#0b1d3a;border-left:22px solid;display:flex;align-items:center;gap:26px;padding:22px 30px;margin-bottom:22px;border-radius:10px}.stk.ben{border-color:#22c55e}.stk.harm{border-color:#ff3b30}
.when b{font-size:104px;color:#ffd400}.when span{font-size:60px;margin-left:24px;color:#e2e8f0}.when{margin-bottom:26px}
''',
 'B': '''
.hk1,.hk2{white-space:nowrap;font-size:76px;font-weight:700;line-height:1.3;color:#d1fae5}.hk2{color:#fbbf24}
.hk1:before,.hk2:before{content:"> ";color:#34d399}
.nums{display:flex;gap:24px;margin-top:36px}.n{flex:1;border:4px solid;border-radius:6px;padding:14px 24px;display:flex;align-items:baseline;gap:14px;background:#0a1424}.n b{font-size:200px;line-height:1;font-weight:700}.n span{font-size:50px;font-weight:700}
.n.ben{color:#34d399;border-color:#34d399}.n.harm{color:#fb7185;border-color:#fb7185}
.kwbig{font-size:120px;font-weight:700;color:#34d399;border:4px solid #34d399;padding:18px 30px;border-radius:6px;display:inline-block;line-height:1.2;background:#0a1424}.kwbig:before{content:"$ ";color:#fbbf24}
.kwsub{font-size:48px;color:#9ca3af;margin-top:30px;line-height:1.45}.kwsub:before{content:"// ";color:#fbbf24}
#strip{background:#0a1424;color:#d1fae5;border:3px solid #34d399}#strip b{background:#34d399;color:#04070d}
.stk{background:#0a1424;color:#d1fae5;border:4px solid;display:flex;align-items:center;gap:26px;padding:22px 30px;margin-bottom:22px;border-radius:6px}.stk.ben{border-color:#34d399}.stk.harm{border-color:#fb7185}
.when b{font-size:96px;color:#fbbf24}.when span{font-size:52px;margin-left:24px;color:#9ca3af}.when{margin-bottom:26px}
body:after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(52,211,153,.045) 0 2px,transparent 2px 6px);pointer-events:none}
''',
 'C': '''
.hk1,.hk2{white-space:nowrap;font-size:76px;font-weight:700;line-height:1.28;color:#1f2937}.hk2{color:#f97316}
.nums{display:flex;gap:24px;margin-top:30px}.n{flex:1;border-radius:36px;padding:14px 26px;display:flex;align-items:baseline;gap:12px;border:6px solid #1f2937}.n b{font-size:180px;line-height:1}.n span{font-size:50px;font-weight:700}
.n.ben{background:#bbf7d0;color:#14532d}.n.harm{background:#fecaca;color:#7f1d1d}
.kwbig{font-size:88px;font-weight:700;color:#1f2937;line-height:1.2}
.kwsub{font-size:48px;color:#374151;margin-top:28px;line-height:1.45}
#strip{background:#fff;color:#1f2937;border:4px solid #1f2937}#strip b{background:#0ea5a4;color:#fff}
.stk{background:#fff;color:#1f2937;border:5px solid #1f2937;display:flex;align-items:center;gap:26px;padding:22px 30px;margin-bottom:22px;border-radius:30px}.stk.ben{background:#dcfce7}.stk.harm{background:#fee2e2}
.when b{font-size:96px;color:#0ea5a4}.when span{font-size:52px;margin-left:24px;color:#374151}.when{margin-bottom:26px}
#mas{position:absolute;left:50px;top:1020px;width:300px;height:315px}
.bi.ben .nm,.bi.harm .nm{font-size:56px}.bi.ben .cd,.bi.harm .cd{font-size:34px}.bi.ben .lt,.bi.harm .lt{font-size:72px}.bi.ben .stk,.bi.harm .stk{padding:14px 20px;gap:16px}
.bi.hook .nums{position:absolute;left:380px;top:400px;width:480px;flex-direction:column;gap:14px;margin:0}.bi.hook .n{padding:4px 22px}.bi.hook .n b{font-size:120px}.bi.hook .n span{font-size:44px}
'''}[variant]
    css_variant += RT.DOTS_CSS + f'''.hero{{font-weight:700;color:{S['acc']};line-height:1.1;text-shadow:0 8px 0 #000;white-space:nowrap}}
.ask b{{display:block;font-size:120px;line-height:1;color:{S['acc']}}}.ask span{{display:block;font-size:88px;font-weight:700;line-height:1.25}}.ask em,.ans em{{display:inline-block;font-style:normal;font-size:56px;font-weight:700;background:{S['acc']};color:{S['bg']};border-radius:12px;padding:4px 24px;margin-top:20px}}
.ans div{{font-weight:700;line-height:1.3;margin-top:24px;white-space:nowrap}}.bi.hook .pd{{margin-top:22px}}'''
    stage_left = 400 if variant == 'C' else 0   # C：左側留給吉祥物
    CSS = f'''
@font-face{{font-family:"NotoTC";src:url("assets/NotoSansCJKtc-Regular.otf");}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{HT}px;background:{S['bg']};overflow:hidden;font-family:"NotoTC","Noto Sans CJK TC",sans-serif;color:{S['fg']}}}
#root{{position:relative;width:{W}px;height:{HT}px;background:{S['bg']};overflow:hidden}}
#top{{position:absolute;left:{SAFE['x0']}px;top:{SAFE['y0']}px;width:{SAFE['x1'] - SAFE['x0']}px;height:70px;display:flex;align-items:center;justify-content:space-between;font-size:46px;font-weight:700;color:{S['acc']}}}
#top .d{{color:{S['fg']};opacity:.85;font-weight:400}}
#bar{{position:absolute;left:{SAFE['x0']}px;top:{SAFE['y0'] + 72}px;height:8px;background:{S['acc']};width:0;border-radius:4px}}
#strip{{position:absolute;left:{SAFE['x0']}px;top:{SAFE['y0'] + 100}px;width:{SAFE['x1'] - SAFE['x0']}px;padding:16px 24px;border-radius:14px;font-size:52px;font-weight:700;line-height:1.3;display:flex;gap:18px;align-items:center;opacity:0}}
#strip b{{flex:none;padding:6px 18px;border-radius:10px;font-size:44px}}
.beat{{position:absolute;left:{SAFE['x0']}px;top:{SAFE['y0'] + 320}px;width:{SAFE['x1'] - SAFE['x0']}px;height:610px;display:flex;align-items:center}}
.beat .bi:not(.hook){{padding-left:{stage_left}px}}
.beat .bi{{width:100%;opacity:0}}
.beat .bi.hook{{align-self:flex-start;margin-top:-170px;position:relative}}
.lt{{font-size:76px;font-weight:700;margin-bottom:16px}}.lt.ben{{color:{S['ben']}}}.lt.harm{{color:{S['harm']}}}
.stk{{white-space:nowrap}}.stk .mk{{font-size:60px;font-weight:700}}.stk.ben .mk{{color:{S['ben']}}}.stk.harm .mk{{color:{S['harm']}}}.stk .nm{{font-size:72px;font-weight:700}}.stk .cd{{font-size:52px;opacity:.85}}
.stk{{opacity:0}}
.stks.tight .stk{{padding:6px 30px;margin-bottom:10px}}.stks.tight .stk .nm{{font-size:60px}}.stks.tight .stk .cd{{font-size:46px}}
.sub{{position:absolute;left:{SAFE['x0']}px;top:1150px;width:{SAFE['x1'] - SAFE['x0']}px;height:250px;display:flex;align-items:center;justify-content:center}}
.sub p{{white-space:nowrap;background:{S['sub_bg']};color:#fff;font-size:64px;font-weight:700;line-height:1.36;padding:12px 20px;border-radius:18px;text-align:center;opacity:1}}
#foot{{position:absolute;left:{SAFE['x0']}px;top:{FOOT['top']}px;width:{SAFE['x1'] - SAFE['x0']}px;text-align:center;font-size:{FOOT['size']}px;color:{S['fg']};opacity:1}}
{css_variant}
'''
    mas = f'<div id="mascot">{MASCOT}</div>' if variant == 'C' else ''
    if variant == 'C': CSS += '#mascot{position:absolute;left:%dpx;top:830px;width:340px;height:360px}#mascot svg{width:340px;height:360px}' % (SAFE['x0'] - 20)
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>rd{variant} {date}</title><style>{CSS}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="{W}" data-height="{HT}" data-start="0" data-duration="{TOTAL:.3f}" data-fps="30">
<div id="top"><span>全球衝擊雷達</span><span class="d">{date}</span></div><div id="bar"></div>
{strip}{mas}{stage}{subs}
<div id="foot">AI 彙整與合成語音・僅供參考非投資建議</div>
<audio id="nar" src="assets/all.wav" data-start="0" data-duration="{TOTAL:.3f}" data-track-index="0" data-volume="1"></audio>
</div>
<script src="assets/gsap.min.js"></script>
<script>
const tl = gsap.timeline({{paused:true}});
{chr(10).join(tl)}
{extra_js}
window.__timelines = window.__timelines || {{}};
window.__timelines["root"] = tl;
</script></body></html>'''
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc)
    return TOTAL, dict(beats=[(round(b[0], 2), round(b[1], 2)) for b in beats], contrast=dict(sub=contrast('#ffffff', '#000000'), fg_bg=contrast(S['fg'], S['bg'])))

def render(wd, date, variant, hd):
    frame_words.check_html(f'{hd}/index.html')   # 產出前掃描：含禁用框架字眼就不渲染
    import pipeline as P; C = P.CFG; tmp = f'{wd}/video_rd{variant}.mp4'
    env = dict(os.environ, HYPERFRAMES_CACHE_DIR=f"{C['hf_cache']}/cache", XDG_CACHE_HOME=f"{C['hf_cache']}/xdg", HYPERFRAMES_BROWSER_PATH=C['hf_chromium'], PATH=f"{C['hf_dir']}/node/bin:{C['hf_ffbin']}:/usr/bin:/bin")
    cli = os.path.realpath(f"{C['hf_dir']}/node_modules/.bin/hyperframes"); unit = f'hfrender-rd{variant}-{date}-{os.getpid()}'
    cmd = ['systemd-run', '--user', '--scope', '--quiet', '-u', unit, '-p', 'MemoryMax=6G', '-p', 'MemorySwapMax=0', '-p', 'RuntimeMaxSec=1800', f"{C['hf_dir']}/node/bin/node", cli, 'render', hd, '-o', tmp, '-q', 'looks', '--quiet']
    with open(f'{wd}/rd{variant}_render.log', 'w') as lf: r = subprocess.run(cmd, stdout=lf, stderr=lf, timeout=1900, env=env, cwd=hd)
    subprocess.run(['systemctl', '--user', 'kill', '--signal=SIGKILL', f'{unit}.scope'], capture_output=True)
    if r.returncode: raise RuntimeError('渲染失敗 ' + open(f'{wd}/rd{variant}_render.log', errors='replace').read()[-300:])
    return tmp

def loud(src, dst):
    """成品響度（loudness.TARGET／PEAK_MAX）；畫面不重編碼。回傳 (LUFS, 真峰值)。"""
    import loudness; return loudness.master(src, dst)

def loud16(src, dst):   # 2027-01-02 起產線改用 loud()；僅保留給當天已在跑、仍檢查 -16 的長片程序，之後可刪
    """響度 -16 LUFS（loudnorm 兩段式，TP -1.5）；畫面不重編碼。"""
    import loudness; ff = loudness.ffmpeg()
    r = subprocess.run([ff, '-nostats', '-i', src, '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
    j = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
    af = f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
    subprocess.run([ff, '-y', '-v', 'error', '-i', src, '-map', '0', '-c:v', 'copy', '-af', af, '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', dst], check=True)
    return loudness.measure(dst)

def make(wd, lines, date, out, variant='A'):
    return ST.attempt(lambda rhythm: _make(wd, lines, date, out, variant, rhythm))

def _make(wd, lines, date, out, variant, rhythm):
    """產線入口（pipeline.make_video 在 style='RA'/'RB'/'RC' 時呼叫）：build → render → -14 LUFS → 成品驗證（1080x1920、音視訊長度）→ 原子換入 out。失敗丟例外，由呼叫端退回舊版型。"""
    import pipeline as P
    hd = f'{wd}/rd_{variant}'; shutil.rmtree(hd, ignore_errors=True)
    total, _ = build(variant, wd, date, hd, lines=lines, rhythm=rhythm)
    raw = render(wd, date, variant, hd); tmp = f'{wd}/video_rd{variant}.final.mp4'
    loud(raw, tmp); bad = P.hf_validate(tmp, total)
    if bad: raise RuntimeError(f'成品驗證不過: {bad}')
    os.replace(tmp, out); return total

if __name__ == '__main__':
    wd = os.path.abspath(sys.argv[1]); date = sys.argv[2]; v = sys.argv[3]; hd = f'{wd}/rd_{v}'; shutil.rmtree(hd, ignore_errors=True)
    total, info = build(v, wd, date, hd); print(v, f'總長 {total:.1f}s beats={len(info["beats"])} 對比={info["contrast"]}', flush=True)
    if '--no-render' not in sys.argv:
        t = time.time(); raw = render(wd, date, v, hd); out = f'{wd}/pilot_rd{v}.mp4'; print('渲染', f'{time.time() - t:.0f}s', 'LUFS/TP', loud(raw, out), out, flush=True)
