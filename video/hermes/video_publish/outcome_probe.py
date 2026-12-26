#!/usr/bin/env python3
"""【部署在 hermes：~/video_publish/outcome_probe.py】純讀取（Graph GET）：兩欄檢核用。
回報最近 N 天（預設 7）各 key 的 FB Reel／FB 動態／IG 的貼文 ID（取自 staging marker），以及該貼文底下「實質留言」的當日新增數。
實質留言＝非本帳號、去除空白後 ≥8 字、不是純連結。私訊不在此量測（無官方可自動化的唯讀路徑）。
不發布、不寫檔、不印 token。用法: outcome_probe.py [天數=7] [YYYY-MM-DD=今天]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 2), pos_re=[r"\d+", r"\d{4}-\d{2}-\d{2}"])
import sys, os, json, glob, re, hmac, hashlib, datetime, urllib.request, urllib.parse, urllib.error
ENV = {}
for l in open(os.path.expanduser('~/.env')):
    l = l.strip()
    if '=' in l and not l.startswith('#'): k, v = l.split('=', 1); ENV[k] = v.strip()
P = ENV.get('FB_PAGE_ID'); T = ENV.get('FB_PAGE_TOKEN') or ENV.get('FB_ACCESS_TOKEN') or ENV.get('FB_PAGE_ACCESS_TOKEN'); S = ENV.get('FB_APP_SECRET')
PF = hmac.new(S.encode(), T.encode(), hashlib.sha256).hexdigest() if S and T else ''
TZ = datetime.timezone(datetime.timedelta(hours=8)); DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 7
DAY = sys.argv[2] if len(sys.argv) > 2 else datetime.datetime.now(TZ).strftime('%F')
def g(path, **q):
    q['access_token'] = T
    if PF: q['appsecret_proof'] = PF
    try: r = json.load(urllib.request.urlopen(f'https://graph.facebook.com/v21.0/{path}?' + urllib.parse.urlencode(q), timeout=40))
    except urllib.error.HTTPError as e: return {'ERR': e.code}
    except Exception as e: return {'ERR': type(e).__name__}
    r.pop('paging', None); return r
def on_day(ts):
    try: return datetime.datetime.strptime(ts, '%Y-%m-%dT%H:%M:%S%z').astimezone(TZ).strftime('%F') == DAY
    except Exception: return False
def substantive(text): t = (text or '').strip(); return len(t) >= 8 and not re.fullmatch(r'(https?://\S+\s*)+', t)
ia = (g(P, fields='instagram_business_account').get('instagram_business_account') or {}).get('id')
ig_user = (g(ia, fields='username').get('username') if ia else None)
def fb_cmt(pid):
    r = g(f'{pid}/comments', fields='from{id},message,created_time', limit=50, filter='stream')
    if 'ERR' in r: return None
    return sum(1 for c in r.get('data', []) if (c.get('from') or {}).get('id') != P and substantive(c.get('message')) and on_day(c.get('created_time', '')))
def ig_cmt(mid):
    r = g(f'{mid}/comments', fields='text,username,timestamp', limit=50)
    if 'ERR' in r: return None
    return sum(1 for c in r.get('data', []) if c.get('username') != ig_user and substantive(c.get('text')) and on_day(c.get('timestamp', '')))
def first(f):
    try:
        v = open(f).read().splitlines()[0].split('|')[0].strip()
        return v if re.fullmatch(r'[\d_]+', v) else None   # 非數字（如 SKIPPED-…）不是貼文 ID
    except Exception: return None
cut = (datetime.datetime.strptime(DAY, '%Y-%m-%d') - datetime.timedelta(days=DAYS)).strftime('%F')
out = {'day': DAY, 'keys': {}, 'ok': {'fb': True, 'ig': bool(ia and ig_user)}}
for d in sorted(glob.glob(os.path.expanduser('~/video_publish/staging/*/'))):
    k = os.path.basename(d.rstrip('/'))
    if not (cut <= k[:10] <= DAY): continue
    rec = {nm: first(d + f + '.txt') for nm, f in (('fb_reel_id', 'fb_reel_posted'), ('fb_feed_id', 'fb_feed_posted'), ('ig_id', 'ig_reel_posted'))}
    rec['fb_comments'] = None; rec['ig_comments'] = None; n = []
    for nm in ('fb_reel_id', 'fb_feed_id'):
        if rec[nm]:
            c = fb_cmt(rec[nm])
            if c is None: out['ok']['fb'] = False; out.setdefault('errors', []).append(f'{k}:{nm}')
            else: n.append(c)
    if n: rec['fb_comments'] = sum(n)
    if rec['ig_id']:
        c = ig_cmt(rec['ig_id'])
        if c is None: out['ok']['ig'] = False; out.setdefault('errors', []).append(f'{k}:ig')
        else: rec['ig_comments'] = c
    out['keys'][k] = rec
print(json.dumps(out, ensure_ascii=False))
