#!/usr/bin/env python3
"""clicks_long 可疑標記與真下載排除（不連網）：python3 -I video/analytics/test_click_flags.py"""
import csv, os, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import collect as C, two_column as T
R = lambda ev, ch, topic, n, bot=0: dict(d='2026-12-31', ev=ev, ch=ch, topic=topic, n=n, bot=bot)
rows = [R('landing', 'yt', f'M1231-E{i}', 3) for i in (1, 2, 3)] + [R('xlsx', 'yt', f'M1231-E{i}', 1) for i in (1, 2, 3)] \
    + [R('landing', 'ig', 'M1231-E1', 1), R('landing', 'fb', 'M1231-E1', 3), R('landing', 'fb', 'M1231-E2', 2), R('landing', 'fb', 'M1231-E3', 6),
       R('xlsx', 'fb', 'T0101', 1), R('xlsx', 'direct', '', 34, 1)]
F = C.click_flags(rows)
assert F == ['疑自動抓取'] * 7 + [''] * 5, F
C.A = T.A = tempfile.mkdtemp(); C.clicks = lambda: rows; C.write_clicks()
assert T.etf_real_downloads('2026-12-31') == 1, T.etf_real_downloads('2026-12-31')
print('ALL OK')
