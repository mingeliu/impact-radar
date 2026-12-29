#!/usr/bin/env python3
"""影音線防重複發布測試（2026-12-29）：marker 寫入失敗／回應遺失後重跑，不得重複發布，也不得漏發。
真的執行六支發布腳本（YouTube 兩份、FB 晨報／新趨勢、IG、social_publish 的 Threads＋提問文＋IG 遠端呼叫），
平台（YouTube／Graph／Threads／GitHub／ssh）全為行程內假件。不連外、不發文、不碰正式檔案。
用法: python3 test_video_marker.py          全部情境
      VIDEO_SRC=舊版 video 目錄 python3 test_video_marker.py --repro   只印「marker 寫不進、跑兩次」的平台貼文數"""
import builtins, contextlib, io, json, os, runpy, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

SRC = os.environ.get('VIDEO_SRC') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
T = tempfile.mkdtemp(prefix='vmarker_'); os.environ['HOME'] = T; sys.dont_write_bytecode = True
TODAY = time.strftime('%Y-%m-%d'); KEY = TODAY
W = f'{T}/work'; PROD = f'{W}/impact-radar-video'; TREND = f'{W}/trend-video-sched'; SOC = f'{W}/social-publish'
HERMES = f'{T}/video_publish'; STAGE = f'{HERMES}/staging/{KEY}'
for d in ('impact-radar-video', 'trend-video-sched', 'social-publish'):
    shutil.copytree(f'{SRC}/{d}', f'{W}/{d}', ignore=shutil.ignore_patterns('__pycache__', 'state', 'out', 'logs', 'venv', 'vendor', 'config.json'))
shutil.copytree(f'{SRC}/hermes/video_publish', HERMES, ignore=shutil.ignore_patterns('__pycache__'))
os.makedirs(f'{T}/my_knowledge_vault/scripts'); os.makedirs(f'{T}/.hermes/logs')
open(f'{T}/my_knowledge_vault/scripts/site_push.py', 'w').write('SENT = []\ndef _alert(t): SENT.append(t)\n')
open(f'{T}/.env', 'w').write('FB_PAGE_ID=PAGE\nFB_PAGE_TOKEN=x\nFB_ACCESS_TOKEN=x\n')
open(f'{T}/.threads_token', 'w').write('x')
open(f'{T}/.yt_oauth.json', 'w').write(json.dumps(dict(client_id='a', client_secret='b', refresh_token='c')))

# ── 假平台 ──
class P:
    """reels/feed/comments/ig/threads/yt＝平台上實際存在的貼文；mode[動作]＝ok|lost（平台收下、回應遺失）|refused（沒收下）"""
    @classmethod
    def reset(cls):
        cls.reels, cls.videos, cls.feed, cls.comments, cls.ig, cls.threads, cls.yt, cls.cont = [], {}, [], {}, [], [], [], {}
        cls.mode, cls.query_down, cls.alerts, cls.n = {}, False, [], 0
    @classmethod
    def new(cls, p): cls.n += 1; return f'{p}{cls.n}'
now = lambda: time.strftime('%Y-%m-%dT%H:%M:%S+0000', time.gmtime())
class Resp:
    status = 200
    def __init__(self, body=b'', headers=None): self.body = body if isinstance(body, bytes) else json.dumps(body).encode(); self.headers = headers or {}
    def read(self, *a): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False
def act(name, fn):
    m = P.mode.get(name, 'ok')
    if m == 'refused': raise urllib.error.URLError('refused')
    out = fn()
    if m == 'lost': raise TimeoutError('回應遺失')
    return Resp(out)
