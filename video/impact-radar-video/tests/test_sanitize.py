#!/usr/bin/env python3
"""旁白清理測試（2026-12-21）：保留英數型號，只清股票代碼括號／會讓 TTS 中止的連字號。
執行：python3 -I tests/test_sanitize.py（不需 TTS）。"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import narration

KEEP = ['B300', 'B200', 'GB200', 'RTX5090', 'H100', 'A100', 'ESP32', 'NVL72', 'iPhone16', 'HBM3E']
CASES = [  # (輸入, level, 期望)
    ('輝達B300晶片出貨。', 1, '輝達B300晶片出貨。'),
    ('搭載RTX5090顯卡。', 1, '搭載RTX5090顯卡。'),
    ('採用ESP32-S3晶片。', 1, '採用ESP32 S3晶片。'),
    ('H100-SXM模組缺貨。', 1, 'H100 SXM模組缺貨。'),
    ('GB200 NVL72 機櫃。', 1, 'GB200 NVL72機櫃。'),
    ('2025-12-21 發布。', 1, '2025-12-21發布。'),
    ('金額約NT$ 500億。', 1, '金額約億。'),
    ('輝達B300晶片出貨。', 2, '輝達B晶片出貨。'),   # level2 才退回舊的剔除數字（某句 TTS 失敗後的升級清理）
]
fail = 0
for src, lv, want in CASES:
    got = narration.sanitize(src, lv)
    ok = got == want; fail += not ok
    print(('PASS' if ok else 'FAIL'), f'L{lv}', repr(src), '->', repr(got), '' if ok else f'(期望 {want!r})')
for k in KEEP:
    got = narration.sanitize(f'市場關注{k}供應。', 1); ok = k in got; fail += not ok
    print(('PASS' if ok else 'FAIL'), 'keep', k, '->', repr(got))
# 股票代碼：由 pipeline.strip_codes 處理，型號不受影響
import importlib; sys.argv = ['x']; pl = importlib.import_module('pipeline')
for src, want in [('台積電（2330）擴產。', '台積電擴產。'), ('台積電(2330)擴產。', '台積電擴產。'), ('受益股：台積電2330、聯發科2454。', '受益股：台積電、聯發科。'),
                  ('輝達B300與RTX5090。', '輝達B300與RTX5090。'), ('GB200機櫃出貨。', 'GB200機櫃出貨。')]:
    got = pl.strip_codes(src); ok = got == want; fail += not ok
    print(('PASS' if ok else 'FAIL'), 'codes', repr(src), '->', repr(got), '' if ok else f'(期望 {want!r})')
print('失敗', fail); sys.exit(1 if fail else 0)
