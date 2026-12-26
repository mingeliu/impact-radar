#!/usr/bin/env python3
"""退路故意失敗實測（不發布、不寫 state、不寫正式 log）。用法: style_fallback_test.py SRC_DIR DATE OUTDIR [SID] [SID]
情境 A：風格版面產生丟例外 → 應退回 01 opuscar 實際出片。情境 B：風格＋opuscar＋HyperFrames 全壞 → 靜態版。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(3, 4))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pipeline as P, style_themes, opusvideo, hfvideo
src, date, root = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3]); os.makedirs(root, exist_ok=True)
sid = sys.argv[4] if len(sys.argv) > 4 else '07'   # 要故意弄壞的風格
def plog(m, f='x'): print(m, flush=True); open(f'{root}/fallback.log', 'a').write(m + '\n')
P.log = plog; P.alert = lambda d, m: plog(f'[ALERT] {d} {m}')
def boom(*a, **k): raise RuntimeError('故意失敗（測試）')
lines = [l.strip() for l in open(f'{src}/lines.txt', encoding='utf-8') if l.strip()]
def prep(n):
    wd = f'{root}/{n}'; os.makedirs(wd, exist_ok=True)
    for f in ('04_final.txt', 'lines.txt', 'hero.png'): shutil.copyfile(f'{src}/{f}', f'{wd}/{f}')
    shutil.copytree(f'{src}/wav', f'{wd}/wav', dirs_exist_ok=True); return wd
real = style_themes.build; style_themes.build = boom
wd = prep('A'); r = P.make_video(wd, lines, f'{wd}/hero.png', date, f'{wd}/video.mp4', sid)
assert r == 'opuscar' and os.path.getsize(f'{wd}/video.mp4') > 200000, r; plog(f'A PASS renderer={r}')
opusvideo.build = boom; hfvideo.build = boom
wd = prep('B'); r = P.make_video(wd, lines, f'{wd}/hero.png', date, f'{wd}/video.mp4', sid)
assert r == 'static' and os.path.getsize(f'{wd}/video.mp4') > 200000, r; plog(f'B PASS renderer={r}')
