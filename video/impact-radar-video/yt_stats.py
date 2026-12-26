#!/usr/bin/env python3 -I
"""讀取已發布 YouTube Shorts 的觀看／按讚／留言數（需 youtube.readonly；未授權時明說並結束，不當成錯誤）。
用法: yt_stats.py [video_id ...]   無參數＝讀 state/*.yt.json 全部。不印任何 token。2026-12-22 新增，授權後才能實測。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(0, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, sys, glob, urllib.request, urllib.parse, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); o = json.load(open(os.path.expanduser('~/.yt_oauth.json')))
def tok():
    r = json.load(urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token', urllib.parse.urlencode(dict(
        client_id=o['client_id'], client_secret=o['client_secret'], refresh_token=o['refresh_token'], grant_type='refresh_token')).encode()), timeout=30)); return r
try: r = tok()
except urllib.error.HTTPError as e: sys.exit(f"refresh 失敗 HTTP {e.code}: {json.loads(e.read() or b'{}').get('error')}（invalid_grant＝refresh token 已過期／被撤銷，需重新授權）")
if 'youtube.readonly' not in (r.get('scope') or ''): sys.exit('目前授權沒有 youtube.readonly，無法讀統計；請依 docs/CREDENTIALS.md 重新同意（yt_auth_url.py --stats）')
ids = sys.argv[1:] or [json.load(open(f))['id'] for f in sorted(glob.glob(f'{HERE}/state/*.yt.json'))]
for i in range(0, len(ids), 50):
    u = 'https://www.googleapis.com/youtube/v3/videos?' + urllib.parse.urlencode(dict(part='statistics,snippet', id=','.join(ids[i:i+50])))
    d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'Authorization': 'Bearer ' + r['access_token']}), timeout=30))
    for v in d.get('items', []):
        st = v['statistics']; print(v['id'], v['snippet']['publishedAt'][:10], 'views', st.get('viewCount'), 'likes', st.get('likeCount'), 'comments', st.get('commentCount'), v['snippet']['title'][:30])