def fake_urlopen(req, *a, **k):
    if isinstance(req, str): req = urllib.request.Request(req)
    u = urllib.parse.urlsplit(req.full_url); method = req.get_method(); q = dict(urllib.parse.parse_qsl(u.query))
    body = req.data or b''; path = u.path.strip('/')
    if u.netloc == 'oauth2.googleapis.com': return Resp(dict(access_token='tok'))
    if u.netloc == 'www.googleapis.com':
        if path.startswith('upload/'):
            if method == 'POST': P.pending_title = json.loads(body)['snippet']['title']; return Resp(b'', {'Location': 'https://www.googleapis.com/upload/session'})
            def up():
                vid = P.new('YT'); P.yt.append(dict(snippet=dict(title=P.pending_title, publishedAt=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), resourceId=dict(videoId=vid)))); return dict(id=vid)
            return act('yt', up)
        if P.query_down: raise urllib.error.URLError('down')
        if path.endswith('channels'): return Resp(dict(items=[dict(contentDetails=dict(relatedPlaylists=dict(uploads='UP')))]))
        return Resp(dict(items=P.yt))
    if u.netloc == 'rupload.test': P.videos[path]['uploaded'] = True; return Resp(dict(success=True))
    if u.netloc == 'raw.githubusercontent.com': return Resp(b'x')
    if u.netloc == 'graph.facebook.com':
        ep = path.split('/', 1)[1]; form = dict(urllib.parse.parse_qsl(body.decode())) if method == 'POST' else {}
        head, _, tail = ep.partition('/')
        if method == 'GET':
            if ep == 'debug_token': return Resp(dict(data=dict(scopes=['instagram_basic', 'instagram_content_publish'])))
            if ep == 'PAGE': return Resp(dict(id='PAGE', name='p', instagram_business_account=dict(id='IGID', username='i')))
            if P.query_down: raise urllib.error.URLError('down')
            if ep in P.videos:
                done = P.videos[ep]['published']
                return Resp(dict(published=done, status=dict(video_status='ready', publishing_phase=dict(status='complete' if done else 'not_started'))))
            if tail == 'feed': return Resp(dict(data=P.feed))
            if tail == 'comments': return Resp(dict(data=P.comments.get(head, [])))
            if ep == 'IGID/media': return Resp(dict(data=P.ig))
            if ep in P.cont: return Resp(dict(status_code=P.cont[ep]['status']))
            if q.get('fields') == 'is_ai_generated': return Resp(dict(is_ai_generated=True))
        if ep == 'PAGE/video_reels':
            if form['upload_phase'] == 'start':
                vid = P.new('V'); P.videos[vid] = dict(uploaded=False, published=False)
                return Resp(dict(video_id=vid, upload_url=f'https://rupload.test/{vid}'))
            def finish():
                v = P.videos[form['video_id']]; assert v['uploaded']
                if not v['published']: v['published'] = True; P.reels.append(form['video_id'])   # 同一支影片只會有一個 Reel
                return dict(success=True)
            return act('reel', finish)
        if ep == 'PAGE/feed':
            def post():
                pid = P.new('F'); P.feed.append(dict(id=pid, message=form['message'], created_time=now())); return dict(id=pid)
            return act('feed', post)
        if tail == 'comments':
            def com():
                cid = P.new('C'); P.comments.setdefault(head, []).append(dict(id=cid, message=form['message'])); return dict(id=cid)
            return act('comment', com)
        if ep == 'IGID/media':
            cid = P.new('IC'); P.cont[cid] = dict(status='FINISHED', caption=form['caption']); return Resp(dict(id=cid))
        if ep == 'IGID/media_publish':
            def pub():
                c = P.cont[form['creation_id']]; assert c['status'] == 'FINISHED', '同一 container 不可發兩次'
                mid = P.new('IGM'); P.ig.append(dict(id=mid, caption=c['caption'], timestamp=now())); c['status'] = 'PUBLISHED'; return dict(id=mid)
            return act('ig', pub)
    if u.netloc == 'graph.threads.net':
        ep = path.split('/', 1)[1]; form = dict(urllib.parse.parse_qsl(body.decode())) if method == 'POST' else {}
        if method == 'GET':
            if ep == 'me': return Resp(dict(id='1', username='t'))
            if ep == 'me/threads_publishing_limit': return Resp(dict(data=[dict(quota_usage=0, config=dict(quota_total=250))]))
            if P.query_down: raise urllib.error.URLError('down')
            if ep == 'me/threads': return Resp(dict(data=P.threads))
            return Resp(dict(status=P.cont[ep]['status']))
        if ep == 'me/threads':
            cid = P.new('TC'); P.cont[cid] = dict(status='FINISHED', text=form['text'], kind=form['media_type']); return Resp(dict(id=cid))
        def pub():
            c = P.cont[form['creation_id']]; assert c['status'] == 'FINISHED', '同一 container 不可發兩次'
            pid = P.new('TP'); P.threads.append(dict(id=pid, text=c['text'], timestamp=now(), kind=c['kind'])); c['status'] = 'PUBLISHED'; return dict(id=pid)
        return act('threads_' + P.cont[form['creation_id']]['kind'].lower(), pub)
    raise AssertionError('未預期的連線 ' + req.full_url)
urllib.request.urlopen = fake_urlopen
time.sleep = lambda s: None

