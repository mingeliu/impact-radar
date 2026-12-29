#!/usr/bin/env python3
"""發文守門測試（2026-12-29）：部署失敗不得由舊同日頁放行；marker 寫入失敗不得重複發文。
真 git（暫存裸遠端，pre-receive 拒收＝推送失敗）＋假網站（只供應遠端 main 已收到的內容）＋假 FB。
不連外、不發文、不碰正式檔案。用法：python3 test_link_gate.py"""
import contextlib, io, json, os, shutil, struct, subprocess, sys, tempfile, time, types, urllib.error, urllib.parse, urllib.request
from pathlib import Path

H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hermes')
T = tempfile.mkdtemp(prefix='linkgate_'); S = os.path.join(T, 'scripts'); os.makedirs(S)
os.environ['HOME'] = T  # 不讀正式 .env、告警檔寫在暫存目錄
for d in ('vault-scripts', 'fb-publishing'):
    for f in os.listdir(os.path.join(H, d)):
        if f.endswith('.py'):
            src = open(os.path.join(H, d, f), encoding='utf-8').read().replace('/home/HERMES_USER', T)
            open(os.path.join(S, f), 'w', encoding='utf-8').write(src)
sys.path.insert(0, S); sys.dont_write_bytecode = True
TODAY = time.strftime('%Y-%m-%d')
ROOT = f'{T}/my_knowledge_vault/global_impact_radar'; ARCHIVE = f'{ROOT}/{TODAY}'; SITE = f'{ROOT}/site'
REMOTE = f'{T}/remote.git'; os.makedirs(ARCHIVE)

def git(*a, cwd=SITE): return subprocess.run(['git', *a], cwd=cwd, check=True, capture_output=True).stdout
git('init', '-q', '--bare', '-b', 'main', REMOTE, cwd=T)
git('clone', '-q', REMOTE, SITE, cwd=T)
git('config', 'user.name', 't'); git('config', 'user.email', 't@example.invalid'); git('checkout', '-q', '-b', 'main')
def write_pages(ver):
    os.makedirs(f'{SITE}/deep', exist_ok=True); os.makedirs(f'{SITE}/trend', exist_ok=True)
    for p in (f'{TODAY}.html', f'deep/{TODAY}.html', f'trend/{TODAY}.html'):
        open(f'{SITE}/{p}', 'w').write(f'{p} {ver}\n')
write_pages('old'); git('add', '.'); git('commit', '-qm', 'old'); git('push', '-q', 'origin', 'main')
HOOK = f'{REMOTE}/hooks/pre-receive'
def reject(on):
    if on: open(HOOK, 'w').write('#!/bin/sh\nexit 1\n'); os.chmod(HOOK, 0o755)
    elif os.path.exists(HOOK): os.remove(HOOK)

# ── 假網站＋假 FB ──
FEED, COMMENTS, FB_MODE = [], {}, {'post': 'ok', 'query': 'ok'}
class Resp:
    status = 200
    def __init__(self, body): self.body = body if isinstance(body, bytes) else json.dumps(body).encode()
    def read(self): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False
def fake_urlopen(req, *a, **k):
    if isinstance(req, str): req = urllib.request.Request(req)
    u = urllib.parse.urlsplit(req.full_url); method = req.get_method()
    if u.netloc == 'impact-radar.mingeliu.workers.dev':
        p = u.path.lstrip('/'); p = p if p.endswith('.html') else p + '.html'
        r = subprocess.run(['git', 'show', f'main:{p}'], cwd=REMOTE, capture_output=True)
        if r.returncode: raise urllib.error.HTTPError(req.full_url, 404, 'nf', {}, None)
        return Resp(r.stdout)
    if u.netloc == 'graph.facebook.com':
        ep = u.path.split('/', 2)[2]
        if method == 'GET':
            if FB_MODE['query'] != 'ok': raise urllib.error.URLError('query down')
            return Resp({'data': COMMENTS.get(ep.split('/')[0], []) if ep.endswith('/comments') else FEED})
        msg = json.loads(req.data)['message']
        if ep.endswith('/comments'):
            COMMENTS.setdefault(ep.split('/')[0], []).append({'message': msg}); return Resp({'id': 'C1'})
        if FB_MODE['post'] == 'refused': raise urllib.error.URLError('refused')
        pid = f'P{len(FEED) + 1}'
        FEED.append({'id': pid, 'message': msg, 'created_time': time.strftime('%Y-%m-%dT%H:%M:%S+0000', time.gmtime())})
        if FB_MODE['post'] == 'lost': raise TimeoutError('回應遺失')  # 平台已貼出、呼叫端沒收到
        return Resp({'id': pid})
    raise AssertionError('未預期的連線 ' + req.full_url)
