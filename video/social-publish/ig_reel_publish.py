#!/usr/bin/env python3
"""【部署在 hermes：~/video_publish/】IG Reels 發布（Page token 只留在 hermes ~/.env，不外流）。
用法: ig_reel_publish.py KEY check                                 → 唯讀：token/IG 帳號/所需權限檢查，不建任何東西
      IG_CONFIRM=yes-publish ig_reel_publish.py KEY publish URL    → 建 container→等處理→media_publish；讀 staging/KEY/ig_meta.json
marker: staging/KEY/ig_reel_posted.txt（已發）、ig_container.txt（已建未發：重跑沿用同一 container，不重建→不重複）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(2, 4))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, time, ssl, urllib.request, urllib.error, urllib.parse
CTX = ssl.create_default_context(); ENV = {}
for l in open(os.path.expanduser('~/.env')):
    l = l.strip()
    if '=' in l and not l.startswith('#'): k, v = l.split('=', 1); ENV[k] = v.strip().strip('"\'')
PAGE = ENV.get('FB_PAGE_ID'); TOKEN = ENV.get('FB_PAGE_ACCESS_TOKEN') or ENV.get('FB_ACCESS_TOKEN'); G = 'https://graph.facebook.com/v21.0'
NEED = ('instagram_basic', 'instagram_content_publish')
def red(s): return str(s).replace(TOKEN or '\0', '***')
def call(m, path, **p):
    import hmac, hashlib
    p['access_token'] = TOKEN
    if ENV.get('FB_APP_SECRET'): p['appsecret_proof'] = hmac.new(ENV['FB_APP_SECRET'].encode(), TOKEN.encode(), hashlib.sha256).hexdigest()
    q = urllib.parse.urlencode(p)
    req = urllib.request.Request(f'{G}/{path}' + ('?' + q if m == 'GET' else ''), data=q.encode() if m == 'POST' else None, method=m)
    try: return json.load(urllib.request.urlopen(req, timeout=120, context=CTX))
    except urllib.error.HTTPError as e: raise SystemExit(f'HTTP {e.code} {red(e.read()[:300])}')
def ig_id():
    r = call('GET', PAGE, fields='instagram_business_account{id,username}'); a = r.get('instagram_business_account')
    if not a: raise SystemExit('粉專未綁 IG business 帳號')
    return a['id'], a['username']
def check():
    iid, user = ig_id(); d = call('GET', 'debug_token', input_token=TOKEN).get('data', {}); sc = d.get('scopes', [])
    miss = [s for s in NEED if s not in sc]
    print(f'IG 帳號 {user} (id={iid})；token type={d.get("type")}；缺少權限: {miss or "無"}')
    return 2 if miss else 0
def main():
    key, cmd = sys.argv[1], sys.argv[2]
    if not (PAGE and TOKEN): raise SystemExit('缺 FB_PAGE_ID / token（~/.env）')
    if cmd == 'check': return check()
    if cmd == 'probe':  # 只建 container 驗 IG 能否抓取該網址，絕不 media_publish
        iid, _ = ig_id(); pp = dict(media_type='REELS', video_url=sys.argv[3], caption='container probe (not published)')
        if len(sys.argv) > 4: pp['cover_url'] = sys.argv[4]
        cid = call('POST', f'{iid}/media', **pp)['id']
        for i in range(40):
            s = call('GET', cid, fields='status_code,status'); print('probe', i, s.get('status_code'), s.get('status') if s.get('status_code') != 'FINISHED' else '')
            if s.get('status_code') in ('FINISHED', 'ERROR', 'EXPIRED'): return 0 if s['status_code'] == 'FINISHED' else 3
            time.sleep(10)
        return 4
    if cmd != 'publish' or os.environ.get('IG_CONFIRM') != 'yes-publish': raise SystemExit('未確認，拒絕發布')
    d = os.path.expanduser(f'~/video_publish/staging/{key}'); mk = f'{d}/ig_reel_posted.txt'; ck = f'{d}/ig_container.txt'
    if os.path.exists(mk): print('IG 已發過(marker)，跳過', open(mk).read().strip()); return 0
    if check(): raise SystemExit('權限不足，不發布')
    iid, _ = ig_id(); url = sys.argv[3]; cap = json.load(open(f'{d}/ig_meta.json', encoding='utf-8'))['caption']
    if os.path.exists(ck): cid = open(ck).read().strip(); print('沿用既有 container', cid)
    else:
        pp = dict(media_type='REELS', video_url=url, caption=cap, share_to_feed='true')
        if len(sys.argv) > 4: pp['cover_url'] = sys.argv[4]
        cid = None; strategy = os.environ.get('IG_TRIAL')
        if strategy in ('SS_PERFORMANCE', 'MANUAL'):   # 2026-12-28 試驗 Reel：帳號資格不符（粉絲數）時 IG 回 400，退回一般 Reel
            tp = {k: v for k, v in pp.items() if k != 'share_to_feed'}
            try: cid = call('POST', f'{iid}/media', is_ai_generated='true', trial_params=json.dumps({'graduation_strategy': strategy}), **tp)['id']; print('IG 試驗Reel=是', strategy)
            except SystemExit as e: print('試驗 Reel 被拒，退回一般 Reel:', str(e)[:120])
        if not cid:
            try: cid = call('POST', f'{iid}/media', is_ai_generated='true', **pp)['id']   # 2026-12-26 Meta「AI info」標籤（2026-06-22 changelog；IG container 參數）
            except SystemExit as e: print('is_ai_generated 被拒，退回不帶旗標:', str(e)[:160]); cid = call('POST', f'{iid}/media', **pp)['id']
        open(ck, 'w').write(cid + '\n')
    for i in range(40):
        s = call('GET', cid, fields='status_code,status')
        if s.get('status_code') == 'FINISHED': break
        if s.get('status_code') in ('ERROR', 'EXPIRED'): raise SystemExit(f'container {s}')
        time.sleep(15)
    else: raise SystemExit('container 逾時未 FINISHED（未發布，下次重跑沿用同一 container）')
    m = call('POST', f'{iid}/media_publish', creation_id=cid)['id']; open(mk, 'w').write(f'{m}|{key}\n'); print('IG 已發布', m)
    try: print('IG AI 標籤讀回 is_ai_generated =', call('GET', m, fields='is_ai_generated').get('is_ai_generated'))
    except SystemExit as e: print('IG AI 標籤讀回失敗:', str(e)[:120])
    return 0
sys.exit(main())