# ── 失敗注入：指定檔名寫不進（舊碼直接 open、新碼走 os.replace，兩條都擋）──
BROKEN = set()
_open, _replace = builtins.open, os.replace
def bad_open(f, mode='r', *a, **k):
    if 'w' in mode and isinstance(f, str) and os.path.basename(f) in BROKEN: raise OSError(28, 'No space left on device')
    return _open(f, mode, *a, **k)
def bad_replace(a, b):
    if os.path.basename(str(b)) in BROKEN: raise OSError(28, 'No space left on device')
    return _replace(a, b)
builtins.open, os.replace = bad_open, bad_replace

def script(path, *argv):
    """以 __main__ 執行腳本，回傳 (結束碼, 輸出)。未捕捉例外＝1（同直接執行）。"""
    old, sys.argv = sys.argv, [path, *argv]; buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try: runpy.run_path(path, run_name='__main__'); rc = 0
            except SystemExit as e: rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1); buf.write(str(e.code))
            except Exception as e: rc = 1; buf.write(f'{type(e).__name__}: {e}')
    finally: sys.argv = old
    return rc, buf.getvalue()
def fake_run(cmd, *a, **k):
    out, rc = '', 0
    if cmd[0] == 'gh': out = json.dumps(dict(sha='s', private=False, permissions=dict(push=True)))
    elif cmd[0] == 'ssh':
        remote = cmd[-1]
        if 'fb_token_tool' in remote: P.alerts.append(k.get('input', ''))
        elif 'ig_reel_publish.py' in remote:
            parts = remote.split(); env = dict(p.split('=', 1) for p in parts[:parts.index('python3')])
            os.environ.update(env); rc, out = script(f'{HERMES}/ig_reel_publish.py', *parts[parts.index('python3') + 2:])
            for n in env: os.environ.pop(n, None)
    elif cmd[0] == 'scp':
        src, dst = cmd[-2], cmd[-1].split(':', 1)[1]
        if dst.endswith('.json'): os.makedirs(os.path.dirname(f'{T}/{dst}'), exist_ok=True); shutil.copyfile(src, f'{T}/{dst}')
    else: raise AssertionError(f'未預期的指令 {cmd[0]}')
    return subprocess.CompletedProcess(cmd, rc, out, '')
subprocess.run = fake_run

LINK = f'https://impact-radar.mingeliu.workers.dev/{TODAY}'
META = dict(title='測試事件影響台股 #Shorts', description=f'摘要\n完整報告：{LINK}', link=LINK, tags=['Shorts'], lines=['測試事件影響台股。'],
            fb_comment=f'完整報告：{LINK}', spec=dict(duration=60, w=1080, h=1920), yt_url='https://youtu.be/abc')
def fresh():
    """每個情境從乾淨狀態開始。"""
    P.reset(); BROKEN.clear()
    for d in (f'{PROD}/state', f'{TREND}/state', f'{HERMES}/staging', f'{PROD}/out', f'{TREND}/out'): shutil.rmtree(d, ignore_errors=True)
    for base, key in ((PROD, KEY), (TREND, f'{KEY}-trend')):
        for d in (f'{base}/state', f'{base}/out/{key}', f'{base}/logs'): os.makedirs(d, exist_ok=True)
        _open(f'{base}/out/{key}/video.mp4', 'wb').write(b'0' * 10)
        _open(f'{base}/state/{key}.video.json', 'w').write(json.dumps(dict(video=f'{base}/out/{key}/video.mp4', seconds=60)))
        _open(f'{base}/out/{key}/meta.json', 'w').write(json.dumps(META))
        _open(f'{base}/config.json', 'w').write(json.dumps(dict(social_mode='publish', threads_question=base == PROD, yt_privacy='public')))
        os.makedirs(f'{HERMES}/staging/{key}', exist_ok=True)
        _open(f'{HERMES}/staging/{key}/video.mp4', 'wb').write(b'0' * 10)
        _open(f'{HERMES}/staging/{key}/meta.json', 'w').write(json.dumps(META))
    os.makedirs(f'{SOC}/logs', exist_ok=True)

def yt(base, key): return script(f'{base}/yt_upload.py', key)
def fb(name, key):
    os.environ['FB_VIDEO_CONFIRM'] = 'yes-publish'
    return script(f'{HERMES}/{name}', key, '--publish')
def social():
    os.environ['SOCIAL_CONFIRM'] = 'yes-publish'
    return script(f'{SOC}/social_publish.py', PROD, KEY, '--publish')
def alerted():
    sp = sys.modules.get('site_push'); sent = list(P.alerts) + (list(sp.SENT) if sp else [])
    if sp: sp.SENT.clear()
    P.alerts.clear(); return ' '.join(sent)
