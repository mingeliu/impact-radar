#!/usr/bin/env python3
"""週長片防重複上傳測試（2026-12-29）：longform_weekly.py（每週排程，private＋publishAt）與 yt_upload_long.py（手動單次）。
YouTube／ssh 全為行程內假件，產製（配音、渲染）以假成品代替；不連外、不上傳、不 commit、不碰正式檔案。
用法: python3 test_longform_marker.py          全部情境
      VIDEO_SRC=舊版 video 目錄 python3 test_longform_marker.py --repro   只印舊行為（影片支數、重跑結果）"""
import builtins, contextlib, datetime as dt, importlib.util, io, json, os, runpy, shutil, subprocess, sys, tempfile, time, types, urllib.error, urllib.parse, urllib.request

SRC = os.environ.get('VIDEO_SRC') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
T = tempfile.mkdtemp(prefix='lmarker_'); os.environ['HOME'] = T; sys.dont_write_bytecode = True
W = f'{T}/work'; H = f'{W}/impact-radar-video'; QUEUE = f'{T}/queue.json'; os.environ['LONGFORM_QUEUE'] = QUEUE; os.environ.pop('LONGFORM_STUB', None)
for d in ('impact-radar-video', 'social-publish'):
    shutil.copytree(f'{SRC}/{d}', f'{W}/{d}', ignore=shutil.ignore_patterns('__pycache__', 'state', 'out', 'logs', 'venv', 'vendor', 'config.json'))
sys.path[:0] = [H, f'{W}/social-publish']
sys.modules['yt_desc'] = types.SimpleNamespace(tok=lambda: 'tok')
_sleep, time.sleep = time.sleep, lambda s: None

# ── 假 YouTube ──
class P:
    @classmethod
    def reset(cls): cls.yt, cls.put, cls.query_down, cls.tg, cls.pending = [], 'ok', False, [], None
class Resp:
    def __init__(self, body=b'{}', headers=None): self.body = body if isinstance(body, bytes) else json.dumps(body).encode(); self.headers = headers or {}
    def read(self, *a): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False
def add(title, status, desc='【AI 揭露】'):
    vid = f'YT{len(P.yt) + 1}'; P.yt.insert(0, dict(id=vid, title=title, at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), status=status, desc=desc)); return vid
def fake_urlopen(req, *a, **k):
    u = urllib.parse.urlsplit(req.full_url); path = u.path.strip('/'); q = dict(urllib.parse.parse_qsl(u.query))
    if path.startswith('upload/youtube/v3/thumbnails'): return Resp()
    if path.startswith('upload/'):
        if req.get_method() == 'POST': P.pending = json.loads(req.data); return Resp(b'', {'Location': 'https://www.googleapis.com/upload/session'})
        if P.put == 'refused': raise urllib.error.URLError('refused')
        vid = add(P.pending['snippet']['title'], P.pending['status'], P.pending['snippet']['description'])
        if P.put == 'lost_down': P.query_down = True   # 平台收下後連線整個斷掉
        if P.put.startswith('lost'): raise TimeoutError('回應遺失')
        return Resp(dict(id=vid))
    if P.query_down: raise urllib.error.URLError('down')
    if path.endswith('channels'): return Resp(dict(items=[dict(contentDetails=dict(relatedPlaylists=dict(uploads='UP')))]))
    if path.endswith('playlistItems'):   # 自己的上傳清單：private／排程也列得到，新到舊、每頁 50
        a0 = int(q.get('pageToken', 0)); n = int(q['maxResults'])
        r = dict(items=[dict(snippet=dict(title=v['title'], publishedAt=v['at'], resourceId=dict(videoId=v['id']))) for v in P.yt[a0:a0 + n]])
        if a0 + n < len(P.yt): r['nextPageToken'] = str(a0 + n)
        return Resp(r)
    if path.endswith('videos'):
        return Resp(dict(items=[dict(snippet=dict(title=v['title'], description=v['desc']), status=dict(v['status'], uploadStatus='uploaded'), contentDetails=dict(duration='PT10M')) for v in P.yt if v['id'] == q['id']]))
    raise AssertionError('未預期的連線 ' + req.full_url)
