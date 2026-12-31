#!/usr/bin/env python3
"""大字卡／關鍵詞卡的千分位數字不截頭（2026-12-31「9,871.67點」顯示成「871.67點」）＋詞表保留 Google 原文。不連網、不渲染：
用產線 venv 跑 python -B video/tools/test_number_card.py"""
import os, re, sys
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'impact-radar-video'); sys.path.insert(0, H)
sys.path.append(os.path.expanduser('~/work/impact-radar-video/vendor'))
import redesign as R, redesign_board as B, hfvideo as HF, subtext as ST, retention as RT, narration as N

bad = 0
def ok(cond, name):
    global bad
    bad += not cond; print('PASS' if cond else 'FAIL', name)

FULL = re.compile(r'\d+(?:,\d{3})*(?:\.\d+)?')
def whole(w, line):
    """卡片裡出現的每個數字都必須是原句的完整數字（不是某個數字的一段）。"""
    return all(x in FULL.findall(line) for x in FULL.findall(w))

CASES = [('9,871.67點創紀錄，但沒有達到萬點。', '9,871.67點'), ('收38,835.27點。', '38,835.27點'),
         ('指數今年盤中高點49,968.92點，沒有站上5萬點。', '49,968.92點'), ('台股2026年漲9,871點創紀錄。', '9,871點'),
         ('成交值約9,871億元。', '9,871億'), ('股價由1,550元到2,150元。', '1,550元'), ('單日下跌1,234,567元。', '1,234,567元')]
for line, num in CASES:
    picks = [line[a:b] for a, b in HF.pick_kw(line, limit=8)]
    ok(num in picks and all(whole(p, line) for p in picks), f'pick_kw {num} → {picks}')
    a, k = R.card_word(line, line, 0), B.keyword(line, line, 0)
    ok(whole(a, line), f'A 版卡 {line[:12]} → {a}')
    ok(whole(k, line), f'看板卡 {line[:12]} → {k}')
    off = 0
    for seg in ST.segments(line, (), 'v2'):   # 字幕分段後逐段取卡
        txt = ''.join(seg)
        for name, w in (('A', R.card_word(line, txt, off)), ('看板', B.keyword(line, txt, off))):
            ok(whole(w, line), f'{name} 分段「{txt}」→ {w}')
        off += len(txt)
    c = RT.candidates(line, line, 0)
    ok(all(whole(w, line) for w in c), f'完播率字卡候選 {c}')
    shown = re.sub(r'<[^>]+>', '', R.kwbig(num))
    ok(shown == num, f'kwbig 完整顯示 {num} → {shown}')

got = N.zh('Google預期2027年Google Cloud與Nvidia、TSMC合作，google的AI Agent上線')
ok('谷歌' not in got and got.count('Google') == 2 and 'google的' in got, f'Google 保留原文 → {got}')
ok(all(w in got for w in ('輝達', '台積電', '雲端', 'AI智慧代理')), '詞表其他詞照舊轉換')
ok('Google' in N.sanitize('Google的TPU產量。') and '谷歌' not in N.sanitize('Google的TPU產量。'), '配音輸入保留 Google')
s = ['鴻海今天公告營收。', 'Google另外宣布漲價。']
ok(RT.one_topic(s, '', []) == s[:1], '單一主題規則仍把 Google 當公司名')
sys.path.append(os.path.join(H, '..', 'social-publish'))
import platform_copy as PC
meta = dict(title='台股漲9,871點創紀錄，離萬點差128點 #Shorts', event_title='台股全年漲9871點創紀錄', description='摘要。\n受益股：台積電\n受害股：追高部位', lines=['台股漲9,871點創紀錄，離萬點差128點。'])
t = PC.formula_title(meta, '台股漲9,871點創紀錄，離萬點差128點', '台股受益股 #Shorts')
ok('9，871' not in t and t.count('創紀錄') == 1, f'YT 標題不拆千分位、不重複 → {t}')
q = PC._statement(dict(meta, lines=['台股全年上漲超過9,871點，誰受惠？']))
ok(q == '台股全年上漲超過9,871點', f'平述句不拆千分位 → {q}')
q = PC._statement(dict(meta, lines=['台股今年創下紀錄，漲9,871點誰受惠？']))
ok(q == '台股今年創下紀錄', f'問句尾段含千分位仍整段去掉 → {q}')
ok(R.hook_fit(4, 92) == (92, 230), '鉤子 4 行以內版面不變')
h, m = R.hook_fit(5, 92)
ok(h * 1.25 * 5 <= 460 and m == 170, f'鉤子 5 行縮字 → {h}px／大數字 {m}px')
print('ALL OK' if not bad else f'{bad} FAIL'); sys.exit(1 if bad else 0)
