#!/usr/bin/env python3
"""字幕顯示層與節奏（2026-12-30）：標點清除、按詞斷行、字幕分段時間、句間停頓、字幕清單 captions.json。
旁白文字（lines.txt／meta.lines／TTS 輸入）一律不改，標點保留供韻律；這裡只決定畫面怎麼顯示。
節奏 v2＝單行短字幕、切點貼齊配音裡的實際停頓、句間停頓分級（鉤子後／名單前／含數字的句子停久一點）。
關閉：config.json 設 "rhythm": "v1"；v2 建置／渲染／驗證任一步失敗，呼叫端自動退 v1。"""
import array, json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
GAP = 0.3                 # v1 固定句間停頓
SP = '\u2002'             # 子句分隔：用半形寬空格取代逗號（直接刪掉會把兩句黏成一句）
MAXROW = 11               # 手機 390px：每行最多 11 字

# ---- 標點清除 ----
_QUOTES = re.compile(r'[「」『』《》〈〉【】“”‘’"]')
_PAUSE = re.compile(r'[，。！？、；：…—～（）()\[\]｛｝!?;]|(?<!\d)[,:]|[,:](?!\d)|(?<![A-Za-z0-9])\.|\.(?![A-Za-z0-9])')


def clean(s):
    """顯示用文字：拿掉標點；數字裡的小數點／千分位／比號、詞內連字號（世芯-KY）與百分號保留。"""
    s = _PAUSE.sub('\x00', _QUOTES.sub('', s or '')).strip('\x00 \t\n')
    return re.sub(r'[\s\x00]+', lambda m: SP if '\x00' in m.group(0) else ' ', s).strip()


def soft(s):
    """行內片段用：標點換成分隔空格，不修剪頭尾（呼叫端自己切段時用）。"""
    return _PAUSE.sub(SP, _QUOTES.sub('', s or ''))


def bare(s):
    """比對用：清標點後再拿掉所有空白。"""
    return re.sub(r'\s', '', clean(s))


def has_punct(s):
    return bool(_QUOTES.search(s) or _PAUSE.search(s))


# ---- 斷行 ----
_CN = '零一二三四五六七八九十百千萬兆億兩點'
UNIT = r'(?:億美元|兆美元|萬美元|億元|兆元|萬元|美元|個基點|個月|奈米|億|兆|萬|元|%|％|倍|成|檔|家|天|週|年)'
NUMCARD = re.compile(
    rf'百分之[{_CN}]+(?:至百分之[{_CN}]+)?|(?:\d{{4}}年)?\d{{1,2}}月\d{{1,2}}日|\d[\d,.]*\s?{UNIT}|[{_CN}]+(?:億美元|兆美元|億元|兆元|個基點|成|倍)')
_HOLD = re.compile(rf'\d|百分之|[{_CN}]{{2,}}(?:億|兆|萬|成|倍)')
_WORDS = re.compile(r'[A-Za-z0-9][A-Za-z0-9.&+\-]*(?: [A-Za-z0-9][A-Za-z0-9.&+\-]*)+|AI(?:終端|伺服器|晶片|智慧代理|平台)|[A-Za-z]{2,}式|第[一二三四五六七八九]維度|\d{4}年|\d{1,2}月(?!\d)')
# 斷詞器（簡體詞典）不認得、實際被切開過的台股用詞（「站／回39,000」「淨空／單」2026-12-31）
TERMS = ('淨空單', '淨多單', '站回', '站上', '重返', '跌破', '失守', '收復', '矽晶圓', '全尺寸', '封關日', '封關', '台指期', '夜盤', '賣超', '買超', '提款',
         '自營商', '供應鏈', '避風港', '台積電', '稀土', '反制', '軍售', '落日條款', '國會', '北約', '未證實', '提議', '漲價', '跌價', '合計', '三大法人', '內資')
_NOSTART = ('的', '了', '嗎', '呢', '吧', '著', '過', '們', '性', '化', '等')
_NOEND = ('與', '和', '及', '或', '把', '將', '被', '讓', '在', '是', '由', '對', '向', '從', '以', '於', '為', '的', '不', '更', '最', '可', '其')


