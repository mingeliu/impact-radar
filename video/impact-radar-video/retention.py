#!/usr/bin/env python3
"""完播率設計（2026-12-31）：開頭先給結果、中段問題結尾揭曉、一支只講一件事、超過約 3 秒的畫面加節拍。
規則式、不呼叫 LLM、不改配音聲音。關閉：config.json 設 "retention": false（回到原旁白與原版面節奏）。"""
import json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
STEP = 2.8                       # 同一畫面最久幾秒沒有變化
Q_MARK, A_MARK = '先留一個問題：', '答案揭曉：'
MAX_SENTS, MAX_CHARS = 4, 180    # 一支只講一件事：摘要句數／字數上限（第一句一定保留）
MAJOR = ('台積電', '鴻海', '聯發科', '台達電', '聯電', '廣達', '緯創', '緯穎', '中華電', '富邦金', '國泰金', '長榮', '陽明',
         '輝達', '蘋果', '三星', '海力士', '美光', '英特爾', '超微', '特斯拉', '微軟', '亞馬遜', '谷歌', 'Google')
FILLER = {'供應鏈', '衝擊', '重塑', '受益', '受害', '營收', '獲利', '相關', '影響', '目前', '同時', '此外', '另外', '因此'}
_YEAR = re.compile(r'^(19|20)\d{2}年?$')


def enabled():
    try:
        return json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8')).get('retention', True) is not False
    except FileNotFoundError:
        return True
    except Exception:
        return False


# ---- 一支只講一件事 ----
def one_topic(sents, report, keep_names):
    """第一句之後：開頭就在講別家公司（不在第一句、受益受害名單）的句子剔除；再套句數／字數上限（由後往前裁）。"""
    if not sents:
        return sents
    known = set(MAJOR) | set(re.findall(r'([一-鿿A-Za-z\-]{2,8}?)\s*[（(]?\d{4}[）)]?(?=[：:\s（(])', report))
    mine = sents[0] + ''.join(keep_names)
    out, size = [sents[0]], len(sents[0])
    for s in sents[1:]:
        side = next((n for n in known if s.startswith(n) and n not in mine), None)
        if side or len(out) >= MAX_SENTS or size + len(s) > MAX_CHARS:
            continue
        out.append(s); size += len(s)
    return out


# ---- 中段問題、結尾揭曉 ----
def morning_loop(horizons):
    """(問題, 答案, 剩下的時序句)。答案就是報告自己的中期（沒有就取最後一條）時序句，移到結尾唸；不新增任何事實。"""
    if len(horizons) < 2:
        return '', '', horizons
    i = next((i for i, h in enumerate(horizons) if h.startswith('一到三個月')), len(horizons) - 1)
    body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，', '', horizons[i])
    ask = '接下來最該盯哪個訊號？' if re.match(r'(觀察|關注|留意|追蹤|注意)', body) else '一到三個月內會怎麼走？'
    if i != next((j for j, h in enumerate(horizons) if h.startswith('一到三個月')), -1):
        ask = '接下來最該盯哪個訊號？'
    return f'{Q_MARK}{ask}答案最後揭曉。', A_MARK + horizons[i], horizons[:i] + horizons[i + 1:]


def trend_loop(last_name):
    """新趨勢：第四維度是『往後看』才埋問題（答案＝第四維度本身）。"""
    if not re.search(r'指標|觀察|下一步|未來|演進|後續|終極|方向', last_name):
        return '', ''
    return f'{Q_MARK}接下來該看什麼？答案最後揭曉。', A_MARK


def split_q(line):
    i = line.find(Q_MARK)
    return (line[:i], line[i:]) if i > 0 else (line, '')


def split_a(line, disclaimer_head='以上'):
    """結尾行 → (答案句, 其餘)。沒有答案回 ('', line)。"""
    if not line.startswith(A_MARK):
        return '', line
    i = line.find(disclaimer_head)
    return (line[:i], line[i:]) if i > 0 else ('', line)


# ---- 開頭先給結果 ----
def lead_with_result(title):
    """『某某結束了嗎：集邦估漲幅剩個位數』→ 結果放前面，只唸後半。其他原樣。"""
    m = re.match(r'^[^：:]{4,}(?:嗎|呢)？?[：:]\s*(.{6,})$', title)
    return m.group(1) if m else title


