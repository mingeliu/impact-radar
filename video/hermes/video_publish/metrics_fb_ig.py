#!/usr/bin/env python3
"""【部署在 hermes：~/video_publish/metrics_fb_ig.py】唯讀：依 staging/*/ 的 marker 取 FB Reels／FB 影音貼文／IG Reels 指標，JSON 印到 stdout（以 key 為索引）。
不印 token、不寫入任何貼文。用法: metrics_fb_ig.py [最近 N 個 key，預設 40]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 1), pos_re=[r"\d+"])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, glob, urllib.request, urllib.parse, urllib.error, hmac, hashlib
ENV = {}
for l in open(os.path.expanduser('~/.env')):
    l = l.strip()
    if '=' in l and not l.startswith('#'): k, v = l.split('=', 1); ENV[k] = v.strip()
P = ENV.get('FB_PAGE_ID'); T = ENV.get('FB_PAGE_TOKEN') or ENV.get('FB_ACCESS_TOKEN') or ENV.get('FB_PAGE_ACCESS_TOKEN'); S = ENV.get('FB_APP_SECRET')
PF = hmac.new(S.encode(), T.encode(), hashlib.sha256).hexdigest() if S and T else ''
def g(path, **q):
    q['access_token'] = T
    if PF: q['appsecret_proof'] = PF
    try: r = json.load(urllib.request.urlopen(f'https://graph.facebook.com/v21.0/{path}?' + urllib.parse.urlencode(q), timeout=40))
    except urllib.error.HTTPError as e:
        try: return {'ERR': json.loads(e.read())['error'].get('message', '')[:120]}
        except Exception: return {'ERR': f'HTTP {e.code}'}
    r.pop('paging', None); return r
def first(path):
    try: return open(path).read().strip().split('|')[0]
    except Exception: return None
def reel(vid):
    o = {}; r = g(vid, fields='views,length,created_time,permalink_url,likes.summary(true).limit(0),comments.summary(true).limit(0)')
    if 'ERR' in r: return r
    o.update(views=r.get('views'), length=r.get('length'), created=r.get('created_time'), permalink=r.get('permalink_url'), likes=r.get('likes', {}).get('summary', {}).get('total_count'), comments=r.get('comments', {}).get('summary', {}).get('total_count'))
    v = g(vid + '/video_insights')
    for x in v.get('data', []):
        n = x['name']; val = x['values'][0]['value']
        if n in ('fb_reels_total_plays', 'post_video_avg_time_watched', 'post_video_view_time', 'fb_reels_replay_count', 'post_video_followers'): o[n] = val
        if n == 'post_video_social_actions': o['social_actions'] = val
        if n == 'post_video_retention_graph' and isinstance(val, dict): o['ret'] = {s: val.get(s) for s in ('1', '3', '5', '10', '15', '30') if s in val}
    return o
def feed(pid):
    r = g(pid, fields='created_time,permalink_url,likes.summary(true).limit(0),comments.summary(true).limit(0),shares'); o = {}
    if 'ERR' not in r: o = dict(created=r.get('created_time'), permalink=r.get('permalink_url'), likes=r.get('likes', {}).get('summary', {}).get('total_count'), comments=r.get('comments', {}).get('summary', {}).get('total_count'), shares=(r.get('shares') or {}).get('count', 0))
    i = g(pid + '/insights', metric='post_media_view')
    if 'ERR' not in i and i.get('data'): o['post_media_view'] = i['data'][0]['values'][0]['value']
    return o
def ig(mid):
    r = g(mid, fields='like_count,comments_count,timestamp,permalink,media_product_type,is_ai_generated'); o = {}
    if 'ERR' not in r: o = dict(likes=r.get('like_count'), comments=r.get('comments_count'), created=r.get('timestamp'), permalink=r.get('permalink'), media_type=r.get('media_product_type'), is_ai_generated=(None if r.get('is_ai_generated') is None else int(bool(r.get('is_ai_generated')))))
    i = g(mid + '/insights', metric='views,reach,likes,comments,shares,saved,total_interactions,ig_reels_avg_watch_time')
    if 'ERR' not in i: o.update({x['name']: x['values'][0]['value'] for x in i.get('data', [])})
    return o
out = {}
dirs = sorted(glob.glob(os.path.expanduser('~/video_publish/staging/*/')), key=os.path.getmtime)[-int(sys.argv[1] if len(sys.argv) > 1 else 40):]
for d in dirs:
    key = os.path.basename(d.rstrip('/')); rec = {}
    v = first(d + 'fb_reel_posted.txt'); f = first(d + 'fb_feed_posted.txt'); i = first(d + 'ig_reel_posted.txt')
    if v: rec['fb_reel'] = reel(v)
    if f: rec['fb_feed'] = feed(f)
    if i: rec['ig_reel'] = ig(i)
    # 首則留言狀態（marker 存在＝已發；2026-12-26 起才有，更早的 key 標 0 但屬「流程未上線」非失敗）
    for nm, plat in (('fb_reel_comment.txt', 'fb_reel'), ('fb_feed_comment.txt', 'fb_feed')):
        if plat in rec:
            rec[plat]['first_comment'] = 1 if os.path.exists(d + nm) else 0
            cid = first(d + nm)
            if cid: rec[plat]['first_comment_id'] = cid
    if rec: out[key] = rec
acc = g(P, fields='fan_count,followers_count,instagram_business_account{followers_count,media_count}') if P else {}
if 'ERR' not in acc:
    ia = acc.get('instagram_business_account') or {}
    out['_account'] = dict(fb=dict(fans=acc.get('fan_count'), followers=acc.get('followers_count')), ig=dict(followers=ia.get('followers_count'), media=ia.get('media_count')))
print(json.dumps(out, ensure_ascii=False))
