#!/usr/bin/env python3 -I
"""憑證到期／失效每日監看（claude-a1；systemd user timer 每日 02:45）。不輸出任何憑證值。
- Threads：長效 60 天，剩 <21 天自動 refresh（新 token 寫回 ~/.threads_token 600，舊檔留 .bak，meta 記到期日）；refresh 失敗或剩 <7 天 → 告警
- YouTube：以 refresh token 換 access，失敗（invalid_grant＝過期／撤銷）→ 告警
- HF token、gh token：活性檢查
- hermes：呼叫 ~/.hermes/scripts/cred_probe.py（GitHub PAT、Gemini、NVIDIA、FinMind）；FB／IG 由 hermes 端 fb_token_tool.py check（cron 02:30）負責
告警：經 ssh 用 hermes 的 Telegram 送出（同一則訊息一天一次），並寫 logs/cred_watch.log。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, re, subprocess, sys, time, datetime, urllib.request, urllib.parse, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); H = os.path.expanduser
def host():
    m = re.search(r"host='([^']+)'", open(f'{HERE}/pipeline.py', encoding='utf-8').read()); return m.group(1)
SSH = ['ssh', '-o', 'BatchMode=yes', host()]
def log(s):
    os.makedirs(f'{HERE}/logs', exist_ok=True); line = f"{datetime.datetime.now():%F %T} {s}"; print(line); open(f'{HERE}/logs/cred_watch.log', 'a').write(line + '\n')
def get(u, hd=None):
    try: r = urllib.request.urlopen(urllib.request.Request(u, headers=hd or {}), timeout=30); return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read())
        except Exception: return e.code, {}
    except Exception as e: return type(e).__name__, {}
problems = []
# Threads
tp = H('~/.threads_token'); mp = tp + '.meta'
try:
    meta = json.load(open(mp)); left = (meta['expires_at'] - time.time()) / 86400
except Exception:
    meta, left = None, -1
if meta is None or left < 21:
    t = open(tp).read().strip()
    s, d = get('https://graph.threads.net/refresh_access_token?' + urllib.parse.urlencode(dict(grant_type='th_refresh_token', access_token=t)))
    if s == 200 and d.get('access_token'):
        import shutil; shutil.copy2(tp, tp + '.bak'); os.chmod(tp + '.bak', 0o600)
        fd = os.open(tp, os.O_WRONLY | os.O_TRUNC, 0o600); os.write(fd, (d['access_token'] + '\n').encode()); os.close(fd)
        json.dump(dict(refreshed_at=int(time.time()), expires_at=int(time.time()) + int(d['expires_in'])), open(mp, 'w')); os.chmod(mp, 0o600)
        log(f"Threads token 已 refresh，新到期 {datetime.datetime.fromtimestamp(time.time() + int(d['expires_in'])):%F}")
    else:
        problems.append(f'Threads token refresh 失敗（HTTP {s}），剩 {left:.0f} 天')
else: log(f'Threads OK，剩 {left:.0f} 天')
# YouTube
try:
    o = json.load(open(H('~/.yt_oauth.json')))
    r = urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token', urllib.parse.urlencode(dict(client_id=o['client_id'], client_secret=o['client_secret'], refresh_token=o['refresh_token'], grant_type='refresh_token')).encode()), timeout=30)
    log('YouTube refresh OK')
except urllib.error.HTTPError as e: problems.append(f"YouTube refresh token 失效（{json.loads(e.read() or b'{}').get('error')}），需重新授權（yt_auth_url.py --stats）")
except Exception as e: problems.append(f'YouTube 檢查例外 {type(e).__name__}')
# HF / gh
s, _ = get('https://huggingface.co/api/whoami-v2', {'Authorization': 'Bearer ' + open(H('~/.hf_token_tmp')).read().strip()}); (log('HF OK') if s == 200 else problems.append(f'HF token 失效（HTTP {s}）'))
tok = subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip()
s, _ = get('https://api.github.com/user', {'Authorization': 'token ' + tok, 'User-Agent': 'x'}); (log('gh OK') if s == 200 else problems.append(f'claude-a1 gh token 失效（HTTP {s}）'))
# hermes
r = subprocess.run(SSH + ['python3 ~/.hermes/scripts/cred_probe.py'], capture_output=True, text=True, timeout=120)
for l in r.stdout.splitlines():
    log('hermes ' + l)
    if l.startswith(('[FAIL]', '[WARN]')): problems.append('hermes ' + l)
if r.returncode not in (0, 1): problems.append(f'hermes 探測執行失敗 rc={r.returncode}')
# 告警（同訊息一天一次）
st_path = f'{HERE}/state/cred_watch_alert.json'
try: st = json.load(open(st_path))
except Exception: st = {}
today = datetime.date.today().isoformat(); new = {}; send = []
for p in problems:
    new[p] = today
    if st.get(p) != today: send.append(p)
json.dump(new, open(st_path, 'w'))
if send:
    msg = '⚠️ 全球衝擊雷達憑證告警：\n' + '\n'.join(send)
    code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
    subprocess.run(SSH + ['python3', '-c', '"' + code + '"'], input=msg, text=True, timeout=60)
    log('已送 Telegram：' + ' | '.join(send))
log('完成；問題 %d 項' % len(problems)); sys.exit(1 if problems else 0)
