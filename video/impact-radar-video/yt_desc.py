#!/usr/bin/env python3
"""YouTube 說明欄讀／改（2026-12-25 揭露修正用）。用法: yt_desc.py get VIDEO_ID... | set VIDEO_ID NEWDESC_FILE。不印任何 token。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(2, 99), first_in={'get', 'set'})   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, json, os, urllib.request, urllib.parse, urllib.error
o = json.load(open(os.path.expanduser('~/.yt_oauth.json')))
def tok():
    return json.load(urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token', urllib.parse.urlencode(dict(
        client_id=o['client_id'], client_secret=o['client_secret'], refresh_token=o['refresh_token'], grant_type='refresh_token')).encode()), timeout=30))['access_token']
def get(vid, t):
    d = json.load(urllib.request.urlopen(urllib.request.Request(f'https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id={vid}', headers={'Authorization': 'Bearer ' + t}), timeout=30))
    return d['items'][0] if d.get('items') else None
if __name__ == '__main__':
    t = tok()
    if sys.argv[1] == 'get':
        for v in sys.argv[2:]:
            it = get(v, t); print('==', v, it['snippet']['title'] if it else None, it['status'].get('privacyStatus') if it else ''); print(it['snippet']['description'] if it else '')
    elif sys.argv[1] == 'set':
        v, f = sys.argv[2], sys.argv[3]; it = get(v, t); sn = it['snippet']
        body = dict(id=v, snippet=dict(title=sn['title'], description=open(f, encoding='utf-8').read(), categoryId=sn['categoryId'], tags=sn.get('tags', []), defaultLanguage=sn.get('defaultLanguage', 'zh-TW'), defaultAudioLanguage='zh-TW'))   # 2026-12-26：update 會清掉未帶的欄位，須一併帶 defaultAudioLanguage
        try:
            r = urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/videos?part=snippet', json.dumps(body).encode(), method='PUT', headers={'Authorization': 'Bearer ' + t, 'Content-Type': 'application/json'}), timeout=60)
            print('OK', r.status)
        except urllib.error.HTTPError as e: print('HTTP', e.code, e.read()[:300]); sys.exit(1)
