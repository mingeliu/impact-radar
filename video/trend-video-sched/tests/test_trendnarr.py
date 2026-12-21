#!/usr/bin/env python3
"""新趨勢旁白測試（2026-12-21）：每句為完整句、標題中文化。執行：python3 -I tests/test_trendnarr.py（不需 TTS）。
trend_page.parse_trend 以檔案所在資料夾名當日期，故先複製到暫存的 DATE-trend 資料夾。"""
import os, sys, shutil, tempfile, re
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..')); sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video'))
import trend_page, trendnarr, narration
fail = 0
for f in ('sample_trend_a.txt', 'sample_trend_b.txt'):
    d = tempfile.mkdtemp(); os.makedirs(f'{d}/2026-12-21-trend'); shutil.copy(f'{H}/{f}', f'{d}/2026-12-21-trend/01_raw_trend.txt')
    t = trend_page.parse_trend(f'{d}/2026-12-21-trend/01_raw_trend.txt'); L, R = trendnarr.build(t)
    for l in L:
        body = l.split('。', 1)[-1] if l.startswith('第') and '維度，' in l else l
        parts = [x + '。' for x in re.split(r'。', l) if x.strip()]
        ok = all(narration.is_complete(x) for x in parts if not x.startswith('第') or '，' in x)
        fail += not ok; print('PASS' if ok else 'FAIL', f, l)
    ti = trendnarr.trend_title(t); ok = bool(ti) and len(re.findall(r'[A-Za-z]', ti)) <= len(ti) * 0.3 and len(ti) <= 34
    fail += not ok; print('PASS' if ok else 'FAIL', f, '中文標題:', ti)
    shutil.rmtree(d)
print('失敗', fail); sys.exit(1 if fail else 0)
