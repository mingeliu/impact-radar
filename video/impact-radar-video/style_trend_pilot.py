#!/usr/bin/env python3
"""新趨勢線套主題試點（不發布、不寫 state）。用法: style_trend_pilot.py TREND_OUT_DIR OUTDIR RENDER_SID BUILD_SID..."""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(4, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, shutil, sys, time
HOME = os.path.expanduser('~'); T = f'{HOME}/work/trend-video-sched'; sys.path.insert(0, T)
src, root, rsid, sids = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3], sys.argv[4:]
meta = json.load(open(f'{src}/meta.json', encoding='utf-8')); sys.argv = ['x', meta['date']]
import trend_video_daily as D, trendvideo
L, R = meta['lines'], meta['roles']; wavd = f'{src}/wav_fit' if os.path.isdir(f'{src}/wav_fit') else f'{src}/wav'
assert len(os.listdir(wavd)) == len(L), 'wav 與旁白句數不符'
for s in sids: trendvideo.build(L, R, meta, wavd, f'{root}/{s}/hf', f'{D.HF}/assets', s); print(s, 'build ok')
if rsid != '-':
    D.WD = f'{root}/{rsid}'; os.makedirs(D.WD, exist_ok=True); t0 = time.time()
    total = D.render(L, R, meta, wavd, f'{D.WD}/video_trend.mp4', rsid); print(rsid, 'render ok', round(total, 1), 's 旁白,', round(time.time() - t0), 's 渲染')