def units(text, keep=()):
    """不可拆的最小單位：名單名稱、數字＋單位、英文詞組整個保留，其餘交給斷詞器。"""
    import opusvideo as O
    pats = [re.escape(k) for k in sorted((k for k in keep if k), key=len, reverse=True)] + [NUMCARD.pattern, _WORDS.pattern] + list(TERMS) + [r'\d[\d,.]*點']
    rx = re.compile('|'.join(f'(?:{p})' for p in pats))
    out, pos = [], 0
    for m in rx.finditer(text):
        out += O.tokens(text[pos:m.start()]) + [m.group(0)]; pos = m.end()
    return out + O.tokens(text[pos:])


def wrap(clause, maxrow=MAXROW, keep=()):
    """一個子句 → 多行（每行 ≤maxrow 字）：行數最少、長度平均、不在虛詞前後斷、不拆詞。單一詞超過 maxrow 就獨佔一行。"""
    n = lambda x: len(bare(x))
    if n(clause) <= maxrow:
        return [clause]
    u = units(clause, keep)
    best = [(0, [])] + [None] * len(u)
    target = n(clause) / math.ceil(n(clause) / maxrow)
    for j in range(1, len(u) + 1):
        for i in range(j - 1, -1, -1):
            row = ''.join(u[i:j]); size = n(row)
            if size > maxrow and j - i > 1:
                break
            if best[i] is None:
                continue
            cost = best[i][0] + 100 + (size - target) ** 2
            if i and (u[i].startswith(_NOSTART) or not n(u[i])):
                cost += 60
            if j < len(u) and u[j - 1].endswith(_NOEND):
                cost += 40
            if size < 3:
                cost += 80
            if best[j] is None or cost < best[j][0]:
                best[j] = (cost, best[i][1] + [row])
    return best[len(u)][1]


def rows_of(text, keep=(), maxrow=MAXROW):
    """整句 → 行清單（先依標點切子句，再按詞斷行；極短行併回相鄰行）。"""
    n = lambda x: len(bare(x))
    rows = []
    for c in re.findall(r'[^，。；：？！]+[，。；：？！]*', text):
        if c.strip():
            rows += wrap(c, maxrow, keep)
    out = []
    for r in rows:
        if out and n(r) <= 2 and n(out[-1] + r) <= maxrow:
            out[-1] += r
        elif n(r):
            out.append(r)
    return out


def segments(text, keep=(), rhythm='v1'):
    """整句 → 字幕段 [[row,…],…]。v1 每段最多兩行；v2 每段一行，只有太短的行（「受益股」）才和下一行併成兩行。"""
    rows = rows_of(text, keep)
    if rhythm != 'v2':
        return [rows[i:i + 2] for i in range(0, len(rows), 2)]
    segs, i = [], 0
    while i < len(rows):
        if len(bare(rows[i])) < 4 and i + 1 < len(rows):
            segs.append(rows[i:i + 2]); i += 2
        else:
            segs.append([rows[i]]); i += 1
    return segs


def show(rows):
    """一段字幕的顯示行（已清標點）。"""
    return [t for t in (clean(r) for r in rows) if t]


def html_rows(rows):
    import html
    return '<br>'.join(html.escape(x) for x in show(rows))


def numsize(num, width=780, top=132):
    """數字卡字級：依字寬縮到一行放得下。"""
    w = sum(0.62 if c.isascii() else 1 for c in num)
    return min(top, int(width / max(w, 1)))


def attempt(fn, cfg_path=os.path.join(HERE, 'config.json')):
    """fn(rhythm)：先跑現行節奏；v2 任何失敗退 v1（v1 再失敗才丟給呼叫端）。"""
    if setting(cfg_path) == 'v2':
        try:
            return fn('v2')
        except Exception as e:
            print(f'[rhythm] v2 失敗，退回 v1：{type(e).__name__}: {str(e)[:200]}', flush=True)
    return fn('v1')


# ---- 時間 ----
def pauses(pcm):
    """16k mono PCM 裡 ≥0.1 秒的靜音，回傳每段靜音結束時刻（秒）；下一段字幕貼在這裡出現。"""
    a = array.array('h'); a.frombytes(pcm); n = 320   # 20ms
    env = [max((abs(x) for x in a[i:i + n]), default=0) for i in range(0, len(a), n)]
    th = max(env, default=0) * 0.03
    out, run = [], 0
    for k, v in enumerate(env):
        if v <= th:
            run += 1
        else:
            if run >= 5 and k - run > 0:
                out.append(k * n / 16000)
            run = 0
    return out