def tk(): return sum(x['kind'] == 'VIDEO' for x in P.threads), sum(x['kind'] == 'TEXT' for x in P.threads)
def ncom(): return sorted(len(v) for v in P.comments.values())

FB = (('fb_video_publish.py', KEY), ('fb_trend_publish.py', f'{KEY}-trend'))
if '--repro' in sys.argv:
    for base, key in ((PROD, KEY), (TREND, f'{KEY}-trend')):
        fresh(); BROKEN.add(f'{key}.yt.json'); yt(base, key); BROKEN.clear(); yt(base, key); print(f'YouTube {key}: 影片 {len(P.yt)} 支')
    for name, key in FB:
        for marker in ('fb_reel_posted.txt', 'fb_feed_posted.txt', 'fb_reel_comment.txt'):
            fresh(); BROKEN.add(marker); fb(name, key); BROKEN.clear(); fb(name, key)
            print(f'{name} 壞 {marker}: Reel {len(P.reels)}／動態 {len(P.feed)}／留言 {ncom()}')
    for marker in (f'{KEY}.threads.json', f'{KEY}.threads_q.json', 'ig_reel_posted.txt'):
        fresh(); BROKEN.add(marker); social(); BROKEN.clear(); social()
        print(f'social 壞 {marker}: Threads 影片／提問 {tk()}、IG {len(P.ig)}')
    sys.exit(0)

N = 0
def ok(cond, name, detail=''):
    global N
    if not cond: print('FAIL', name, str(detail)[-900:]); sys.exit(1)
    N += 1; print('OK', name)

# ── YouTube（晨報、新趨勢）──
for base, key, tag in ((PROD, KEY, 'YT晨報'), (TREND, f'{KEY}-trend', 'YT新趨勢')):
    mk = f'{base}/state/{key}.yt.json'
    fresh(); r1, o1 = yt(base, key); r2, _ = yt(base, key)
    ok(r1 == r2 == 0 and len(P.yt) == 1 and json.load(_open(mk))['id'] == 'YT1' and not os.path.exists(mk + '.intent'), f'{tag} 正常：傳一次、重跑跳過', o1)
    fresh(); BROKEN.add(os.path.basename(mk)); r1, o1 = yt(base, key); a = alerted(); BROKEN.clear(); r2, o2 = yt(base, key)
    ok(r1 != 0 and 'marker 寫入失敗' in a and r2 == 0 and len(P.yt) == 1 and json.load(_open(mk))['id'] == 'YT1', f'{tag} marker 寫不進：回失敗＋告警；重跑認領不重傳', (r1, o1, o2))
    fresh(); P.mode['yt'] = 'lost'; yt(base, key); P.mode.clear(); r2, o2 = yt(base, key)
    ok(r2 == 0 and len(P.yt) == 1 and os.path.exists(mk), f'{tag} 回應遺失：重跑認領不重傳', o2)
    fresh(); P.mode['yt'] = 'refused'; yt(base, key); P.mode.clear(); r2, o2 = yt(base, key)
    ok(r2 == 0 and len(P.yt) == 1, f'{tag} 平台沒收到：重跑補傳一支', o2)
    fresh(); P.mode['yt'] = 'lost'; yt(base, key); P.mode.clear(); P.query_down = True; r2, o2 = yt(base, key)
    ok(r2 != 0 and len(P.yt) == 1 and '回查失敗' in alerted(), f'{tag} 回查失敗：不上傳、告警', o2)
    fresh(); BROKEN.add(os.path.basename(mk) + '.intent'); r1, o1 = yt(base, key)
    ok(r1 != 0 and not P.yt, f'{tag} intent 寫不進：不上傳', o1)

