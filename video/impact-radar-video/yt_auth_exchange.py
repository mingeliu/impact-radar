#!/usr/bin/env python3 -I
"""用授權碼換 refresh token，存 ~/.yt_oauth.json(600)（格式給 yt_upload.py）。不印任何 secret/token。
用法: yt_auth_exchange.py '<導向後的完整網址或單純 code>'"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, sys, urllib.request, urllib.parse, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.expanduser('~/.yt_oauth.json')
c = json.load(open(os.path.expanduser('~/.yt_client.json')))['installed']; s = json.load(open(f'{HERE}/state/yt_auth.json'))
arg = sys.argv[1].strip(); code = arg
if '?' in arg or arg.startswith('http'):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(arg).query)
    if q.get('error'): sys.exit(f"授權被拒: {q['error'][0]}")
    if q.get('state', [''])[0] != s['state']: sys.exit('state 不符，請重新產生 URL')
    code = q['code'][0]
req = urllib.request.Request(c['token_uri'], urllib.parse.urlencode(dict(code=code, client_id=c['client_id'], client_secret=c['client_secret'],
    redirect_uri=s['redirect'], grant_type='authorization_code', code_verifier=s['verifier'])).encode())
try: r = json.load(urllib.request.urlopen(req, timeout=60))
except urllib.error.HTTPError as e: sys.exit(f"換 token 失敗 HTTP {e.code}: {json.loads(e.read() or b'{}').get('error_description', '')}")
if not r.get('refresh_token'): sys.exit('回應沒有 refresh_token（請重新產生 URL 並重新同意）')
fd = os.open(OUT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as f: json.dump(dict(client_id=c['client_id'], client_secret=c['client_secret'], refresh_token=r['refresh_token']), f)
os.chmod(OUT, 0o600); os.remove(f'{HERE}/state/yt_auth.json'); print('已寫入 ~/.yt_oauth.json (600)，scope:', r.get('scope'))
if 'youtube.upload' not in (r.get('scope') or ''): print('[警告] 未授予 youtube.upload，上傳會失敗；請重新同意並勾選全部權限')