def timing(segs, avail, pcm=None):
    """各字幕段在句內的 (起點, 長度)。預設按字數比例；給 pcm（v2）時，切點吸到 ±0.6 秒內最近的實際停頓。"""
    size = [max(1, len(bare(''.join(s)))) for s in segs]; tot = sum(size)
    cut = [0.0]
    for k in range(1, len(segs)):
        cut.append(sum(size[:k]) / tot * avail)
    if pcm is not None:
        ps = pauses(pcm)
        for k in range(1, len(cut)):
            lo = cut[k - 1] + 0.6; hi = avail - 0.5 * (len(cut) - k)
            near = [p for p in ps if abs(p - cut[k]) <= 0.6 and lo <= p <= hi]
            if near:
                cut[k] = min(near, key=lambda p: abs(p - cut[k]))
            cut[k] = max(cut[k], cut[k - 1] + 0.2)
    return [(c, (cut[k + 1] if k + 1 < len(cut) else avail) - c) for k, c in enumerate(cut)]


def gaps(lines, rhythm='v1'):
    """每句後面的停頓秒數。"""
    if rhythm != 'v2':
        return [GAP] * len(lines)
    out = []
    for k, l in enumerate(lines):
        nxt = lines[k + 1] if k + 1 < len(lines) else ''
        if k == 0 or nxt.startswith(('受益股', '受害股')) or re.match(r'第[一二三四]維度', nxt):
            g = 0.45                 # 鉤子後、名單／章節前：換段的拍子
        elif _HOLD.search(l):
            g = 0.55                 # 數字停留
        elif k == len(lines) - 1:
            g = GAP
        else:
            g = 0.2
        out.append(g)
    return out


def numbers(text):
    """本段要放大停留的數字（第一個）；沒有回 None。"""
    for m in NUMCARD.finditer(text):   # 單獨的年份不當重點數字
        w = m.group(0).strip()
        if len(w) <= 14 and not re.fullmatch(r'(19|20)\d{2}年', w): return w
    return None


def beats(segs, times, one=False):
    """字幕段 → 畫面節拍 [(起點, 長度, 文字, 數字或 None)]（v2）。名單／鉤子／結尾整句一拍（卡片不重播）；
    其他句子每兩段一拍，含數字的段落自己一拍。短於 1.2 秒的拍併進前一拍。"""
    if not segs:
        return []
    if one:
        return [(times[0][0], sum(d for _, d in times), ''.join(''.join(s) for s in segs), None)]
    out = []
    for s, (t, d) in zip(segs, times):
        text = ''.join(s); num = numbers(text)
        if out and not num and not out[-1][3] and out[-1][4] < 2:
            a = out[-1]; out[-1] = (a[0], t + d - a[0], a[2] + text, None, a[4] + 1)
        else:
            out.append((t, d, text, num, 1))
    merged = []
    for t, d, text, num, _ in out:
        if merged and d < 1.2 and not num:
            a = merged[-1]; merged[-1] = (a[0], t + d - a[0], a[2] + text, a[3])
        else:
            merged.append((t, d, text, num))
    return merged


def setting(cfg_path=os.path.join(HERE, 'config.json')):
    """現行節奏版本；讀不到一律 v2（失敗仍有 v1 退路）。"""
    try:
        return 'v1' if json.load(open(cfg_path, encoding='utf-8')).get('rhythm') == 'v1' else 'v2'
    except Exception:
        return 'v2'


def write_captions(outdir, lines, cues, rhythm, total):
    """畫面實際用的字幕清單（post_check 依此檢查標點／殘碼／截斷）。cues＝[(起點, 長度, [顯示行], 句號)]。
    字幕與旁白對不上（漏字、截斷）直接丟例外，讓呼叫端退版。"""
    want = bare(''.join(lines)); got = bare(''.join(''.join(c[2]) for c in cues))
    if want != got:
        raise ValueError(f'字幕與旁白不符（旁白 {len(want)} 字、字幕 {len(got)} 字）')
    json.dump(dict(rhythm=rhythm, total=round(total, 3), lines=lines,
                   cues=[dict(t=round(t, 3), d=round(d, 3), rows=rows, line=k) for t, d, rows, k in cues]),
              open(f'{outdir}/captions.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
