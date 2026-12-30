#!/usr/bin/env python3
"""把 clicks_long.csv／posts.csv／threads_posts.csv／threads_pairs.csv／metrics_long.csv／experiments.jsonl／outcomes_daily.csv 同步到私有 llm-wiki（notes/impact-radar-data/），讓其他台讀得到。
只複製這七個檔（不含任何憑證）；內容沒變就不 commit；push 後回讀遠端 HEAD；失敗寫 alerts.log 並經 hermes 發 Telegram。
用法: sync_wiki.py [來源目錄=本檔所在目錄]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(0, 1))
import os, sys, re, shutil, subprocess, time

FILES = ('clicks_long.csv', 'posts.csv', 'threads_posts.csv', 'threads_pairs.csv',
         'metrics_long.csv', 'experiments.jsonl', 'outcomes_daily.csv')
REPO = os.environ.get('WIKI_DIR') or os.path.expanduser('~/work/llm-wiki')
URL = 'https://github.com/mingeliu/llm-wiki.git'
SUB = 'notes/impact-radar-data'


def git(*args, repo=None):
    r = subprocess.run(['git', '-C', repo or REPO, *args], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f'git {args[0]} 失敗: {r.stderr.strip()[-200:]}')
    return r.stdout.strip()


def sync(src):
    """回傳 'unchanged' 或已推送的 commit；任何失敗丟例外"""
    if not os.path.isdir(f'{REPO}/.git'):
        subprocess.run(['git', 'clone', '-q', URL, REPO], check=True, capture_output=True, timeout=300)
    git('pull', '-q', '--rebase')
    dst = f'{REPO}/{SUB}'
    os.makedirs(dst, exist_ok=True)
    present = [f for f in FILES if os.path.exists(f'{src}/{f}')]
    if len(present) != len(FILES):
        raise RuntimeError('來源缺檔: ' + '、'.join(sorted(set(FILES) - set(present))))
    for f in present:
        shutil.copyfile(f'{src}/{f}', f'{dst}/{f}')
    git('add', '--', *[f'{SUB}/{f}' for f in present])
    if git('diff', '--cached', '--name-only'):
        git('commit', '-q', '-m', f"[claude-a1] notes: impact-radar 數據同步 {time.strftime('%F %H:%M')}")
    elif git('rev-list', '--count', '@{u}..HEAD') == '0':
        return 'unchanged'
    for attempt in range(3):
        try:
            git('push', '-q'); break
        except RuntimeError:
            if attempt == 2: raise
            git('pull', '-q', '--rebase')
    head = git('rev-parse', 'HEAD')
    if git('ls-remote', 'origin', 'HEAD').split()[0] != head:
        raise RuntimeError('push 後遠端 HEAD 與本機不一致')
    return head[:8]


def alert(msg):
    prod = os.path.expanduser('~/work/impact-radar-video')
    with open(f'{prod}/logs/alerts.log', 'a', encoding='utf-8') as f:
        f.write(f"{time.strftime('%F %T')} [ALERT] {msg}\n")
    try:   # 既有通道：hermes 的 Telegram（同 hermes_deploy.notify）
        host = re.search(r"host='([^']+)'", open(f'{prod}/pipeline.py').read()).group(1)
        code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
        subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, f'python3 -c "{code}"'], input=msg, text=True, capture_output=True, timeout=60, check=True)
    except Exception as e:
        print('告警送出失敗', type(e).__name__)


def sync_or_alert(src):
    try:
        r = sync(src); print('llm-wiki 同步', r); return True
    except Exception as e:
        print('llm-wiki 同步失敗', str(e)[:200]); alert(f'impact-radar 數據同步 llm-wiki 失敗: {str(e)[:200]}'); return False


if __name__ == '__main__':
    sys.exit(0 if sync_or_alert(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))) else 1)
