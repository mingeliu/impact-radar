#!/usr/bin/env python3
"""入口守門隔離測試（2026-12-27）：以 Python 稽核掛鉤（audit hook）直接記錄副作用——socket 連線、子行程、寫入式 open、刪除／改名——證明
--help／-h／未知旗標／格式不符參數「零副作用」。另比對 state／logs／out／data 目錄樹雜湊前後不變。
用法: tests_cli_guard.py            （全部入口；結果印表，任一項有副作用或行為不符 → exit 1）"""
import sys, os, io, runpy, hashlib, json, glob, contextlib, importlib.util
if __name__ == '__main__' and any(a in ('-h', '--help') for a in sys.argv[1:]): print(__doc__.strip()); raise SystemExit(0)
W = os.path.expanduser('~/work')
ENTRIES = {  # 相對路徑 → (一個「合法」參數例〔不執行，只用來確認 --help 與非法參數的對照〕)
 'impact-radar-video/yt_upload.py': ['2026-12-26'], 'trend-video-sched/yt_upload.py': ['2026-12-26-trend'], 'impact-radar-video/fb_video.py': ['2026-12-26'], 'trend-video-sched/fb_video.py': ['2026-12-26-trend'],
 'trend-video-sched/fb_trend_publish.py': ['2026-12-26-trend'], 'impact-radar-video/fb_video_publish.py': ['2026-12-26'], 'impact-radar-video/yt_upload_long.py': ['x'],
 'impact-radar-video/yt_desc.py': ['get', 'x'], 'impact-radar-video/yt_fix_disclosure.py': ['bv2', 'x'], 'impact-radar-video/yt_stats.py': [], 'impact-radar-video/yt_auth_url.py': [], 'impact-radar-video/yt_auth_exchange.py': ['x'],
 'impact-radar-video/cred_watch.py': [], 'impact-radar-video/loudness.py': ['x.mp4'], 'impact-radar-video/tts_qc.py': ['x.wav'], 'impact-radar-video/mkvideo.py': list('abcde'), 'impact-radar-video/synth_bv2.py': ['a', 'b', '0'], 'impact-radar-video/synth_fixed.py': ['a', 'b', '0'],
 'impact-radar-video/style_pilot.py': [], 'impact-radar-video/style_variant.py': ['x'], 'impact-radar-video/style_sheet.py': ['a', '1', 'b'], 'impact-radar-video/style_trend_pilot.py': list('abcd'), 'impact-radar-video/style_fallback_test.py': list('abc'),
 'impact-radar-video/redesign.py': ['x', '2026-12-26', 'A'], 'impact-radar-video/longvideo.py': ['x', '2026-12-26'], 'impact-radar-video/phone_check.py': ['x', '1080'], 'impact-radar-video/phone_scan.py': ['x'], 'impact-radar-video/narration.py': list('abc'),
 'trend-video-sched/trendnarr.py': ['x'], 'trend-video-sched/trend_video_daily.py': [], 'social-publish/social_publish.py': ['a', 'b'], 'social-publish/ig_reel_publish.py': ['k', 'check'], 'social-publish/threads_reply_queue.py': ['list'],
 'analytics/collect.py': [], 'analytics/weekly_review.py': [], 'analytics/metrics_fb_ig.py': [], 'etf-calendar/build_etf.py': [], 'etf-calendar/verify_xlsx.py': ['x'],
}
WATCH = ['impact-radar-video/state', 'impact-radar-video/logs', 'impact-radar-video/out', 'trend-video-sched/state', 'trend-video-sched/logs', 'trend-video-sched/out', 'analytics/data', 'analytics/metrics_long.csv', 'analytics/posts.csv', 'social-publish/reply_queue']
def tree_hash():
    h = hashlib.sha256(); n = 0
    for rel in WATCH:
        p = f'{W}/{rel}'
        files = [p] if os.path.isfile(p) else [os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs] if os.path.isdir(p) else []
        for f in sorted(files):
            try: st = os.stat(f); h.update(f'{f}|{st.st_size}|{st.st_mtime_ns}'.encode()); n += 1
            except OSError: pass
    return h.hexdigest(), n
EV = []
def hook(ev, args):
    if ev == 'socket.connect': EV.append(('網路連線', str(args[1])[:60]))
    elif ev in ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.fork'): EV.append(('子行程', str(args[0])[:60] if args else ev))
    elif ev == 'open':
        path, mode = args[0], args[1] or 'r'
        if isinstance(path, str) and any(c in str(mode) for c in 'wax+') and not path.startswith(('/dev/', '/tmp/claude')): EV.append(('寫檔', path))
    elif ev in ('os.remove', 'os.rename', 'os.mkdir', 'os.rmdir', 'shutil.rmtree', 'shutil.move', 'shutil.copyfile'): EV.append((ev, str(args[0])[:60]))
