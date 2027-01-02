#!/usr/bin/env python3 -I
"""Opuscar 風格（深色新聞包裝）動態版：資料驅動的 HyperFrames composition 產生器。
風格啟發：Lemo-Opuscar news-package by Lemomo（commit 439b98a；見 CREDITS-opuscar.md）。規則為自寫模板碼，不含該 repo 任何程式或風格文件原文，不依賴其函式庫。
介面與 hfvideo.build 相同：build(lines, wav_dir, date, final_text, outdir, src_assets) → 總秒數；由 pipeline.make_hf 以同一個 HyperFrames 渲染器出片。
只用標準庫。任何結構辨識/版面失敗丟例外，由 pipeline 退回 HyperFrames 版 → 靜態版。
版面不依賴瀏覽器量測：Python 端以字寬估算把每段文字預先斷行（不切數字/英文詞）、縮字或加 …，HTML 內全部 nowrap 絕對定位。
台股色：受益 lemon ▲、受害灰 ▼，不用紅綠。"""
import wave, os, json, html, re, shutil, math
import hfvideo
from hfvideo import GAP, NUM, pick_kw

W, H = 1080, 1920
MX = 56; CW = W - 2 * MX            # 左右邊界、內容寬 968
C = dict(bg='#121417', cream='#F4F1E8', lemon='#F2CF1D', gold='#D4B064', gray='#9aa0aa', card='#1B1E23')
CLOSE = set('，。、！？；：）」』》,.!?;:)%…')
OPEN = set('（「『《(')


# ---------------------------------------------------------------- 文字量測 / 斷行（估算，偏保守）
def cw(ch):
    o = ord(ch)
    if ch == ' ': return .3
    if o < 128:
        if ch.isupper(): return .70
        if ch.isalnum(): return .62
        return .40
    return 1.0

def tw(text, fs): return sum(cw(c) for c in text) * fs * 1.04 + 3

TOK = re.compile(NUM.pattern + r"|[A-Za-z0-9][A-Za-z0-9.,%$+/'_#&\-]*|.", re.S)

_JB = {}
DOMAIN_WORDS = ['承壓', '受惠', '受益', '受害', '訂單', '結構', '供應鏈', '伺服器', '散熱', '出貨', '營收', '獲利', '毛利', '先進封裝', '晶圓代工', '半導體', '晶片', '管制', '關稅', '貿易戰', '短期', '長期', '中期',
                '衝擊', '轉型', '模型', '公司', '台廠', '業者', '市場', '預期', '庫存', '客戶', '議價', '算力', '雲端', '龍頭', '代工', '品牌', '設計', '服務', '需求', '拋售', '重挫', '大漲', '大跌', '下修', '上修', '不變', '改變', '轉變', '增加', '減少', '提升', '下滑', '成長', '維持', '持平', '大增', '暴增', '放緩', '加速', '擴大', '縮小', '調整', '壓力', '風險', '機會', '趨勢', '政策', '法案', '消息', '財報', '股價', '市值', '產能', '產業', '企業', '國際', '美國', '中國', '台灣', '全球', '資金', '投資', '成本', '價格', '競爭', '合作', '布局', '擴產', '減產', '受限', '放行', '禁令', '補貼', '重組', '整合', '分歧', '回升', '回落', '美中', '中美', '北京', '華府', '川普', '輝達', '台積電', '聯發科', '日月光', '日月光投控', '聯電', '南亞科', '緯穎', '廣達', '技嘉', '鴻海', '華碩', '宏碁']
TW_WORDS = ['程式碼', '帳號', '金鑰', '地緣', '協力廠', '複製', '推動', '接下來', '場景', '雷達', '觀望', '合規', '供不應求', '上市櫃', '僅為', '排程', '系統廠', '全球衝擊雷達', '新趨勢', '出貨', '資安', '演進', '落地', '量產', '遞延', '製程']
_T2S = None
def simp(text):
    """逐字繁轉簡（只給斷詞器看，字數不變）：jieba 詞典是簡體，繁體詞會被拆開（金／鑰、地／緣、程式／碼）。
    對照表＝vendor/opencc/dictionary/TSCharacters.txt（opencc-python-reimplemented 0.1.7）；缺檔就原樣（fail-open）。"""
    global _T2S
    if _T2S is None:
        _T2S = {}
        try:
            for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vendor/opencc/dictionary/TSCharacters.txt'), encoding='utf-8'):
                k, v = l.rstrip('\n').split('\t')
                if len(k) == 1: _T2S[ord(k)] = v.split()[0][0]
        except Exception: pass
    return text.translate(_T2S)

