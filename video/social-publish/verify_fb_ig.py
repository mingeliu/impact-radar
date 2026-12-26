#!/usr/bin/env python3
"""【部署在 hermes：~/video_publish/verify_fb_ig.py】純讀取（Graph GET）：回報指定日期（台北）粉專 Reels／動態貼文／IG 媒體數量，以及 staging marker 與首則留言是否存在。
絕不發布、不寫任何檔案、不印 token。用法: verify_fb_ig.py [YYYY-MM-DD=今天]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 1), pos_re=[r"\d{4}-\d{2}-\d{2}"])
import sys, os, json, glob, hmac, hashlib, datetime, urllib.request, urllib.parse, urllib.error
ENV = {}
for l in open(os.path.expanduser('~/.env')):
    l = l.strip()
    if '=' in l and not l.startswith('#'): k, v = l.split('=', 1); ENV[k] = v.strip()
P = ENV.get('FB_PAGE_ID'); T = ENV.get('FB_PAGE_TOKEN') or ENV.get('FB_ACCESS_TOKEN') or ENV.get('FB_PAGE_ACCESS_TOKEN'); S = ENV.get('FB_APP_SECRET')
PF = hmac.new(S.encode(), T.encode(), hashlib.sha256).hexdigest() if S and T else ''
TZ = datetime.timezone(datetime.timedelta(hours=8)); DAY = sys.argv[1] if len(sys.argv) > 1 else datetime.datetime.now(TZ).strftime('%F')
def g(path, **q):
    q['access_token'] = T
    if PF: q['appsecret_proof'] = PF
    try: r = json.load(urllib.request.urlopen(f'https://graph.facebook.com/v21.0/{path}?' + urllib.parse.urlencode(q), timeout=40))
    except urllib.error.HTTPError as e: return {'ERR': e.code}
    r.pop('paging', None); return r
def today(ts):
    try: return datetime.datetime.strptime(ts, '%Y-%m-%dT%H:%M:%S%z').astimezone(TZ).strftime('%F') == DAY
    except Exception: return False
out = {'day': DAY, 'fb_reels': [], 'fb_feed': [], 'ig': [], 'staging': {}}
r = g(f'{P}/video_reels', fields='id,created_time,description', limit=15)
out['fb_reels'] = [dict(id=x['id'], at=x.get('created_time')) for x in r.get('data', []) if today(x.get('created_time', ''))]
r = g(f'{P}/posts', fields='id,created_time,message,attachments{type}', limit=15)
out['fb_feed'] = [dict(id=x['id'], at=x.get('created_time')) for x in r.get('data', []) if today(x.get('created_time', ''))]
ia = (g(P, fields='instagram_business_account').get('instagram_business_account') or {}).get('id')
if ia:
    r = g(f'{ia}/media', fields='id,timestamp,media_product_type', limit=15)
    out['ig'] = [dict(id=x['id'], at=x.get('timestamp'), type=x.get('media_product_type')) for x in r.get('data', []) if today(x.get('timestamp', ''))]
for d in sorted(glob.glob(os.path.expanduser('~/video_publish/staging/*/'))):
    k = os.path.basename(d.rstrip('/'))
    if not k.startswith(DAY): continue
    rec = {}
    for nm in ('fb_reel_posted', 'fb_feed_posted', 'ig_reel_posted', 'fb_reel_comment', 'fb_feed_comment'):
        f = d + nm + '.txt'
        if os.path.exists(f):
            ls = [x for x in open(f).read().splitlines() if x.strip()]; rec[nm] = len(ls)
            if nm.endswith('comment') and ls: c = g(ls[0].split('|')[0], fields='id,created_time'); rec[nm + '_exists'] = 'ERR' not in c
    out['staging'][k] = rec
print(json.dumps(out, ensure_ascii=False))
