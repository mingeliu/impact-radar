#!/usr/bin/env python3 -I
"""新趨勢影音 旁白組稿（規則式，不呼叫 LLM）：鉤子 + 四維度×(標題句+內文句) + 結尾。
輸入 trend_page.parse_trend() 的 dict；輸出 lines（一行一句，已 sanitize）與 roles。每句 <= MAXC 字，於子句邊界截斷，保證以句號收尾。"""
import re, sys, os
sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video'))
MAXC = 56          # 每句上限（FB Reels 需 ≤90 秒，整支約 400 字內）
BUDGET = 350       # 全片字數預算；超過就由後往前捨棄各章第二句
DISC = '以上由人工智慧彙整，僅供資訊參考。完整四維度分析，在全球衝擊雷達的新趨勢頁。'

def sents(p):
    return [s.strip() + '。' for s in re.split(r'。', p) if len(s.strip()) >= 8]

DANGLE = '的與及在對將把和或是為從向於以被讓使由並而但'
def clip(s, maxc=MAXC):
    """於子句邊界截斷，句末不留懸空助詞；找不到合適邊界且整句不超過 maxc+12 則整句保留。"""
    s = re.sub(r'[「」『』]', '', s).strip().rstrip('。')
    if len(s) <= maxc: return s + '。'
    cuts = [m.start() for m in re.finditer(r'[，、；：]', s) if 12 <= m.start() <= maxc]
    while cuts:
        c = cuts.pop(); h = s[:c]
        if h[-1] not in DANGLE: return h + '。'
    return s + '。' if len(s) <= maxc + 12 else s[:maxc].rstrip(DANGLE + '，、；：') + '。'

def build(t):
    """t: parse_trend dict。回傳 (lines, roles)。roles: hook idx、chapters=[(a,b)]、disc idx、names、roman"""
    import narration
    secs = t['sections']; assert len(secs) == 4
    hp = secs[0][2][2] if len(secs[0][2]) > 2 else secs[0][2][0]          # 「核心痛點」段通常直指新聞事件，與第一維度首句不重複
    hs = [x for x in sents(hp) if len(x) >= 24] or sents(hp)
    lines = ['今日新趨勢：' + clip(hs[0], 40).rstrip('。') + '。']
    chapters = []
    for i, (rm, name, paras) in enumerate(secs):
        a = len(lines)
        s0 = sents(paras[0]); pool = [x for p in paras[1:] for x in sents(p)] + s0[1:]
        lines.append(f'第{"一二三四"[i]}維度，{name}。' + clip(s0[0], MAXC - len(name) - 5 + 6))
        pick = next((x for x in pool if 18 <= len(x) <= 70 and not x.startswith(('我', '筆者')) and x[:10] not in lines[-1]), None)
        if pick: lines.append(clip(pick, 46))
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
    disc = len(lines); lines.append(DISC)
    lines = [narration.sanitize(l) for l in lines]
    return lines, dict(hook=0, chapters=chapters, disc=disc, names=[s[1] for s in secs], roman=[s[0] for s in secs])

if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import trend_page
    t = trend_page.parse_trend(sys.argv[1]); L, R = build(t)
    for i, l in enumerate(L): print(i, len(l), l, '  <<LATIN/DIGIT>>' if re.search(r'[A-Za-z0-9]', l) else '')
    print(R)
