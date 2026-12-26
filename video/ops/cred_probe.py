#!/usr/bin/env python3
"""hermes 端憑證活性探測（~/.hermes/scripts/cred_probe.py）。失效者印 [FAIL] 並回傳 1；不輸出任何憑證值。由 claude-a1 cred_watch.py 每日經 ssh 呼叫。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, re, sys, subprocess, urllib.request, urllib.error
def load(p):
    e = {}
    for l in open(os.path.expanduser(p)):
        if '=' in l and not l.startswith(('#', ' ')) and l.strip():
            k, v = l.rstrip('\n').split('=', 1); e[k.strip()] = v.strip().strip('\'"')
    return e
def req(u, h=None):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=h or {}), timeout=20).status, None
    except urllib.error.HTTPError as e: return e.code, e.headers.get('github-authentication-token-expiration')
    except Exception as e: return type(e).__name__, None
e, h = load('~/.env'), load('~/.hermes/.env'); bad = 0
def chk(name, res):
    global bad
    st, exp = res
    if st != 200: print(f'[FAIL] {name} → {st}'); bad = 1
    elif exp: print(f'[WARN] {name} 有到期日 {exp}'); bad = 1
    else: print(f'[OK] {name}')
if e.get('Github_API_key'): chk('GitHub PAT(.env Github_API_key)', req('https://api.github.com/user', {'Authorization': 'token ' + e['Github_API_key'], 'User-Agent': 'x'}))
u = subprocess.run(['git', '-C', os.path.expanduser('~/my_knowledge_vault/global_impact_radar/site'), 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip()
m = re.match(r'https://([^@]+)@', u)
if m: chk('GitHub PAT(站台 repo remote)', req('https://api.github.com/user', {'Authorization': 'token ' + m.group(1).split(':')[-1], 'User-Agent': 'x'}))
if h.get('GEMINI_API_KEY'): chk('Gemini API key', req('https://generativelanguage.googleapis.com/v1beta/models?key=' + h['GEMINI_API_KEY']))
if h.get('NVIDIA_API_KEY'): chk('NVIDIA API key', req('https://integrate.api.nvidia.com/v1/models', {'Authorization': 'Bearer ' + h['NVIDIA_API_KEY']}))
if e.get('FINMIND_API_KEY'): chk('FinMind token', req('https://api.web.finmindtrade.com/v2/user_info', {'Authorization': 'Bearer ' + e['FINMIND_API_KEY']}))
sys.exit(bad)