# ---- 字卡：不重複、不拿年份與虛詞當重點 ----
def candidates(line, txt, off):
    """本段字卡候選（優先序）：段內詞組 → 段內完整子句 → 整句其他詞組 → 其他子句。"""
    import hfvideo as HF
    spans = []
    for a, b in HF.pick_kw(line, limit=8):
        while a and line[a] in '0123456789,.' and (line[a - 1].isdigit() or (line[a - 1] in ',.' and line[a - 2:a - 1].isdigit())):
            a -= 1                   # 千分位／小數不可從中切開（39,075.91點）
        if b - a <= 12 or line[a:b].isascii(): spans.append((a, line[a:b]))
    clauses = [(m.start(), m.group(0).strip()) for m in re.finditer(r'[^，。；：？！]+', line)]
    clauses = [(a, c) for a, c in clauses if 3 <= len(c) <= 16]
    here = lambda xs: [w for a, w in xs if off <= a < off + len(txt)]
    rest = lambda xs: [w for a, w in xs if not off <= a < off + len(txt)]
    out = here(spans) + here(clauses) + rest(spans) + rest(clauses)
    return [w for w in out if w not in FILLER and not _YEAR.match(w) and not re.fullmatch(r'[A-Za-z]{1,3}|第[一二三四]維度|一點', w)]


def next_card(line, txt, off, used):
    """沒用過的下一張字卡；沒有就回 None（呼叫端沿用上一張並加節拍）。"""
    for w in candidates(line, txt, off):
        if not any(w in u or u in w for u in used):
            used.append(w)
            return w
    return None


def pack(rows, width=17):
    """結論條超過 3 行時併行（配合縮小字級），避免往下蓋到主舞台標題。"""
    out = []
    for r in rows:
        if out and len(re.sub(r'[\W_]', '', out[-1] + r)) <= width: out[-1] += r
        else: out.append(r)
    return out


# ---- 節拍 ----
def steps(t0, dur):
    n = max(1, math.ceil(dur / STEP - 1e-6))
    return [t0 + dur * j / n for j in range(1, n)]


def dots(bid, t0, dur):
    """長畫面底下的進度點（HTML, tweens）。"""
    at = steps(t0, dur)
    if not at:
        return '', []
    html = f'<div class="pd">{"".join(f"<i id=\"{bid}d{j}\"></i>" for j in range(len(at) + 1))}</div>'
    tw = [f'tl.set("#{bid}d0",{{backgroundColor:"#ffffff"}},{t0:.2f});']
    tw += [f'tl.set("#{bid}d{j + 1}",{{backgroundColor:"#ffffff"}},{t:.2f});' for j, t in enumerate(at)]
    return html, tw


DOTS_CSS = '.beat .bi{position:relative}.pd{position:absolute;left:0;top:100%;margin-top:22px;display:flex;gap:22px}.pd i{width:34px;height:34px;border-radius:17px;background:rgba(255,255,255,.22);display:block}'


def flip(sel, t0, dur, on, off):
    """字卡切換：每一步反色＋放大回彈。on／off＝(底色, 字色)。"""
    tw = []
    for j, t in enumerate(steps(t0, dur)):
        bg, fg = on if j % 2 == 0 else off
        tw.append(f'tl.set("{sel}",{{backgroundColor:"{bg}",color:"{fg}"}},{t:.2f});')
        tw.append(f'tl.fromTo("{sel}",{{scale:1.2}},{{scale:1,duration:0.35,ease:"back.out(2)",immediateRender:false}},{t:.2f});')
    return tw


def spotlight(ids, t0, dur, bg='#ffd400'):
    """名單逐列點亮：卡片進場後，每一步放大其中一列。"""
    tw, prev = [], None
    for j, t in enumerate(steps(t0, dur)):
        cur = ids[j % len(ids)]
        if prev == cur and j % 2:   # 只有一列：亮框一步開、一步關（停留狀態要不同，不是彈一下就回原樣）
            tw.append(f'tl.set("#{cur}",{{scale:1,boxShadow:"none"}},{t:.2f});'); continue
        if prev and prev != cur:
            tw.append(f'tl.set("#{prev}",{{scale:1,boxShadow:"none"}},{t:.2f});')
        tw.append(f'tl.fromTo("#{cur}",{{scale:1.12}},{{scale:1.04,duration:0.35,ease:"back.out(2)",immediateRender:false}},{t:.2f});')
        tw.append(f'tl.set("#{cur}",{{boxShadow:"0 0 0 10px {bg}"}},{t:.2f});')
        prev = cur
    return tw