def _jieba():
    """CJK 斷詞（2026-12-26）：避免『模／型』『伺服／器』『承／壓』被斷行拆開；jieba 在 vendor/，缺少就退回逐字（fail-open）。"""
    if 'j' not in _JB:
        try:
            import sys as _s; _v = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vendor')
            if _v not in _s.path: _s.path.insert(0, _v)
            import jieba; jieba.setLogLevel(60)
            for w in DOMAIN_WORDS + TW_WORDS: jieba.add_word(simp(w), 3000)
            _JB['j'] = jieba
        except Exception: _JB['j'] = None
    return _JB['j']

def tokens(text):
    raw = TOK.findall(text); jb = _jieba()
    if not jb: return raw
    out, run = [], ''
    def flush():
        nonlocal run
        if run:
            i = 0
            for w in jb.cut(simp(run), HMM=False):   # 切點用簡體找，文字取原文
                if w: out.append(run[i:i + len(w)]); i += len(w)
            run = ''
    for t in raw:
        if len(t) == 1 and '\u4e00' <= t <= '\u9fff': run += t
        else: flush(); out.append(t)
    flush(); return out

PUNCT_ONLY = set('，。、；：！？,.;:!?…）」』』》】 ')
def _orphan(line, width, fs):
    """最後一行只剩 ≤2 個有效字（或寬度不到 18%）＝落單字。"""
    core = ''.join(c for c in line if c not in PUNCT_ONLY)
    return len(core) <= 2 or tw(line, fs) < 0.18 * width

def balance(ls, text, width, fs):
    """末行落單字時，逐步縮窄斷行寬度重排（行數不變）；找不到就維持原樣。"""
    if len(ls) < 2 or not _orphan(ls[-1], width, fs): return ls
    for k in range(1, 15):
        l2 = wrap(text, width * (1 - 0.03 * k), fs)
        if len(l2) == len(ls) and not _orphan(l2[-1], width, fs): return l2
    return ls

def wrap(text, width, fs):
    """貪婪斷行；英數詞/數字整個不切；行首禁標點、行尾禁開括號。"""
    lines, cur = [], ''
    for t in tokens(text):
        if t == '\n': lines.append(cur); cur = ''; continue
        if cur and tw(cur + t, fs) > width and not (t in CLOSE):
            if cur[-1] in OPEN and len(cur) > 1: lines.append(cur[:-1]); cur = cur[-1] + t
            else: lines.append(cur); cur = t.lstrip() if t == ' ' else t
        else: cur += t
    if cur: lines.append(cur)
    return [l.rstrip() for l in lines] or ['']

def ellipsize(lines, width, fs, maxlines):
    """超過 maxlines：保留前 maxlines 行，末行以 token 為單位去尾加 …（不切數字/英文詞中間）。"""
    if len(lines) <= maxlines: return lines
    out = lines[:maxlines]; toks = tokens(out[-1])
    while toks and tw(''.join(toks) + '…', fs) > width: toks.pop()
    while toks and toks[-1] in '，、；： ': toks.pop()
    out[-1] = ''.join(toks) + '…'; return out

def fit(text, width, height, hi, lo, lh=1.3):
    """回傳 (字級, 行列表)。先在 hi..lo 找放得下的最大字級；長數字/英文詞太寬時再縮到 24；仍放不下則在 lo 字級截斷加 …"""
    text = re.sub(r'\s+', ' ', text).strip()
    for fs in list(range(hi, lo - 1, -2)) + list(range(lo - 2, 23, -2)):
        ls = wrap(text, width, fs)
        if len(ls) * fs * lh <= height and max(tw(l, fs) for l in ls) <= width: return fs, balance(ls, text, width, fs)
        if fs <= lo and fs > 24 and fs - 2 < lo:
            # 低於 lo 只為了容納過寬的單一詞，不為了多塞行數
            if max(tw(l, fs) for l in ls) <= width: break
    ls = wrap(text, width, lo); maxl = max(1, int(height / (lo * lh)))
    if max(tw(l, lo) for l in ls) > width:   # 單詞過寬：縮到放得下
        fs = lo
        while fs > 24 and max(tw(l, fs) for l in wrap(text, width, fs)) > width: fs -= 2
        lo = fs; ls = wrap(text, width, lo); maxl = max(1, int(height / (lo * lh)))
    return lo, ellipsize(ls, width, lo, maxl)

