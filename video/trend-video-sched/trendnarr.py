#!/usr/bin/env python3 -I
"""新趨勢影音 旁白組稿（規則式，不呼叫 LLM）：鉤子 + 四維度×(標題句+內文句) + 結尾。
輸入 trend_page.parse_trend() 的 dict；輸出 lines（一行一句，已 sanitize）與 roles。每句 <= MAXC 字，於子句邊界截斷，保證以句號收尾。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import re, sys, os
sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video'))
MAXC = 56          # 每句上限（FB Reels 需 ≤90 秒，整支約 400 字內）
BUDGET = 350       # 全片字數預算；超過就由後往前捨棄各章第二句
DISC = '以上由人工智慧彙整，僅供資訊參考。完整四維度分析，在全球衝擊雷達的新趨勢頁。'

def sents(p):
    return [s.strip() + '。' for s in re.split(r'。', p) if len(s.strip()) >= 8]

DANGLE = '的與及在對將把和或是為從向於以被讓使由並而但'
def clip(s, maxc=MAXC):
    """回傳『完整句』或 None。2026-12-21：只在 ，／； 子句邊界截斷（不再於頓號截斷，避免『由規劃、記憶、工具。』這種沒說完的句子），
    截出的句子必須通過 narration.is_complete；找不到就回 None，由呼叫端改選別句。"""
    import narration
    s = re.sub(r'[「」『』]', '', s).strip().rstrip('。')
    if len(s) <= maxc and narration.is_complete(s + '。'): return s + '。'
    cuts = [m.start() for m in re.finditer(r'[，；]', s) if 12 <= m.start() <= maxc]
    while cuts:
        c = cuts.pop(); h = s[:c]
        if h[-1] not in DANGLE and narration.is_complete(h + '。'): return h + '。'
    if len(s) <= maxc + 12 and narration.is_complete(s + '。'): return s + '。'
    return None

def first_clip(cands, maxc):
    for x in cands:
        r = clip(x, maxc)
        if r: return r
    return None

def trend_title(t, n=30):
    """中文標題（取代 repo 路徑等英文主題）：由第一章首段首句抽出『是…』之後的主旨；抽不到則用鉤子句。回傳 ≤n 字的完整片語或 None。"""
    import narration
    try: s0 = sents(t['sections'][0][2][0])[0].rstrip('。')
    except Exception: return None
    m = re.search(r'，是(.+)$', s0[:60]) or re.search(r'^[^，]{0,24}?(?:處理|解決|瞄準)的(?:核心)?(?:問題)?是(.+)$', s0)
    g = (m.group(1) if m else s0)
    g = re.sub(r'(?:的問題|的需求|的缺口)$', '', g).strip('，、； ')
    g = narration.zh(g)
    if len(g) > n:
        cuts = [x.start() for x in re.finditer(r'，', g) if 8 <= x.start() <= n]
        g = g[:cuts[-1]] if cuts else None
    if not g or g[-1] in DANGLE or g.count('「') != g.count('」') or re.search(r'[、「]', g[-1:]):
        subj = re.sub(r'(?:真正|主要|最|核心)?(?:解決|處理|瞄準|針對)的$', '', s0.split('，')[0]).strip()   # 後備：句子的主詞（如『車牌辨識攝影機』）
        g = (subj + '的新趨勢') if 2 <= len(subj) <= 16 and not re.match(r'(這|該|此|它|其|我|筆者)', subj) and '「' not in subj else None
    return g

def build(t):
    """t: parse_trend dict。回傳 (lines, roles)。roles: hook idx、chapters=[(a,b)]、disc idx、names、roman"""
    import narration
    secs = t['sections']; assert len(secs) == 4
    hp = secs[0][2][2] if len(secs[0][2]) > 2 else secs[0][2][0]          # 「核心痛點」段通常直指新聞事件，與第一維度首句不重複
    hs = [x for x in sents(hp) if len(x) >= 24] or sents(hp)
    hs = [x for x in hs if not x.startswith(('我', '筆者'))] or hs     # 第一人稱不當鉤子
    hk = first_clip(hs, 40) or clip(hs[0], 70) or hs[0]
    try: tt = (trend_title(t, 22) or trend_title(t, 28) or '').strip().rstrip('。')   # 2026-12-27：22 字抽不到時放寬到 28（12-26 因此退回舊鉤子）
       # 2026-12-26：前 3 秒鉤子＝『新趨勢：』＋中文題目（與 YT 標題同源，≤22 字，是一句有立場的論斷）
    except Exception: tt = ''
    R = getattr(narration, "_retention", lambda: None)()
    lines = ['新趨勢：' + tt + '。'] if 6 <= len(tt) <= 28 else ['今日新趨勢：' + hk.rstrip('。') + '。']
    core = ''
    if R:   # 開頭先給結果：不先唸欄目名（畫面已有「新趨勢」標籤），問句式題目只唸結果那半
        core = R.lead_with_result(tt) if 6 <= len(tt) <= 28 else hk.rstrip('。')
        lines = [core + '。']
    chapters = []
    for i, (rm, name, paras) in enumerate(secs):
        a = len(lines)
        s0 = sents(paras[0]); pool = [x for p in paras[1:] for x in sents(p)] + s0[1:]
        if core: s0 = [x for x in s0 if core not in x] or s0   # 第一維度不把鉤子再唸一次
        lines.append(f'第{"一二三四"[i]}維度，{name}。' + (first_clip(s0, MAXC - len(name) - 5 + 6) or ''))
        pk = first_clip([x for x in pool if 18 <= len(x) <= 70 and not x.startswith(('我', '筆者')) and x[:10] not in lines[-1]], 46)
        if pk: lines.append(pk)
        chapters.append((a, len(lines) - 1))
    tot = sum(len(l) for l in lines) + len(DISC)
    for k in (3, 2, 1, 0):            # 超預算：由第四章往前捨棄第二句
        if tot <= BUDGET: break
        a, b = chapters[k]
        if b > a:
            tot -= len(lines[b]); lines[b] = None; chapters[k] = (a, a)
    if None in lines:                 # 重新編號
        keep = [i for i, l in enumerate(lines) if l is not None]; m = {o: n for n, o in enumerate(keep)}
        lines = [lines[i] for i in keep]; chapters = [(m[a], m[a] if a == b else m[b]) for a, b in chapters]
    try: follow, variant = narration.follow_reason('trend', f"{t.get('topic', '')} {lines[0]}")
    except Exception: follow, variant = '', 'none'   # 生成失敗沿用原結尾
    if R:   # 中段問題併在第二章首句尾（超時裁剪不會裁到首句），答案＝第四章
        q, a = R.trend_loop(secs[3][1])
        if q:
            lines[chapters[1][0]] += q; k4 = chapters[3][0]; lines[k4] = a.rstrip('：') + '。' + lines[k4]
    disc = len(lines); lines.append(DISC + follow)   # 追蹤句併在聲明句尾；不計入 BUDGET，超時長由 fit_len 處理
    lines = [narration.sanitize(l) for l in lines]
    return lines, dict(hook=0, chapters=chapters, disc=disc, names=[s[1] for s in secs], roman=[s[0] for s in secs], follow=follow, follow_variant=variant)

if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import trend_page
    t = trend_page.parse_trend(sys.argv[1]); L, R = build(t)
    for i, l in enumerate(L): print(i, len(l), l, '  <<LATIN/DIGIT>>' if re.search(r'[A-Za-z0-9]', l) else '')
    print(R)