# ── FB Reels／影音版動態／首則留言（晨報、新趨勢）──
def once(): return len(P.reels) == 1 and len(P.feed) == 1 and ncom() == [1, 1]
def state(): return f'Reel {P.reels} 動態 {len(P.feed)} 留言 {ncom()}'
for name, key in FB:
    d = f'{HERMES}/staging/{key}'; tag = 'FB晨報' if name == 'fb_video_publish.py' else 'FB新趨勢'
    fresh(); r1, o1 = fb(name, key); r2, o2 = fb(name, key)
    ok(r1 == r2 == 0 and once() and not [f for f in os.listdir(d) if f.endswith('.intent')], f'{tag} 正常：Reel／動態／兩則留言各一，重跑不重發', (o1, o2, state()))
    for marker, label in (('fb_reel_posted.txt', 'Reel'), ('fb_feed_posted.txt', '動態'), ('fb_reel_comment.txt', 'Reel 留言'), ('fb_feed_comment.txt', '動態留言')):
        fresh(); BROKEN.add(marker); r1, o1 = fb(name, key); a = alerted(); BROKEN.clear(); r2, o2 = fb(name, key)
        ok(r1 == 4 and 'marker 寫入失敗' in a and r2 == 0 and once() and os.path.exists(f'{d}/{marker}'), f'{tag} {label} marker 寫不進：rc 4＋告警；重跑認領不重發', (r1, o1, r2, o2, state()))
    for what, label in (('reel', 'Reel'), ('feed', '動態'), ('comment', '留言')):
        fresh(); P.mode[what] = 'lost'; fb(name, key); P.mode.clear(); r2, o2 = fb(name, key)
        ok(r2 == 0 and once(), f'{tag} {label}回應遺失：重跑認領不重發', (o2, state()))
        fresh(); P.mode[what] = 'refused'; fb(name, key); P.mode.clear(); r2, o2 = fb(name, key)
        ok(r2 == 0 and once(), f'{tag} {label}平台沒收到：重跑補發一次', (o2, state()))
    fresh(); P.mode['reel'] = 'refused'; fb(name, key); P.mode.clear(); fb(name, key)
    ok(len(P.videos) == 1, f'{tag} 已上傳未發布：沿用同一支影片', P.videos)
    for what in ('reel', 'feed'):
        fresh(); P.mode[what] = 'lost'; fb(name, key); P.mode.clear(); before = state(); P.query_down = True; r2, o2 = fb(name, key)
        ok(r2 != 0 and state() == before and '回查失敗' in alerted(), f'{tag} {what} 回查失敗：不發、告警', (o2, before, state()))
    fresh(); BROKEN.add('fb_reel_posted.txt.intent'); r1, o1 = fb(name, key)
    ok(r1 != 0 and not P.reels, f'{tag} intent 寫不進：不發布', o1)

# ── Threads（影片＋提問文）＋IG ──
def sonce(): return tk() == (1, 1) and len(P.ig) == 1
def sstate(): return f'Threads {tk()} IG {len(P.ig)}'
st = f'{PROD}/state'
fresh(); r1, o1 = social(); r2, o2 = social()
ok(r1 == r2 == 0 and sonce() and not [f for d in (st, STAGE) for f in os.listdir(d) if f.endswith('.intent')], 'Threads＋IG 正常：各發一次，重跑跳過', (o1, o2, sstate()))
for marker, label in ((f'{KEY}.threads.json', 'Threads'), (f'{KEY}.threads_q.json', 'Threads 提問文'), ('ig_reel_posted.txt', 'IG(hermes)'), (f'{KEY}.ig.json', 'IG(本機)')):
    fresh(); BROKEN.add(marker); r1, o1 = social(); a = alerted(); BROKEN.clear(); r2, o2 = social()
    ok(r1 != 0 and 'marker 寫入失敗' in a and r2 == 0 and sonce(), f'{label} marker 寫不進：回失敗＋告警；重跑認領不重發', (r1, o1, r2, o2, sstate()))
for what, label in (('threads_video', 'Threads'), ('threads_text', 'Threads 提問文'), ('ig', 'IG')):
    fresh(); P.mode[what] = 'lost'; social(); P.mode.clear(); r2, o2 = social()
    ok(r2 == 0 and sonce(), f'{label} 回應遺失：重跑認領不重發', (o2, sstate()))
    fresh(); P.mode[what] = 'refused'; social(); P.mode.clear(); r2, o2 = social()
    ok(r2 == 0 and sonce(), f'{label} 平台沒收到：重跑補發一次', (o2, sstate()))
    fresh(); P.mode[what] = 'lost'; social(); P.mode.clear(); before = sstate(); P.query_down = True; r2, o2 = social()
    ok(r2 != 0 and sstate() == before, f'{label} 回查失敗：不發', (o2, before, sstate()))
for marker, label, idx in ((f'{KEY}.threads.json.intent', 'Threads', 0), ('ig_reel_posted.txt.intent', 'IG', 1)):
    fresh(); BROKEN.add(marker); r1, o1 = social()
    ok(r1 != 0 and (tk()[0], len(P.ig))[idx] == 0, f'{label} intent 寫不進：不發布', (o1, sstate()))
print(f'全部通過（{N} 項）')
shutil.rmtree(T, ignore_errors=True)