urllib.request.urlopen = fake_urlopen
time.sleep = lambda s: None

quiet = lambda: contextlib.redirect_stdout(io.StringIO())
ALERTS = f'{T}/.hermes/logs/alerts.log'
def alerts(): return open(ALERTS, encoding='utf-8').read() if os.path.exists(ALERTS) else ''
def posts(): return len(FEED)
def reset(*paths):
    FEED.clear(); COMMENTS.clear(); FB_MODE.update(post='ok', query='ok'); reject(False)
    for p in paths:
        for q in (p, p + '.intent'):
            if os.path.exists(q): os.remove(q)

VERSION = {'v': 'old', 'boom': False}
def fake_build():
    if VERSION['boom']: raise RuntimeError('建站例外')
    write_pages(VERSION['v']); return Path(SITE)
sys.modules['build_static_site'] = types.SimpleNamespace(build_static_site=fake_build, SITE_DIR=Path(SITE), slugify_tag=str)

with quiet():
    import global_impact_radar_unified as U
    import site_push
U.FB_PAGE_ID, U.FB_TOKEN = 'PAGE', 'stub'
marker = f'{ARCHIVE}/fb_posted_main.txt'
url = f'{U.SITE_BASE}/{TODAY}'
report = 'I. 測試標題\nFB鉤子：測試鉤子\n'
flag = site_push.deploy_flag(ARCHIVE, 'main')
def build(ver):
    VERSION['v'] = ver
    with quiet(): return U.build_static_site_and_deploy(report, ARCHIVE, TODAY)
def post(u=url):
    with quiet(): return U.post_to_fb(report, u)

# A1. 推送被遠端拒收、線上舊同日頁仍 200 → 中止
reset(marker); reject(True)
assert build('new') is None and os.path.exists(flag) and 'deploy_main' in alerts()
assert fake_urlopen(url).status == 200, '前提：舊頁仍回 200'
for given in (url, None):
    r = post(given); assert r == (None, 'FAIL_DEPLOY') and posts() == 0 and not os.path.exists(marker), r
print('OK A1 推送失敗＋舊頁 200 → 不發文、寫旗標與告警')

# A2. 即使沒有旗標（例如他處推送失敗），線上內容不是本次版本也不放行
os.remove(flag)
r = post(); assert r == (None, 'FAIL_LINK_NOT_LIVE') and posts() == 0, r
print('OK A2 舊頁 200 但內容非本次建置 → 不發文')

# A3. 建站本身丟例外（本機檔＝線上舊檔，內容比對會過）→ 旗標擋下
git('reset', '-q', '--hard', 'origin/main'); VERSION['boom'] = True
assert build('new') is None and os.path.exists(flag)
r = post(); assert r == (None, 'FAIL_DEPLOY') and posts() == 0, r
VERSION['boom'] = False
print('OK A3 建站例外 → 旗標擋下，不發文')

# A4. 06:30 流程（publish_fb）：03:00 推送失敗 → 重建重推仍失敗就中止；遠端恢復後自動補推、只發一次
def run_publish_fb(*extra):
    code = compile(open(f'{S}/publish_fb.py', encoding='utf-8').read(), 'publish_fb', 'exec')
    argv = sys.argv; sys.argv = ['x', TODAY, *extra]
    try:
        with quiet(): exec(code, {'__name__': '__main__', '__file__': f'{S}/publish_fb.py'})
        return 0
    except SystemExit as e: return e.code
    finally: sys.argv = argv