def fit1(text, width, hi, lo):
    """單行：縮字到 lo，仍太寬則加 …。"""
    text = re.sub(r'\s+', ' ', text).strip()
    for fs in range(hi, lo - 1, -2):
        if tw(text, fs) <= width: return fs, text
    toks = tokens(text)
    while toks and tw(''.join(toks) + '…', lo) > width: toks.pop()
    return lo, ''.join(toks).rstrip('，、；： ') + '…'

def trunc(text, nchar):
    """依字數截斷加 …，以 token 為單位（不切數字/英文詞）。"""
    if len(text) <= nchar: return text
    out = ''
    for t in tokens(text):
        if len(out) + len(t) > nchar: break
        out += t
    return out.rstrip('，、；： ') + '…'


# ---------------------------------------------------------------- 資料解析
def parse_event(final_text):
    """04_final 第一則事件：標題、受益/受害（名稱、代碼、理由）。缺什麼就回空，不丟例外（版面會優雅省略）。"""
    out = dict(title='', ben={}, harm={})
    try:
        m = re.search(r'^I\.\s.*?(?=^II\.\s|\Z)', final_text, re.S | re.M); ev = m.group(0) if m else ''
        first = ev.splitlines()[0] if ev else ''
        out['title'] = first.split('. ', 1)[1].strip() if '. ' in first else ''
        for key, pat in (('ben', r'^受益股：\s*\n(.*?)(?:\n\s*\n|^受害股|\Z)'), ('harm', r'^受害股：\s*\n(.*?)(?:\n\s*\n|^核心影響|\Z)')):
            mm = re.search(pat, ev, re.S | re.M)
            for l in (mm.group(1).splitlines() if mm else []):
                b = re.match(r'\s*[•·\-\*]\s*(.+?)\s*[：:]\s*(.*)$', l)
                if not b: continue
                head, reason = b.group(1), b.group(2).strip().rstrip('。')
                nm = head.split()[0] if head.split() else ''
                cd = re.search(r'\b(\d{4,6}[A-Z]?)\b', head)
                if '，' in reason: reason = reason.split('，', 1)[1]      # 前半是公司簡介，後半是影響理由（沿用 04_final 原句，不改寫）
                if nm: out[key][nm] = dict(code=cd.group(1) if cd else '', reason=reason.strip())
    except Exception: pass
    return out


def split_roles(lines):
    """鉤子 + 摘要 0~N 句 + 受益股/受害股（任一可缺）+ 時序 0~4 句 + 免責。"""
    n = len(lines)
    ib = next((i for i, l in enumerate(lines) if l.startswith('受益股：')), None)
    ih = next((i for i, l in enumerate(lines) if l.startswith('受害股：')), None)
    if n < 3: raise ValueError(f'旁白結構無法辨識 ben={ib} harm={ih} n={n}')
    if ib is None and ih is None:   # 沒有個股（2026-01-02）：以第一句時序當分界
        firstst = next((i for i, l in enumerate(lines[1:-1], 1) if l.startswith(('短期一週內', '一到三個月', '三個月以上'))), n - 1); lastst = firstst - 1
        if firstst < 2: raise ValueError('旁白結構無法辨識：沒有事件句')
    else:
        firstst = min(x for x in (ib, ih) if x is not None); lastst = max(x for x in (ib, ih) if x is not None)
    if not (1 <= firstst <= lastst + 1 and lastst < n - 1): raise ValueError(f'旁白結構位置不合 ben={ib} harm={ih} n={n}')
    hz = list(range(lastst + 1, n - 1))
    if len(hz) > 4: raise ValueError(f'時序段數 {len(hz)} 超出 4')
    return dict(hook=0, sums=list(range(1, firstst)), ben=ib, harm=ih, hz=hz, disc=n - 1)