urllib.request.urlopen = fake_urlopen
def fake_run(cmd, *a, **k):
    assert cmd[0] == 'ssh', cmd
    P.tg.append(k.get('input', '')); return subprocess.CompletedProcess(cmd, 0, '', '')
subprocess.run = fake_run

# ── marker 寫不進：'open'＝建不出檔；'trunc'＝建了空檔才失敗（磁碟滿）──
BROKEN = {}
_open, _replace = builtins.open, os.replace
def bad_open(f, mode='r', *a, **k):
    if 'w' in mode and isinstance(f, str) and os.path.basename(f) in BROKEN:
        if BROKEN[os.path.basename(f)] == 'trunc': _open(f, 'w').close()
        raise OSError(28, 'No space left on device')
    return _open(f, mode, *a, **k)
def bad_replace(a, b):
    if os.path.basename(str(b)) in BROKEN: raise OSError(28, 'No space left on device')
    return _replace(a, b)
builtins.open, os.replace = bad_open, bad_replace

def item(rank, mode): return dict(rank=rank, mode=mode, lane='long', generator='calc_etf', status='pending', title=f'長片題{rank}', params={})
def load_weekly():
    sp = importlib.util.spec_from_file_location('lw', f'{H}/longform_weekly.py'); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    m.BOOM = set()
    def produce(it, wd):
        if it['rank'] in m.BOOM: raise RuntimeError('產製失敗')
        _open(f'{wd}/video.mp4', 'wb').write(b'0' * 10); _open(f'{wd}/thumb.png', 'wb').write(b'0')
        return dict(title=it['title'], lines=[], intro='', tags=['t'], sources=[], chapters=[], thumb=[])
    m.produce = produce; m.description = lambda s, wd, date: '說明\n【AI 揭露】'
    return m
TUE = dt.datetime(2026, 12, 29, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=8)))
def fresh():
    P.reset(); BROKEN.clear()
    for d in (f'{H}/out', f'{H}/logs', f'{T}/wd'): shutil.rmtree(d, ignore_errors=True)
    os.makedirs(f'{H}/logs'); os.makedirs(f'{H}/state', exist_ok=True)
    _open(QUEUE, 'w').write(json.dumps(dict(items=[item(1, 1), item(2, 4), item(3, 1)])))
def run(m, weeks=0):
    """跑一次 longform_weekly.py run（weeks＝往後第幾週）。回傳 (結束碼, 輸出)。"""
    t = TUE + dt.timedelta(weeks=weeks); m.now = lambda: t; buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try: rc = m.run()
        except Exception as e: rc = 1; print(type(e).__name__, e)
    return rc, buf.getvalue()
def items(): return json.load(_open(QUEUE))['items']
def done(): return [(i['rank'], i.get('publish_date'), i.get('video_id')) for i in items() if i['status'] in ('uploaded', 'done')]
S1, S2 = '2027-01-03', '2027-01-10'
MK = lambda d=S1: f'{H}/out/long-weekly-{d}/yt.json'
def alerted():
    a = ' '.join(P.tg) + (_open(f'{H}/logs/alerts.log').read() if os.path.exists(f'{H}/logs/alerts.log') else ''); P.tg.clear(); return a

