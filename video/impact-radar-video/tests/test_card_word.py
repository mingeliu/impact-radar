#!/usr/bin/env python3
"""大字卡選詞：不單獨顯示裸短英文（AI／IC）與段落編號（第四維度）。不渲染。"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.append(os.path.expanduser('~/work/impact-radar-video/vendor'))
import redesign as R, redesign_board as B
bad = 0
def ok(cond, name):
    global bad
    bad += not cond; print('PASS' if cond else 'FAIL', name)
for line in ('實體AI若落地，相關零組件與系統廠的出貨結構才會改變。', 'IC設計廠與系統廠的毛利壓力需要持續追蹤。',
             'AI智慧代理的場景則更有延伸性。', '第四維度，未來演進與終極目標。', '第一維度，技術根因與核心痛點。'):
    for name, w in (('A', R.card_word(line, line, 0)), ('看板', B.keyword(line, line, 0))):
        ok(w and not R.weak_word(w) and not w.startswith(('第一維度', '第四維度')) and not w.endswith(('與', '和', '及', '的', '終')), f'{name} 「{line[:10]}…」→ {w}')
ok(not R.weak_word('CoWoS') and not R.weak_word('ASIC') and not R.weak_word('供應鏈'), '有資訊量的詞不受影響')
# 2026-12-30 詞組截半回歸：卡片文字必須是完整子句或 pick_kw 詞組
import re, hfvideo as HF, subtext as ST
for line in ('第四維度，未來演進與終極目標。我判斷這條路線會往政策平面標準化走。', 'AI智慧代理會是推動標準化的主要外力。',
             '台積電傳出明年擬調漲代工報價百分之五至百分之十，反映先進製程供不應求。', '法國AI新創Mistral AI揭露系統遭入侵，要求用戶輪換登入憑證。',
             '傳導路徑是客戶要求分散產能，台廠海外布局與國防自主訂單增加。'):
    whole = set(re.split(r'[，。；：、？！]', line)) | {line[a:b] for a, b in HF.pick_kw(line, limit=6)}
    off = 0
    for seg in ST.segments(line, (), 'v2'):
        txt = ''.join(seg); w = R.card_word(line, txt, off)
        ok(w in whole, f'A 「{txt}」→ {w}')
        k = B.keyword(line, txt, off)
        ok(k in whole or k in B.O.tokens(txt), f'看板 「{txt}」→ {k}')
        off += len(txt)
    html_ = R.kwbig(max(whole, key=len))
    ok(re.sub(r'<[^>]+>|\s', '', html_) == re.sub(r'\s', '', max(whole, key=len)), '長子句分行不掉字')
print('失敗', bad); sys.exit(1 if bad else 0)