def names_of(line):
    body = line.split('：', 1)[1].rstrip('。')
    return [x.strip() for x in re.split(r'[、，,]', body) if x.strip()][:6]


def kws(text):
    """事件/衝擊句的重點字卡（<=3）；沒有可用關鍵字就退為首個子句。回傳 [(文字, 在句中位置比例)]。"""
    def clause(a):
        pos = 0
        for part in re.split(r'([，。、？；：])', text):
            if part and pos <= a < pos + len(part) and part not in '，。、？；：': return part
            pos += len(part)
        return ''
    out = [(text[a:b], a / max(1, len(text)), clause(a)) for a, b in pick_kw(text, 3)]
    if not out:
        cl = re.split(r'[，。、？；：]', text)[0] or text
        out = [(trunc(cl, 12), 0.1, '')]
    return out


# ---------------------------------------------------------------- HTML 元件
def esc(s): return html.escape(s, quote=True)

def attrs(a):
    return ''.join((f' {k}="{v}"' if k == 'id' else f' data-{k.replace("_", "-")}="{v}"') for k, v in a.items() if v is not None)

def div(cls, style, inner='', **a):
    return f'<div class="{cls}" style="{style}"{attrs(a)}>{inner}</div>'

def text(lines, x, y, fs, color, lh=1.25, cls='b', w=None, align='left', extra='', **a):
    """絕對定位多行文字（每行 nowrap，行間 <br>）。"""
    if isinstance(lines, str): lines = [lines]
    ww = f'width:{w}px;' if w else ''
    st = f'left:{x}px;top:{y}px;{ww}font-size:{fs}px;line-height:{round(fs * lh)}px;color:{color};text-align:{align};{extra}'
    return div(f'abs tx {cls}', st, '<br>'.join(esc(l) for l in lines), **a)

def th(lines, fs, lh=1.25): return len(lines if not isinstance(lines, str) else [lines]) * round(fs * lh)


