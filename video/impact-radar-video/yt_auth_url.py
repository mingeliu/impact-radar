#!/usr/bin/env python3 -I
"""產生 YouTube 授權 URL（scope=youtube.upload，offline access，PKCE）。verifier/state 存 state/yt_auth.json(600)。
用法: yt_auth_url.py [--stats]   （--stats＝upload＋youtube.readonly，供 yt_stats.py 讀觀看數；2026-12-22 新增）→ 印 URL；使用者同意(選品牌頻道)後瀏覽器會導到 http://localhost/?code=...（頁面打不開屬正常），複製整個網址給 yt_auth_exchange.py"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--stats', '--manage', '--analytics'}, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, sys, secrets, hashlib, base64, urllib.parse
SCOPES = ['https://www.googleapis.com/auth/youtube.upload'] + (['https://www.googleapis.com/auth/youtube.readonly'] if ('--stats' in sys.argv or '--manage' in sys.argv) else []) + (['https://www.googleapis.com/auth/youtube.force-ssl'] if '--manage' in sys.argv else []) + (['https://www.googleapis.com/auth/yt-analytics.readonly'] if '--analytics' in sys.argv else [])   # --analytics 再加 yt-analytics.readonly（需先在 GCP 專案啟用 YouTube Analytics API）；建議與 --manage 併用以保留既有權限   # --manage＝upload＋readonly＋force-ssl（可改既有影片說明；2026-12-25 揭露回改用）
HERE = os.path.dirname(os.path.abspath(__file__))
c = json.load(open(os.path.expanduser('~/.yt_client.json')))['installed']
ver = secrets.token_urlsafe(64); st = secrets.token_urlsafe(16)
chal = base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b'=').decode()
fd = os.open(f'{HERE}/state/yt_auth.json', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as f: json.dump(dict(verifier=ver, state=st, redirect=c['redirect_uris'][0]), f)
print(c['auth_uri'] + '?' + urllib.parse.urlencode(dict(client_id=c['client_id'], redirect_uri=c['redirect_uris'][0], response_type='code',
    scope=' '.join(SCOPES), access_type='offline', prompt='consent select_account', code_challenge=chal, code_challenge_method='S256', state=st)))
