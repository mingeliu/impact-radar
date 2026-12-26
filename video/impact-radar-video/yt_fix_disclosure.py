#!/usr/bin/env python3
"""回改 YouTube 說明欄的 AI 揭露句為實際引擎並回讀（2026-12-25）。用法: yt_fix_disclosure.py bv2|bluemagpie VIDEO_ID...
需 OAuth 含 youtube.force-ssl（yt_auth_url.py --manage → yt_auth_exchange.py）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(2, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, subprocess, tempfile, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import voice_engine as V, yt_desc as Y
eng, ids = sys.argv[1], sys.argv[2:]; t = Y.tok()
for v in ids:
    it = Y.get(v, t); d = it['snippet']['description']; n = V.fix_text(d, eng)
    if n == d: print(v, '已是正確揭露句，略過'); continue
    f = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8'); f.write(n); f.close()
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'yt_desc.py'), 'set', v, f.name], capture_output=True, text=True); os.unlink(f.name)
    back = Y.get(v, Y.tok())['snippet']['description']
    print(v, r.stdout.strip() or r.stderr.strip()[:120], '| 回讀:', [l for l in back.split('\n') if '揭露' in l][:1])