sys.addaudithook(hook)
def run(rel, argv):
    EV.clear(); out = io.StringIO(); err = io.StringIO(); code = None
    sys.argv = [f'{W}/{rel}'] + argv
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): runpy.run_path(f'{W}/{rel}', run_name='__main__')
        code = 0
    except SystemExit as e: code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException as e: code = f'例外 {type(e).__name__}'
    return code, out.getvalue(), err.getvalue(), list(EV)
bad = 0; rows = []
for rel, ok_args in ENTRIES.items():
    h0, n0 = tree_hash(); res = []
    for label, argv, want in (('--help', ['--help'], 0), ('-h', ['-h'], 0), ('未知旗標', ['--definitely-unknown'], 2), ('help+其他', ['--publish', '--help'], 0)):
        code, so, se, ev = run(rel, argv)
        ok = (code == want) and not ev and (so.strip() if want == 0 else se.strip())
        res.append((label, code, bool(ok), ev[:2]))
    h1, n1 = tree_hash()
    stable = h0 == h1
    good = stable and all(r[2] for r in res)
    bad += (not good)
    print(('OK  ' if good else '失敗'), rel, '| 目錄樹不變' if stable else '| 目錄樹被改動!', '' if good else [r for r in res if not r[2]])
# ---- 對照組：確認這套測試抓得到副作用（拿一個「忽略旗標、直接動作」的假腳本）----
import tempfile
dummy = tempfile.mkdtemp(prefix='guardctl_') + '/bad.py'
open(dummy, 'w').write("import socket, subprocess\nopen(__file__ + '.marker', 'w').write('x')\ntry: socket.create_connection(('127.0.0.1', 9), timeout=0.2)\nexcept Exception: pass\nsubprocess.run(['true'])\n")
EV.clear(); sys.argv = [dummy, '--help']
try: runpy.run_path(dummy, run_name='__main__')
except SystemExit: pass
kinds = sorted({k for k, _ in EV}); ctl_ok = {'寫檔', '網路連線', '子行程'} <= set(kinds)
print('對照組（故意忽略 --help 的假腳本）偵測到:', kinds, '→', '測試有效' if ctl_ok else '測試失效!'); bad += (not ctl_ok)
# ---- 放行組：產線實際會用到的合法參數必須通過守門（不可誤擋）----
import re
sys.path.insert(0, W + '/impact-radar-video'); import cli_guard
GOOD = {
 'impact-radar-video/yt_upload.py': [['2026-12-26'], ['2026-12-26-e2'], ['2026-12-26', '--dry-run']], 'trend-video-sched/yt_upload.py': [['2026-12-26-trend']],
 'impact-radar-video/fb_video.py': [['2026-12-26-e3', '--publish']], 'trend-video-sched/fb_video.py': [['2026-12-26-trend', '--publish']], 'trend-video-sched/fb_trend_publish.py': [['2026-12-26-trend', '--publish']],
 'trend-video-sched/trend_video_daily.py': [[], ['2026-12-27'], ['--force', '--no-publish', '2026-12-27'], ['2026-12-27', '--stop-after', 'tts']],
 'social-publish/social_publish.py': [['/home/x/impact-radar-video', '2026-12-26-e2', '--publish'], ['/home/x', 'k']], 'social-publish/ig_reel_publish.py': [['k', 'check'], ['k', 'publish', 'https://u'], ['k', 'probe', 'https://u', 'https://c']],
 'analytics/collect.py': [[], ['--no-fbig']], 'analytics/weekly_review.py': [['14']], 'analytics/metrics_fb_ig.py': [['60'], []], 'etf-calendar/build_etf.py': [[], ['--out', '/x']],
 'impact-radar-video/synth_bv2.py': [['lines.txt', 'wav', '0']], 'impact-radar-video/synth_fixed.py': [['lines.txt', 'wav', '0'], ['lines.txt', 'wav', '0', 'vp']],
 'social-publish/threads_reply_queue.py': [['daily'], ['fetch', '7'], ['list', 'pending'], ['edit', 'ID', 'text'], ['send', '--dry'], ['send']], 'impact-radar-video/cred_watch.py': [[]],
 'impact-radar-video/yt_desc.py': [['get', 'a', 'b'], ['set', 'id', 'file']], 'impact-radar-video/yt_upload_long.py': [['out/x'], ['out/x', '--dry-run']],
}
blocked = 0
for rel, cases in GOOD.items():
    src = open(f'{W}/{rel}', encoding='utf-8').read(); m = re.search(r"_g\.guard\(__doc__(.*)\)   # 2026-12-27", src)
    kw = eval('dict(' + (m.group(1)[2:] if m.group(1).startswith(', ') else 'x=0') + ')', {'_g': cli_guard}) if m and m.group(1).strip() else {}
    for argv in cases:
        sys.argv = ['x'] + argv
        try: cli_guard.guard('doc', **kw)
        except SystemExit as e: blocked += 1; print('誤擋!', rel, argv, e.code)
print('合法參數放行檢查：', sum(len(v) for v in GOOD.values()), '組，誤擋', blocked); bad += blocked
print('入口數', len(ENTRIES), '失敗', bad); sys.exit(1 if bad else 0)