def build(lines, wav_dir, date, final_text, outdir, src_assets):
    roles = split_roles(lines); ev = parse_event(final_text)
    os.makedirs(f'{outdir}/assets', exist_ok=True)
    pcm, durs = b'', []
    for k in range(len(lines)):
        w = wave.open(f'{wav_dir}/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); pcm += d + b'\0\0' * int(16000 * GAP); durs.append(len(d) / 2 / 16000 + GAP)
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'): shutil.copyfile(f'{src_assets}/{f}', f'{outdir}/assets/{f}')
    ST = [sum(durs[:k]) for k in range(len(durs))]; TOTAL = sum(durs)
    at = lambda k, frac: ST[k] + 0.12 + frac * max(0.1, durs[k] - GAP - 0.2)

    # ---- 字幕條（strap）幾何：全片統一高度，字級目標 >=54px，依最長句決定高度（<=400）
    SW = 878; SFS_HI, SFS_LO = 58, 40
    straps = {}
    import subtext as SUB; shown = [SUB.clean(l) for l in lines]   # 字幕不帶標點
    for k, l in enumerate(shown): straps[k] = fit(l, SW, 5 * 58 * 1.3, SFS_HI, 54, 1.3)
    for k, l in enumerate(shown):             # 54px 放不下（超過 5 行）才降級，仍保證全文（極端才加 …）
        if straps[k][0] < 54 or len(straps[k][1]) > 5 or ''.join(straps[k][1]).replace(' ', '') != re.sub(r'\s+', '', l): straps[k] = fit(l, SW, 400 - 40, 54, SFS_LO, 1.3)
    SUB.write_captions(outdir, lines, [(ST[k], durs[k], straps[k][1], k) for k in range(len(lines))], 'v1', TOTAL)
    SH = max(250, min(400, max(len(v[1]) * round(v[0] * 1.3) for v in straps.values()) + 44))
    STOP = 1636 - SH; TABTOP = STOP - 56; AB = TABTOP - 40; AT = 250

    def strap_html(ks, tab, scene_start, first=False):
        items = ''
        for i, k in enumerate(ks):
            fs, ls = straps[k]; a, b = ST[k], ST[k] + durs[k]
            tb = round(len(ls) * fs * 1.3)
            items += div('si', f'left:30px;top:0;width:{SW}px;height:{SH}px', div('abs tx b', f'left:0;top:{(SH - tb) // 2}px;font-size:{fs}px;line-height:{round(fs * 1.3)}px;color:#121417;white-space:nowrap', '<br>'.join(esc(x) for x in ls)),
                         strap=f'{a:.3f},{b:.3f}', first=1 if (i == 0 and first) else 0, last=1 if i == len(ks) - 1 else 0)
        return (div('tab b', f'left:{MX}px;top:{TABTOP}px', esc(tab)) + div('strap cont', f'left:{MX}px;top:{STOP}px;width:{CW}px;height:{SH}px', items + div('end', '')))

    src_line = div('src tx', f'left:{MX}px;top:1654px;width:{CW}px', 'SOURCE: 全球衝擊雷達 · AI 彙整新聞 · ' + esc(date))
    scenes = []   # (t0, t1, html)

    def scene(t0, t1, body): scenes.append((t0, t1, f'<div class="scene" data-t0="{t0:.3f}" data-t1="{t1:.3f}"><div class="fins"></div>{body}</div>'))
    def kicker(txt_): return text(txt_, MX, 262, 26, C['gold'], cls='mono')

    # ---- 共用 rundown：事件/衝擊/個股/時間軸（有資料才列）
    hz = roles['hz']; sums = roles['sums']
    ben = names_of(lines[roles['ben']]) if roles['ben'] is not None else []
    harm = names_of(lines[roles['harm']]) if roles['harm'] is not None else []
    jb = _jieba()
    if jb:
        for _nm in ben + harm: jb.add_word(simp(_nm), 8000)   # 個股名稱整詞不拆（『聯／電』『日月光投／控』）
    def kwtxt(k): return '・'.join(t for t, _, _ in kws(lines[k]))
    rd = [('事件', 'EVENT', kwtxt(sums[0]) if sums else trunc(ev['title'] or lines[0], 16))]
    if len(sums) > 1: rd.append(('衝擊', 'IMPACT', kwtxt(sums[1])))
    if ben or harm: rd.append(('個股', 'STOCKS', '・'.join(x for x in ((f'{len(ben)} 檔受益 ▲' if ben else ''), (f'{len(harm)} 檔受害 ▼' if harm else '')) if x)))
    if hz:
        wh = [lines[k].partition('，')[0] for k in hz]
        rd.append(('時間軸', 'TIMELINE', f'{len(hz)} 段' + (f'・{trunc(wh[0], 6)} → {trunc(wh[-1], 6)}' if len(hz) > 1 else f'・{trunc(wh[0], 8)}')))

    def rundown(y0, rh, gap, fs_zh, fs_val, hl_window=None, ticks_at=None):
        out = ''
        for i, (zh, en, val) in enumerate(rd):
            y = y0 + i * (rh + gap); vfs, vt = fit1(val, CW - 104 - 28 - 190 - 120, fs_val, 26)
            inner = text(f'{i + 1:02d}', -92, (rh - round(fs_zh * 1.25)) // 2, round(fs_zh * 1.1), C['bg'], w=80, align='center', cls='bb', extra='-webkit-text-stroke:0;')
            inner += text(zh, 28, (rh - round(fs_zh * 1.25)) // 2, fs_zh, C['cream']) + text(vt, 28 + 190, (rh - round(vfs * 1.25)) // 2, vfs, C['gold'])
            if ticks_at is not None: inner += div('ok', f'right:26px;top:{(rh - 64) // 2}px', '✓', tick=f'{ticks_at + i * 0.5:.2f}')
            hl = None
            if hl_window: a, step = hl_window; hl = f'{a + i * step:.2f},{a + (i + 1) * step:.2f}'
            out += div('row cont', f'left:{MX}px;top:{y}px;width:{CW}px;height:{rh}px', inner, hl=hl)
        return out

    # ================= 場景 0：鉤子（第 0 幀即完整：標題 + 鉤子 strap + rundown，無入場動畫）
    b = kicker(f'IMPACT RADAR · {date} · 台股誰受益誰受害')
    y = 306; mm = NUM.search(lines[0])
    if mm and len(mm.group(0)) <= 6:
        bt = mm.group(0); bfs = min(300, int(CW / max(1.0, sum(cw(c) for c in bt) * 1.08)))
        b += text(bt, 40, y, bfs, C['lemon'], lh=1.05, cls='bb', extra='letter-spacing:-4px;'); y += round(bfs * 1.05) + 22
    rh = 76 if len(rd) >= 4 else 104; rgap = 10; rb = AB - (len(rd) * (rh + rgap) - rgap)
    tfs, tl_ = fit(ev['title'] or lines[0].rstrip('？。'), CW, max(150, rb - 30 - y), 72 if mm else 112, 44, 1.3)
    b += text(tl_, MX, y, tfs, C['cream'], lh=1.3)
    step = max(0.5, (durs[0] - 1.3) / max(1, len(rd)))
    b += rundown(rb, rh, rgap, 40 if rh < 100 else 48, 36 if rh < 100 else 40, hl_window=(0.8, step))
    b += strap_html([0], '事件 EVENT', 0, first=True) + src_line
    scene(0, ST[1], b)
    nxt = lambda k: ST[k + 1] if k + 1 < len(lines) else TOTAL

    # ================= 事件 / 衝擊：標題 + 字卡（跟著配音點亮）
    for n, k in enumerate(sums):
        zh, en = ('事件', 'EVENT') if n == 0 else ('衝擊', 'IMPACT')
        b = kicker(f'{en} · {date}') + text(f'{zh}', MX, 300, 112, C['lemon'], lh=1.15, cls='bb')
        cards = kws(lines[k]); nc = len(cards); top = 470; ch = min(290, (AB - top - (nc - 1) * 18) // nc)
        for i, (kt, frac, cl) in enumerate(cards):
            y = top + i * (ch + 18); has = bool(cl) and cl != kt
            kfs, kl = fit(kt, CW - 90, ch - 40 - (60 if has else 0), 150 if nc == 1 else 120, 48, 1.15)
            inner = text(kl, 40, 0, kfs, C['lemon'], lh=1.15, cls='bb'); hk = th(kl, kfs, 1.15); ctx = ''
            if has: cf, ct = fit1(cl, CW - 80, 34, 24); ctx = text(ct, 42, 0, cf, C['gold']); hk += 14 + round(cf * 1.25)
            y0 = (ch - 8 - hk) // 2; inner = text(kl, 40, y0, kfs, C['lemon'], lh=1.15, cls='bb') + (text(ct, 42, y0 + th(kl, kfs, 1.15) + 14, cf, C['gold']) if has else '')
            b += div('card cont', f'left:{MX}px;top:{y}px;width:{CW}px;height:{ch}px', inner, a='up', t=f'{min(max(ST[k] + 0.2, at(k, frac)), ST[k] + 0.5 + i * 0.9):.2f}')
        b += strap_html([k], f'{zh} {en}', ST[k]) + src_line
        scene(ST[k], nxt(k), b)

    # ================= 個股（受益 ▲ lemon / 受害 ▼ 灰；台股色不用紅綠）
    def stock_scene(k, names, is_ben):
        n = len(names); info = ev['ben' if is_ben else 'harm']; accent = C['lemon'] if is_ben else C['gray']
        b = kicker(('BENEFICIARIES' if is_ben else 'AT RISK') + f' · {date}')
        b += text('受益股 ▲' if is_ben else '受害股 ▼', MX, 300, 112, C['lemon'] if is_ben else C['cream'], lh=1.15, cls='bb')
        top = 470; gap = 14 if n <= 4 else 8; rh = min(250 if n > 2 else 340, (AB - top - (n - 1) * gap) // n)
        bs = 100 if n <= 3 else (84 if n == 4 else 64)
        tx_w = CW - 34 - bs - 70
        for i, nm in enumerate(names):
            d = info.get(nm) or next((v for kk, v in info.items() if kk.startswith(nm) or nm.startswith(kk)), {}); code = d.get('code', ''); reason = d.get('reason', '')
            nfs0 = (110 if n <= 2 else 84) if n <= 3 else (68 if n == 4 else 56); cfs = (40 if n <= 2 else 34) if n <= 3 else (30 if n == 4 else 26)
            done = False
            for rsn in ((reason, '') if (reason and n <= 4) else ('',)):      # 放不下就整段省略理由（不留空、不溢出）；2026-12-26：>=5 檔時理由字級太小（手機看不清、貼卡底）一律省略，只留名稱＋代碼
                for nfs in range(nfs0, 35, -2):
                    nf, nt = fit1(nm, tx_w - (0 if n <= 3 or not code else tw(code, cfs) + 24), nfs, 36)
                    rfs = max(22, ((40 if n <= 2 else 34) if n <= 3 else (32 if n == 4 else 28)) - (nfs0 - nfs) // 3); rl = []; rfs2 = 0
                    if rsn:
                        if n > 3: rfs2, rt = fit1(rsn, tx_w, rfs, 22); rl = [rt]
                        else: rfs2, rl = fit(rsn, tx_w, 2 * rfs * 1.3, rfs, 26, 1.3)
                    hc = round(nf * 1.2) + (round(cfs * 1.25) if (code and n <= 3) else 0) + ((len(rl) * round(rfs2 * 1.3) + 6) if rl else 0)
                    if hc <= rh - 8 - (30 if n > 3 else 16): done = True; break   # 2026-12-26：>3 檔時上下各留較多內距，理由不貼卡底
                if done: break
            y0 = 8 + (rh - 8 - hc) // 2; inner = ''
            if code and n <= 3: inner += text(code, 34, y0, cfs, C['gold'], cls='mono'); y0 += round(cfs * 1.25)
            inner += text(nt, 34, y0, nf, C['cream'], lh=1.2, cls='bb')
            if code and n > 3: inner += text(code, 34 + tw(nt, nf) + 20, y0 + round(nf * 1.2) - round(cfs * 1.25) - 4, cfs, C['gold'], cls='mono')
            y0 += round(nf * 1.2)
            if rl: inner += text(rl, 34, y0 + 6, rfs2, C['gold'], lh=1.3)
            sym = '▲' if is_ben else '▼'
            bst = f'left:{CW - 30 - bs}px;top:{8 + (rh - 8 - bs) // 2}px;width:{bs}px;height:{bs}px;border-radius:{bs // 2}px;font-size:{round(bs * .48)}px;line-height:{bs - (0 if is_ben else 14)}px;' + ('background:#F2CF1D;color:#121417' if is_ben else 'border:7px solid #9aa0aa;color:#F4F1E8')
            inner += div('abs b sym', bst, sym)
            ti = max(ST[k] + 0.4, at(k, (lines[k].find(nm) / max(1, len(lines[k])))) - 0.1) if lines[k].find(nm) >= 0 else ST[k] + 0.5 + i * 0.45
            b += div('card cont', f'left:{MX}px;top:{top + i * (rh + gap)}px;width:{CW}px;height:{rh}px;border-top-color:{accent};' + ('' if is_ben else 'background:#16181c'), inner, a='up', t=f'{ti:.2f}')
        b += strap_html([k], '個股 STOCKS ' + ('▲' if is_ben else '▼'), ST[k]) + div('src tx', f'left:{MX}px;top:1654px;width:{CW}px', 'SOURCE: AI 彙整新聞 · 股價資料見完整報告')
        scene(ST[k], nxt(k), b)
    if roles['ben'] is not None and ben: stock_scene(roles['ben'], ben, True)
    if roles['harm'] is not None and harm: stock_scene(roles['harm'], harm, False)

    # ================= 時間軸（1~4 段，一個舞台橫跨全部時序句）
    if hz:
        nh = len(hz); S0 = ST[hz[0]]; E0 = nxt(hz[-1])
        b = kicker(f'TIMELINE · {date}') + text('時間軸', MX, 300, 112, C['lemon'], lh=1.15, cls='bb')
        top = 470; gap = 16; ch = min(380 if nh == 1 else 300, (AB - top - (nh - 1) * gap) // nh); tl_h = nh * ch + (nh - 1) * gap
        b += div('abs', f'left:112px;top:{top}px;width:10px;height:{tl_h}px;background:#2a2f37') + div('abs', f'left:112px;top:{top}px;width:10px;height:0px;background:#F2CF1D', grow=f'{S0:.2f},{E0 - 0.5:.2f},{tl_h}')
        for i, k in enumerate(hz):
            when, _, desc = lines[k].partition('，')
            if not desc: when, desc = f'第{i + 1}階段', lines[k]
            desc = desc.rstrip('。'); y = top + i * (ch + gap); cwid = CW - 120 - 56
            wfs = 76 if ch >= 340 else 64 if ch >= 250 else (52 if ch >= 170 else 44)
            wf, wt = fit1(when, cwid - 90, wfs, 30)
            dfs, dl = fit(desc, cwid - 60 - 20, ch - 8 - round(wf * 1.2) - 36, (60 if nh == 1 else 50) if nh <= 2 else 44, 26, 1.3)
            dot = div('abs b dot', f'left:-88px;top:{(ch - 58) // 2}px;width:58px;height:58px;border-radius:29px;font-size:34px;line-height:58px;text-align:center', str(i + 1), hl=f'{ST[k] + 0.05:.2f},{TOTAL + 1:.2f}', a='fade', t=f'{S0 + 0.1 + i * 0.2:.2f}')
            inner = dot + text(wt, 30, 14, wf, C['lemon'], lh=1.2, cls='bb') + text(dl, 30, 14 + round(wf * 1.2) + 8, dfs, C['cream'], lh=1.3)
            inner += div('ok', f'right:26px;top:22px', '✓', tick=f'{ST[k] + durs[k] - 0.5:.2f}')
            b += div('card cont tcard', f'left:{MX + 120}px;top:{y}px;width:{cwid + 56}px;height:{ch}px', inner, a='left', t=f'{S0 + 0.1 + i * 0.2:.2f}', hl=f'{ST[k] + 0.05:.2f},{ST[k] + durs[k]:.2f}', dim=1)
        b += strap_html(hz, '時間軸 TIMELINE', S0) + src_line
        scene(S0, E0, b)

    # ================= 結尾：rundown 打勾 + 聲明
    k = roles['disc']; b = kicker(f'RECAP · {date}')
    rh2 = 120; rg2 = 16; b += rundown(330, rh2, rg2, 46, 34, ticks_at=ST[k] + 0.3)
    wy = 330 + len(rd) * (rh2 + rg2) + 40
    wf, wl = fit('AI 彙整 ‧ 非投資建議', CW, 100, 66, 40, 1.25)
    b += text(wl, MX, wy, wf, C['lemon'], w=CW, align='center', cls='bb', a='pop', t=f'{ST[k] + 0.4:.2f}')
    b += text('完整報告 impact-radar.mingeliu.workers.dev', MX, wy + round(wf * 1.25) + 24, 30, C['gold'], w=CW, align='center')
    b += strap_html([k], '聲明 NOTICE', ST[k]) + div('src tx', f'left:{MX}px;top:1654px;width:{CW}px', 'SOURCE: 全球衝擊雷達 · AI 彙整新聞')
    scene(ST[k], TOTAL + 1, b)

    scenes.sort(key=lambda s: s[0])
    wipes = [s[0] for s in scenes[1:]]
    CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'opusvideo.css'), encoding='utf-8').read()
    JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'opusvideo.js'), encoding='utf-8').read()
    chrome = (div('abs', 'left:0;top:0;width:1080px;height:190px;z-index:50;pointer-events:none',
                  div('plate', 'left:520px;top:62px;width:500px;height:96px') + div('abs', 'left:508px;top:62px;width:14px;height:96px;background:#121417')
                  + div('abs brand b', 'left:556px;top:66px;width:440px;height:60px;font-size:50px;line-height:60px;color:#121417;white-space:nowrap', '全球衝擊雷達')
                  + div('abs mono', 'left:558px;top:124px;font-size:18px;color:#121417;white-space:nowrap;letter-spacing:3px', 'AI NEWS · 台股影響')
                  + div('abs mono', f'left:{MX}px;top:84px;font-size:34px;color:#D4B064;letter-spacing:3px', esc(date))
                  + div('abs mono', f'left:{MX}px;top:132px;font-size:18px;color:#F4F1E8;opacity:.7', 'TAIWAN STOCKS · IMPACT'))
              + div('', 'position:absolute;left:0;top:0;width:0;height:8px;background:#F2CF1D;z-index:51', id='progbar')
              + div('mono foot', f'left:{MX}px;top:1700px;width:{CW}px', '僅供資訊參考 · 非投資建議 · AI 彙整與合成語音'))
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>impact-radar {date}</title>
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
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc)
    return TOTAL
