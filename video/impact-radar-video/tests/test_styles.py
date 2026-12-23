#!/usr/bin/env python3
"""風格註冊表／輪替／退路測試（不渲染）。用法: python3 tests/test_styles.py"""
import os, sys, re
from datetime import date, timedelta
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import style_registry as R, style_themes as T
fail = 0
def ok(c, m):
    global fail
    if not c: fail += 1; print('FAIL', m)
ok(sorted(R.STYLES) == [f'{i:02d}' for i in range(1, 31)], '30 個 id')
pool = R.rotation_pool(); ok(pool == sorted(R.STYLES) and len(pool) == 30, f'pool {pool}')
ok(all(k in T.THEMES for k in pool if k != '01'), '01 以外皆有模板')
ON = dict(style_rotation=True)
days = [str(date(2026, 12, 24) + timedelta(i)) for i in range(30)]
got = [R.pick(d, ON) for d in days]
for d, g in zip(days, got): print(d, g, R.STYLES[g]['name'])
want = [f'{(18 + i) % 30 + 1:02d}' for i in range(30)]   # 19,20…30,01…18
ok(got == want and got[0] == '19' and len(set(got)) == 30, f'滿池 30 天映射 {got}')
ok(all(a != b for a, b in zip(got, got[1:])) and R.pick('2027-01-23', ON) == '19', '每天換、30 天一輪')
ok(set(got) <= set(pool), '未完成風格不被選')
ok(R.pick('2026-12-23', ON) == '18', '錨點之前的日期也有值')
for d in days:
    ok(R.pick(d, {}) == '01' and R.pick(d, dict(style_rotation=False)) == '01' and R.pick(d, dict(style_rotation='false')) == '01', f'關閉回 01 {d}')
    ok(R.pick(d + '-e2', ON) == R.pick(d + '-trend', ON) == R.pick(d, ON), f'同日同風格 {d}')
ok(R.pick(days[0], dict(style_fixed='07')) == '07' and R.pick(days[0], dict(style_fixed=5, style_rotation=True)) == '05', '指定單一風格')
ok(R.pick(days[0], dict(style_fixed='99')) == '01', '不存在的指定 → 01')
_st = R.STYLES['24']; _st['enabled'] = False   # 淘汰：停用的 id 不輪到、指定也回 01
ok('24' not in R.rotation_pool() and R.pick(days[0], dict(style_fixed='24')) == '01' and len(R.rotation_pool()) == 29, '停用風格')
_st['enabled'] = True
# 動畫佇列：場景內一次一個
doc = '<div class="scene" data-t0="0.000" data-t1="6.000"><i data-t="0.40"></i><i data-t="0.45"></i><i data-tick="0.50"></i></div>'
ts = [float(x) for x in re.findall(r'data-(?:t|tick)="([\d.]+)"', T.serialize(doc))]
ok(all(b - a >= 0.45 for a, b in zip(ts, ts[1:])), f'序列化 {ts}')
print('失敗', fail); sys.exit(1 if fail else 0)