def single():
    """跑一次手動單次上傳 yt_upload_long.py。"""
    wd = f'{T}/wd'
    if not os.path.exists(wd):
        os.makedirs(f'{wd}/wav'); import wave
        _open(f'{wd}/long.json', 'w').write(json.dumps(dict(chapters=[dict(title='章', n=1)]))); _open(f'{wd}/lines.txt', 'w').write('句\n')
        _open(f'{wd}/video_long.mp4', 'wb').write(b'0' * 10)
        w = wave.open(f'{wd}/wav/0000.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * 160); w.close()
    old, sys.argv = sys.argv, [f'{H}/yt_upload_long.py', wd]; buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try: runpy.run_path(f'{H}/yt_upload_long.py', run_name='__main__'); rc = 0
            except SystemExit as e: rc = e.code or 0
            except Exception as e: rc = 1; print(type(e).__name__, e)
    finally: sys.argv = old
    return rc, buf.getvalue()

if '--repro' in sys.argv:
    for kind in ('open', 'trunc'):
        fresh(); BROKEN['yt_long.json'] = kind; r1, _ = single(); BROKEN.clear(); r2, _ = single()
        print(f'單次版 marker {kind}：rc {r1}/{r2}，影片 {len(P.yt)} 支')
        fresh(); m = load_weekly(); BROKEN['yt.json'] = kind; r1, _ = run(m); BROKEN.clear(); r2, o = run(m)
        print(f'週更 同場次重跑 {kind}：rc {r1}/{r2}，影片 {len(P.yt)} 支，佇列完成 {len(done())}，{o.strip().splitlines()[-2][-90:] if r2 else ""}')
    fresh(); m = load_weekly(); BROKEN['yt.json'] = 'open'; run(m); BROKEN.clear()
    for i in range(60): add(f'Short{i}', dict(privacyStatus='public'))
    run(m, 1); print(f'週更 下週才重跑（中間 60 支 Shorts）：影片（長片）{sum(v["title"].startswith("長片") for v in P.yt)} 支 {[v["title"] for v in P.yt if v["title"].startswith("長片")]}')
    fresh(); m = load_weekly(); P.put = 'lost_down'; run(m); P.put = 'ok'; P.query_down = False; m.BOOM = {1}; run(m)
    print(f'週更 回應遺失後重跑遇產製失敗：同一場次長片 {len(P.yt)} 支 {[v["title"] for v in P.yt]}')
    sys.exit(0)

N = 0
def ok(cond, name, detail=''):
    global N
    if not cond: print('FAIL', name, str(detail)[-1500:]); sys.exit(1)
    N += 1; print('OK', name)

# ── 週更 longform_weekly.py ──
def one(video='YT1', date=S1, rank=1): return len(P.yt) == 1 and done() == [(rank, date, video)]
fresh(); m = load_weekly(); r1, o1 = run(m); r2, o2 = run(m)
ok(r1 == r2 == 0 and one() and P.yt[0]['status'] == dict(selfDeclaredMadeForKids=False, containsSyntheticMedia=True, privacyStatus='private', publishAt=f'{S1}T19:00:00+08:00')
   and json.load(_open(MK()))['publish_at'] == f'{S1}T19:00:00+08:00' and not os.path.exists(MK() + '.intent'), '週更 正常：private＋publishAt 週日 19:00、回讀通過、重跑跳過', (o1, o2))
for kind in ('open', 'trunc'):
    fresh(); m = load_weekly(); BROKEN['yt.json'] = kind; r1, o1 = run(m); a = alerted(); kept = os.path.exists(MK() + '.intent'); nofile = not done()
    BROKEN.clear()
    if kind == 'trunc' and os.path.exists(MK()): os.remove(MK())   # 原子寫入下不會留下空 marker
    r2, o2 = run(m)
    ok(r1 == 1 and 'marker 寫入失敗' in a and kept and nofile and r2 == 0 and one() and os.path.exists(MK()), f'週更 marker 寫不進（{kind}）：rc 1＋alerts.log＋Telegram、保留 intent；重跑認領 private 影片不重傳', (r1, o1, r2, o2, done()))
fresh(); m = load_weekly(); P.put = 'lost'; r1, o1 = run(m)
ok(r1 == 0 and one(), '週更 回應遺失：同一次重試即認領，不重傳', o1)
fresh(); m = load_weekly(); P.put = 'refused'; r1, _ = run(m); P.put = 'ok'; r2, o2 = run(m)
ok(r1 == 1 and r2 == 0 and one(), '週更 平台沒收到：重跑補傳一支', o2)
fresh(); m = load_weekly(); BROKEN['yt.json'] = 'open'; run(m); BROKEN.clear(); P.query_down = True; r2, o2 = run(m)
ok(r2 == 1 and len(P.yt) == 1 and not done() and os.path.exists(MK() + '.intent'), '週更 回查失敗：不上傳、保留 intent', o2)
fresh(); m = load_weekly(); BROKEN['yt.json.intent'] = 'open'; r1, o1 = run(m)
ok(r1 == 1 and not P.yt, '週更 intent 寫不進：不上傳', o1)
fresh(); m = load_weekly(); P.put = 'lost_down'; run(m); P.put = 'ok'; P.query_down = False; m.BOOM = {1}; r2, o2 = run(m)
ok(r2 == 1 and len(P.yt) == 1 and os.path.exists(MK() + '.intent'), '週更 上次結果不明＋重跑產製失敗：不換題、不清工作目錄', o2)
m.BOOM = set(); r3, o3 = run(m)
ok(r3 == 0 and one(), '週更 上例排除後重跑：認領', o3)
fresh(); m = load_weekly(); BROKEN['yt.json'] = 'open'; run(m); BROKEN.clear()
for i in range(60): add(f'Short{i}', dict(privacyStatus='public'))
r2, o2 = run(m, 1); longs = [v['title'] for v in P.yt if v['title'].startswith('長片')]
ok(r2 == 0 and sorted(longs) == ['長片題1', '長片題2'] and [(r, d) for r, d, v in done()] == [(1, S1), (2, S2)] and not os.path.exists(MK() + '.intent'),
   '週更 下週才重跑（中間 60 支 Shorts、翻頁）：上週認領入佇列，本週上下一題', (o2, longs, done()))
fresh(); m = load_weekly(); BROKEN['yt.json'] = 'open'; run(m); BROKEN.clear(); P.query_down = True; r2, o2 = run(m, 1)
ok(r2 == 1 and len(P.yt) == 1 and not done(), '週更 下週重跑但回查失敗：整場中止、不上傳', o2)
fresh(); m = load_weekly(); P.put = 'refused'; run(m); P.put = 'ok'; r2, o2 = run(m, 1)
ok(r2 == 0 and len(P.yt) == 1 and done() == [(1, S2, 'YT1')] and not os.path.exists(MK() + '.intent'), '週更 上週沒傳成：清遺留紀錄，下週照常上一支', (o2, done()))

# ── 手動單次 yt_upload_long.py ──
mk = f'{T}/wd/yt_long.json'
fresh(); r1, o1 = single(); r2, o2 = single()
ok(r1 == r2 == 0 and len(P.yt) == 1 and json.load(_open(mk))['id'] == 'YT1' and not os.path.exists(mk + '.intent'), '單次 正常：傳一次、重跑跳過', (o1, o2))
for kind in ('open', 'trunc'):
    fresh(); BROKEN['yt_long.json'] = kind; r1, o1 = single(); a = alerted(); BROKEN.clear()
    if os.path.exists(mk): os.remove(mk)
    r2, o2 = single()
    ok(r1 == 1 and 'marker 寫入失敗' in a and r2 == 0 and len(P.yt) == 1 and json.load(_open(mk))['id'] == 'YT1', f'單次 marker 寫不進（{kind}）：回失敗＋告警；重跑認領', (r1, o1, o2))
fresh(); P.put = 'lost'; single(); P.put = 'ok'; r2, o2 = single()
ok(r2 == 0 and len(P.yt) == 1, '單次 回應遺失：重跑認領', o2)
fresh(); P.put = 'refused'; single(); P.put = 'ok'; r2, o2 = single()
ok(r2 == 0 and len(P.yt) == 1, '單次 平台沒收到：重跑補傳一支', o2)
fresh(); P.put = 'lost'; single(); P.put = 'ok'; P.query_down = True; r2, o2 = single()
ok(r2 == 1 and len(P.yt) == 1 and '回查失敗' in alerted(), '單次 回查失敗：不上傳、告警', o2)
fresh(); BROKEN['yt_long.json.intent'] = 'open'; r1, o1 = single()
ok(r1 == 1 and not P.yt, '單次 intent 寫不進：不上傳', o1)
print(f'全部通過（{N} 項）')
shutil.rmtree(T, ignore_errors=True)
