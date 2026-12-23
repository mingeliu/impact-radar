#!/usr/bin/env python3
"""新趨勢 main() 流程測試：暫存目錄；取件／配音／渲染為替身，不發布。涵蓋 01、風格成功、風格失敗退回 01、marker。
需本機有任一天的 trend-video-sched/out/*-trend/（取其 01_raw 與 wav）。"""
import glob, json, os, shutil, sys, tempfile
HOME = os.path.expanduser('~'); T = f'{HOME}/work/trend-video-sched'; sys.path.insert(0, T)
src = sorted(d for d in glob.glob(f'{T}/out/*-trend') if os.path.exists(f'{d}/01_raw_trend.txt'))[-1]
date = os.path.basename(src)[:10]; sys.argv = ['x', date, '--force', '--no-publish']
import trend_video_daily as D
sys.path.insert(0, D.PROD); import loudness
fail = 0
for cfg, broken, want in (('01', False, ('opuscar', '01', '01')), ('07', False, ('theme', '07', '07')), ('07', True, ('opuscar', '01', '07'))):
    tmp = tempfile.mkdtemp(); os.makedirs(f'{tmp}/state'); os.makedirs(f'{tmp}/out'); alerts, calls = [], []
    D.HERE, D.WD, D.STATE = tmp, f'{tmp}/out/x', f'{tmp}/state/x.json'; os.makedirs(D.WD)
    def fetch(): shutil.copy(f'{src}/01_raw_trend.txt', D.WD); return f'{D.WD}/01_raw_trend.txt'
    def run(cmd, **kw):   # 只替代配音：複製既有 wav（句數不足以最後一個補齊）
        n = len(open(f'{D.WD}/lines.txt', encoding='utf-8').read().split('\n')) - 1
        os.makedirs(f'{D.WD}/wav', exist_ok=True); w = sorted(glob.glob(f'{src}/wav/*.wav'))
        for i in range(n): shutil.copy(w[min(i, len(w) - 1)], f'{D.WD}/wav/{i:04d}.wav')
        return type('R', (), dict(returncode=0, stdout='', stderr=''))()
    def render(L, R, meta, wavd, out, style):
        calls.append(style)
        if broken and style != '01': raise RuntimeError('故意失敗（測試）')
        open(out, 'wb').write(b'v'); return 80.0
    D.fetch, D.run, D.render, D.pick_style, D.alert, D.log = fetch, run, render, (lambda c=cfg: c), alerts.append, (lambda m: None)
    loudness.normalize = lambda p: (-24, -24); sys.path.insert(0, D.PROD)
    rc = D.main(); m = json.load(open(f'{tmp}/state/{D.KEY}.video.json'))
    got = (m['renderer'], m['style'], m['style_selected'])
    good = rc == 0 and got == want and calls == ([cfg, '01'] if broken else [cfg]) and bool(alerts) == broken
    fail += not good; print('PASS' if good else 'FAIL', cfg, 'broken' if broken else '', got, calls); shutil.rmtree(tmp)
print('失敗', fail); sys.exit(1 if fail else 0)