open(f'{ARCHIVE}/04_final.txt', 'w').write(report)
reset(marker); reject(True); VERSION['v'] = 'v3'
assert run_publish_fb('--defer-post') == 0 and posts() == 0
assert json.load(open(f'{ARCHIVE}/fb_main_deferred.json'))['url'] is None
assert run_publish_fb() == 1 and posts() == 0 and not os.path.exists(marker)
reject(False)
assert run_publish_fb() == 0 and posts() == 1 and os.path.exists(marker) and not os.path.exists(flag)
assert git('show', f'main:{TODAY}.html', cwd=REMOTE).decode().endswith('v3\n')
print('OK A4 publish_fb：部署失敗 06:30 中止；恢復後補推本次版本、發一次')

# A5. 正常路徑：部署成功 → 發主文＋連結留言；重跑不重發
reset(marker)
assert build('v4') == url
r = post(); assert r == ('P1', 'OK') and posts() == 1 and url in COMMENTS['P1'][0]['message'], (r, FEED)
assert os.path.exists(marker) and not os.path.exists(marker + '.intent')
r = post(); assert r == ('P1', 'OK_MARKER') and posts() == 1
print('OK A5 部署成功 → 正常發一次（主文＋連結留言），重跑走 marker')

# B1. marker 寫入失敗 → 回失敗＋告警；持續失敗重跑不重發；恢復後認領
real_write = site_push._write_atomic
def disk_full(path, text):
    if path.endswith(('fb_posted_main.txt', 'deep_main_post_id.txt')): raise OSError(28, 'No space left on device')
    real_write(path, text)
reset(marker); site_push._write_atomic = disk_full
r = post(); assert r == (None, 'FAIL_MARKER: P1') and posts() == 1 and 'marker 寫入失敗' in alerts(), r
assert os.path.exists(marker + '.intent') and len(COMMENTS['P1']) == 1
r = post(); assert r == (None, 'FAIL_MARKER: P1') and posts() == 1, r
site_push._write_atomic = real_write
r = post(); assert r == ('P1', 'OK_MARKER') and posts() == 1 and len(COMMENTS['P1']) == 1 and open(marker).read().startswith('P1|'), r
print('OK B1 主文 marker 寫不進 → 回失敗、告警；重跑不重發、不重複留言')

# B2. 平台已貼出但回應遺失 → 重跑認領並補留言
reset(marker); FB_MODE['post'] = 'lost'
r = post(); assert r[0] is None and posts() == 1 and not os.path.exists(marker), r
FB_MODE['post'] = 'ok'
r = post(); assert r == ('P1', 'OK_MARKER') and posts() == 1 and url in COMMENTS['P1'][0]['message'], r
print('OK B2 回應遺失 → 重跑認領、補留言、不重發')

# B3. 確定沒貼出（連線被拒）→ 重跑照發（不漏發）
reset(marker); FB_MODE['post'] = 'refused'
r = post(); assert r[0] is None and posts() == 0
FB_MODE['post'] = 'ok'
r = post(); assert r == ('P1', 'OK') and posts() == 1, r
print('OK B3 平台沒貼出 → 重跑補發一次')

# B4. 有未完成 intent 但回查失敗 → 不發
reset(marker); site_push.write_intent(marker, '任意', url); FB_MODE['query'] = 'down'
r = post(); assert r == (None, 'FAIL_INTENT_UNVERIFIED') and posts() == 0, r
print('OK B4 回查平台失敗 → 不發文、告警')

# B5. intent 寫不進 → 根本不呼叫平台
reset(marker)
def no_disk(path, text): raise OSError(28, 'No space left on device')
site_push._write_atomic = no_disk
r = post(); assert r == (None, 'FAIL_INTENT_WRITE') and posts() == 0, r
site_push._write_atomic = real_write
print('OK B5 intent 寫入失敗 → 不發文')

