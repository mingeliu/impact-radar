#!/usr/bin/env python3
"""產生版面壓力測試素材（長標題、6+6 檔、長理由；靜音 wav）。用法: style_variant.py OUTDIR"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import narration
out = sys.argv[1]; os.makedirs(f'{out}/wav', exist_ok=True)
title = '台灣半導體供應鏈與人工智慧伺服器族群面臨跨國監管與關稅雙重夾擊 台積電日月光廣達緯穎等重量級權值股短中長期影響全面盤點'
reason = '主要供應全球大型雲端服務業者高階運算平台所需之先進製程與封裝測試產能，訂單能見度與毛利率同步承受壓力'
def rows(names): return '\n'.join(f'• {n} {c} (現價 NT 100)：公司簡介，{reason}' for n, c in names)
ft = f'''I. {title}
FB鉤子：{title}
摘要：{reason}。{reason}。

受益股：
{rows([('台積電', 2330), ('日月光投控', 3711), ('世界先進', 5347), ('台達電子工業', 2308), ('中華精測', 6510), ('信驊科技', 5274)])}

受害股：
{rows([('緯穎科技服務', 6669), ('技嘉', 2376), ('聯發科', 2454), ('瑞昱半導體', 2379), ('臻鼎投資控股', 4958), ('祥碩', 5269)])}

核心影響：{reason}。

影響時序：
短（1週內）：{reason}
中（1-3月）：{reason}
長（3個月以上）：{reason}
'''
p, lines = narration.build(ft)
open(f'{out}/04_final.txt', 'w').write(ft); open(f'{out}/lines.txt', 'w').write('\n'.join(lines) + '\n')
for k, l in enumerate(lines):
    with wave.open(f'{out}/wav/{k:04d}.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * int(16000 * min(14, max(3, len(l) / 5))))
print(len(lines))
