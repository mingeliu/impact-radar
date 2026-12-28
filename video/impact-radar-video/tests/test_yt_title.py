#!/usr/bin/env python3
"""守門：晨報 YouTube 標題必含主鉤子（2026-12-28 E4btIeV2j0U 只剩受益股清單）。不連網。"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'social-publish'))
import platform_copy as p
p._LIVE['ok'] = False
want = {'2026-12-28': '美國向台灣買的金額超過中國，台股誰受惠？',
        '2026-12-28-e2': '台積電、日月光投控受惠，聯電承壓',
        '2026-12-28-e3': '緯穎、廣達受惠，創意承壓'}
fx = json.load(open(os.path.join(HERE, 'sample_yt_title_20261228.json'), encoding='utf-8'))
bad = 0
def check(name, meta, key, hook):
    global bad
    t = p.yt(meta, key)['title']
    ok = hook in t and t.endswith('台股受益股 #Shorts') and len(t) <= 60
    bad += not ok
    print('PASS' if ok else 'FAIL', name, len(t), t)
for m in fx: check(m['key'], m, m['key'], want[m['key']])
base = fx[0]
long_q = '超長提問標題' * 12 + '？'
check('超長提問型（截短不丟）', dict(base, title=long_q + ' #Shorts'), 'x', long_q[:40])
hook = '台積電、日月光投控、欣興電子、京元電子、矽格受惠，聯電承壓'
check('事件詞＋長鉤子（丟前綴不丟鉤子）', dict(base, hook_type='impact', event_title='Blackboard 中斷', lines=[hook + '。']), 'x', hook)
check('impact 型無 lines（退回標題）', dict(base, hook_type='impact', lines=[]), 'x', want['2026-12-28'])
sys.exit(1 if bad else 0)