# ── 深度版 ──
deep_marker = f'{ARCHIVE}/deep_main_post_id.txt'
deep_url = f'{U.SITE_BASE}/deep/{TODAY}.html'
def run_deep_pub():
    code = compile(open(f'{S}/deep_analyzer_fb_publisher.py', encoding='utf-8').read(), 'deep_pub', 'exec')
    argv = sys.argv; sys.argv = ['x', TODAY]
    try:
        with quiet(): exec(code, {'__name__': 'deep_pub', '__file__': f'{S}/deep_analyzer_fb_publisher.py'})
        return 0
    except SystemExit as e: return e.code
    finally: sys.argv = argv
with quiet(): import deep_analyzer as D
D.parse_04_final = lambda p: [dict(title='t', raw='r')]
D.generate_deep_analysis = lambda *a: 'x'
D.guard_deep_title = lambda e, a, d: (e, a)
D.build_deep_html = lambda *a: '<html></html>'
def run_deep_build(ver):
    VERSION['v'] = ver
    with quiet(): D.main()
deep_flag = site_push.deploy_flag(ARCHIVE, 'deep')

reset(deep_marker); reject(True); run_deep_build('d1')
assert os.path.exists(deep_flag) and fake_urlopen(deep_url).status == 200
assert run_deep_pub() == 1 and posts() == 0 and not os.path.exists(deep_marker) and 'deep_fb' in alerts()
print('OK A6 深度版：推送失敗＋舊頁 200 → 中止（exit 1）')
reject(False); run_deep_build('d1')   # 無新變更，仍須補推上次留下的 commit
assert not os.path.exists(deep_flag) and git('show', f'main:deep/{TODAY}.html', cwd=REMOTE).decode().endswith('d1\n')
assert run_deep_pub() == 0 and posts() == 1 and deep_url in COMMENTS['P1'][0]['message']
assert run_deep_pub() == 0 and posts() == 1
print('OK A7 深度版：重跑補推成功 → 發一次，再跑不重發')

reset(deep_marker); site_push._write_atomic = disk_full
assert run_deep_pub() == 1 and posts() == 1 and len(COMMENTS['P1']) == 1
assert run_deep_pub() == 1 and posts() == 1
site_push._write_atomic = real_write
assert run_deep_pub() == 0 and posts() == 1 and len(COMMENTS['P1']) == 1 and os.path.exists(deep_marker)
print('OK B6 深度版 marker 寫不進 → exit 1、告警；重跑不重發')
reset(deep_marker); FB_MODE['post'] = 'lost'
assert run_deep_pub() == 1 and posts() == 1
FB_MODE['post'] = 'ok'
assert run_deep_pub() == 0 and posts() == 1 and len(COMMENTS['P1']) == 1
print('OK B7 深度版回應遺失 → 重跑認領、不重發')

# ── 新趨勢頁：同一缺口 ──
with quiet(): import new_trend_publisher as N
sys.modules['trend_page'] = types.SimpleNamespace(parse_trend=lambda f: {'topic': 't'})
def publish_trend(ver):
    VERSION['v'] = ver
    with quiet(): return N.publish_trend_page('x', TODAY)[0]
reject(True); assert publish_trend('n1') is None
assert publish_trend('n1') is None, '重跑無新變更，舊頁 200 不得當成功'
reject(False); assert publish_trend('n1') == f'{N.SITE_BASE}/trend/{TODAY}'
print('OK A8 新趨勢：推送失敗（含重跑）不回網址；恢復後補推並回網址')

# logo：建置產物為合法 PNG 且內容固定
del sys.modules['build_static_site']
with quiet(): import build_static_site as B
png = B.logo_png()
assert png == B.logo_png() and png[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', png[16:24]) == (512, 512)
B.SITE_DIR = Path(T) / 'out'; B.RADAR_DIR = Path(T) / 'radar'; B.RADAR_DIR.mkdir()
with quiet(): B.copy_assets(TODAY)
assert (B.SITE_DIR / 'assets' / 'logo.png').read_bytes() == png
print(f'OK logo：copy_assets 產出 assets/logo.png（512x512，{len(png)} bytes）')
shutil.rmtree(T, ignore_errors=True)
