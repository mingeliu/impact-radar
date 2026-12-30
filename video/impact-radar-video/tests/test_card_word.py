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
print('失敗', bad); sys.exit(1 if bad else 0)
