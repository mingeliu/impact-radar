#!/usr/bin/env python3
"""發文連結守門測試（2026-12-29）：全程假 FB、假 HEAD、暫存目錄，不連外、不發文。用法：python3 test_link_gate.py"""
import contextlib, io, os, shutil, struct, subprocess, sys, tempfile, types, urllib.error, urllib.request, zlib

V = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hermes', 'vault-scripts')
T = tempfile.mkdtemp(prefix='linkgate_'); S = os.path.join(T, 'scripts'); os.makedirs(S)
os.environ['HOME'] = T  # 不讀正式 .env、告警檔寫在暫存目錄
for f in os.listdir(V):
    if f.endswith('.py'):
        src = open(os.path.join(V, f), encoding='utf-8').read().replace('/home/HERMES_USER', T)
        open(os.path.join(S, f), 'w', encoding='utf-8').write(src)
sys.path.insert(0, S); sys.dont_write_bytecode = True

LIVE = {'ok': True}; HEADS = []; FB = []
class Resp:
    status = 200
    def __init__(self, body=b'{}'): self.body = body
    def read(self): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False
def fake_urlopen(req, *a, **k):
    url = req.full_url
    if req.get_method() == 'HEAD':
        HEADS.append(url)
        if not LIVE['ok']: raise urllib.error.HTTPError(url, 404, 'nf', {}, None)
        return Resp()
    if 'graph.facebook.com' in url:
        FB.append((url.split('.0/')[1], req.data.decode())); return Resp(b'{"id": "P1"}')
    raise AssertionError('未預期的連線 ' + url)
urllib.request.urlopen = fake_urlopen
import time; time.sleep = lambda s: None

quiet = lambda: contextlib.redirect_stdout(io.StringIO())
ALERTS = os.path.join(T, '.hermes', 'logs', 'alerts.log')
def alerts(): return open(ALERTS, encoding='utf-8').read() if os.path.exists(ALERTS) else ''

with quiet(): import global_impact_radar_unified as U
U.FB_PAGE_ID, U.FB_TOKEN = 'PAGE', 'stub'
marker = f'{U.ARCHIVE}/fb_posted_main.txt'
url = f'{U.SITE_BASE}/{U.TODAY}'
report = 'I. 測試標題\nFB鉤子：測試鉤子\n'

# 1. 主文：部署失敗 → 不發文、不寫 marker、有告警
for given in (url, None):
    LIVE['ok'] = False; FB.clear()
    with quiet(): r = U.post_to_fb(report, given)
    assert r == (None, 'FAIL_LINK_NOT_LIVE') and not FB and not os.path.exists(marker), r
    assert 'fb_main' in alerts()
print('OK 1 主文：頁面未上線 → 不發文、不寫 marker、寫 alerts.log')

# 2. 建站函式：push 失敗／頁面 404 → 回 None；上線 → 回網址
site = os.path.join(T, 'site'); os.makedirs(os.path.join(site, '.git'))
from pathlib import Path
sys.modules['build_static_site'] = types.SimpleNamespace(build_static_site=lambda: Path(site), SITE_DIR=Path(site))
real_run = subprocess.run
U.subprocess.run = lambda args, **k: subprocess.CompletedProcess(args, 0, ' M x' if 'status' in args else 'main', '')
import site_push
for push_ok, live, want in ((False, False, None), (True, False, None), (True, True, url), (False, True, url)):
    LIVE['ok'] = live
    site_push.safe_push = lambda *a, ok=push_ok: (ok, 'ok' if ok else 'stub 推送失敗')
    with quiet(): got = U.build_static_site_and_deploy(report, U.ARCHIVE, U.TODAY)
    assert got == want, (push_ok, live, got)
U.subprocess.run = real_run
print('OK 2 建站：404 回 None（含 push 失敗）；當日頁 200 回網址')

# 3. 主文：正常路徑發一次主文＋一則含連結留言；重跑被 marker 擋下且不再查網址
LIVE['ok'] = True; FB.clear()
with quiet(): r = U.post_to_fb(report, url)
assert r == ('P1', 'OK') and [e for e, _ in FB] == ['PAGE/feed', 'P1/comments'] and url in FB[1][1], (r, FB)
assert os.path.exists(marker)
FB.clear(); HEADS.clear()
with quiet(): r = U.post_to_fb(report, url)
assert r == ('P1', 'OK_MARKER') and not FB and not HEADS
print('OK 3 主文：正常發一次（主文＋連結留言），重跑走 marker 不重發')

# 4. 深度版發文腳本
open(f'{U.ARCHIVE}/{U.TODAY}-deep.txt', 'w').write('x')
deep_marker = f'{U.ARCHIVE}/deep_main_post_id.txt'
code = compile(open(os.path.join(S, 'deep_analyzer_fb_publisher.py'), encoding='utf-8').read(), 'deep_pub', 'exec')
def run_deep():
    FB.clear(); argv = sys.argv; sys.argv = ['x', U.TODAY]
    try:
        with quiet(): exec(code, {'__name__': 'deep_pub', '__file__': os.path.join(S, 'deep_analyzer_fb_publisher.py')})
        return 0
    except SystemExit as e: return e.code
    finally: sys.argv = argv
LIVE['ok'] = False
assert run_deep() == 1 and not FB and not os.path.exists(deep_marker) and 'deep_fb' in alerts()
LIVE['ok'] = True
assert run_deep() == 0 and len(FB) == 2 and f'/deep/{U.TODAY}.html' in FB[1][1] and os.path.exists(deep_marker)
assert run_deep() == 0 and not FB
print('OK 4 深度版：未上線中止（exit 1）；上線發一次；重跑不重發')

# 5. logo：建置產物為合法 PNG 且內容固定
with quiet(): import build_static_site as _unused  # noqa: F401（上面的假模組）
del sys.modules['build_static_site']
with quiet(): import build_static_site as B
png = B.logo_png()
assert png == B.logo_png() and png[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', png[16:24]) == (512, 512)
B.SITE_DIR = Path(T) / 'out'; B.RADAR_DIR = Path(T) / 'radar'; B.RADAR_DIR.mkdir()
B.copy_assets(U.TODAY)
assert (B.SITE_DIR / 'assets' / 'logo.png').read_bytes() == png
print(f'OK 5 logo：copy_assets 產出 assets/logo.png（512x512，{len(png)} bytes）')
shutil.rmtree(T, ignore_errors=True)
