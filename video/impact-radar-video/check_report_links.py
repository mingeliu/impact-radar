#!/usr/bin/env python3
"""報告連結守門（2026-12-28）：當日報告頁必須回 200，部署失敗要告警。唯讀：不發布、不重試、不寫 state／marker。
起因：Workers Build 連續失敗（部署資產含 .git 超過單檔 25 MiB），push 成功但線上停舊版，FB 留言的 /2026-12-28 回 404。
檢查：①origin/main 最新 commit 的 Workers Builds 結果 ②repo 有當日頁（晨報／deep／trend）就要線上 200；晨報影片已產製但 repo 無當日頁也算 FAIL ③/.git/HEAD 不得公開。
用法: check_report_links.py [YYYY-MM-DD=今天] [--notify] [--base URL]
  --notify：有 FAIL 時經 hermes 既有 Telegram 通知擁有者。--base：改查別的站台（測試失敗路徑用）。結束碼 0＝通過，1＝有 FAIL。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--notify'}, value_flags={'--base'}, pos=(0, 1), pos_re=[r'\d{4}-\d{2}-\d{2}'])
import os, re, sys, time, datetime, subprocess, urllib.request, urllib.error

H = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.expanduser('~/work/repos/impact-radar'); GH = 'mingeliu/impact-radar'
SITE = 'https://impact-radar.mingeliu.workers.dev'
TZ = datetime.timezone(datetime.timedelta(hours=8))

def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=90, **kw)

def status(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'impact-radar-linkcheck'}), timeout=30) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return type(e).__name__

def wait200(url, tries=3, gap=60):
    """部署約需 1 分鐘且邊緣快取可能短暫回舊 404，重試後仍非 200 才算失敗。"""
    for n in range(tries):
        s = status(url)
        if s == 200 or n == tries - 1: return s
        time.sleep(gap)

def build_result():
    """回傳 (sha, conclusion)；查不到回 (sha 或 '', None)。"""
    sha = run(['git', '-C', REPO, 'ls-remote', 'origin', 'refs/heads/main']).stdout.split('\t')[0]
    if not sha: return '', None
    r = run(['gh', 'api', f'repos/{GH}/commits/{sha}/check-runs', '--jq', '.check_runs[]|select(.name|startswith("Workers Builds"))|.conclusion'])
    return sha, (r.stdout.split() or [None])[0]

def notify(text):
    try:
        host = re.search(r"host='([^']+)'", open(f'{H}/pipeline.py', encoding='utf-8').read()).group(1)
        code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
        r = run(['ssh', '-o', 'BatchMode=yes', host, 'python3', '-c', '"' + code + '"'], input=text)
        if r.returncode: print('通知失敗', r.stderr[-200:])
    except Exception as e: print('通知失敗', type(e).__name__)

def main():
    argv = sys.argv[1:]; base = SITE
    if '--base' in argv:
        i = argv.index('--base'); base = argv[i + 1].rstrip('/'); del argv[i:i + 2]
    pos = [a for a in argv if not a.startswith('--')]; day = pos[0] if pos else datetime.datetime.now(TZ).strftime('%F')
    fails, lines = [], []
    def add(ok, msg):
        lines.append(('PASS ' if ok else 'FAIL ') + msg)
        if not ok: fails.append(msg)

    sha, res = build_result()
    if not sha: add(False, '讀不到 origin/main')
    elif res is None: lines.append(f'WARN {sha[:8]} 尚無 Workers Builds 結果')
    else: add(res == 'success', f'Workers Build {sha[:8]}：{res}')

    f = run(['git', '-C', REPO, 'fetch', '-q', 'origin', 'main'])
    if f.returncode: add(False, 'git fetch 失敗：' + f.stderr[-150:])
    has = lambda p: run(['git', '-C', REPO, 'cat-file', '-e', f'origin/main:{p}']).returncode == 0
    for path, url in ((f'{day}.html', f'/{day}'), (f'deep/{day}.html', f'/deep/{day}'), (f'trend/{day}.html', f'/trend/{day}')):
        need = has(path) or (url == f'/{day}' and os.path.exists(f'{H}/state/{day}.video.json'))
        if not need: continue
        # 帶 UTM 查：與 FB 首則留言實際貼出的網址一致
        s = wait200(f'{base}{url}?utm_source=linkcheck')
        add(s == 200, f'{url} → {s}' + ('' if has(path) else '（repo 沒有此頁：建站或 push 失敗）'))
    g = status(f'{base}/.git/HEAD'); add(g != 200, f'/.git/HEAD → {g}（不得公開；.assetsignore 需含 .git）')

    print('\n'.join(lines))
    if fails:
        stamp = datetime.datetime.now(TZ).strftime('%F %T')
        os.makedirs(f'{H}/logs', exist_ok=True)
        with open(f'{H}/logs/alerts.log', 'a', encoding='utf-8') as a: a.write(f'{stamp} [ALERT] {day} 報告連結守門：{"；".join(fails)}\n')
        if '--notify' in argv: notify(f'⚠️ 報告連結守門 {day}：{len(fails)} 項 FAIL\n' + '\n'.join('• ' + m for m in fails[:6]))
    return 1 if fails else 0

if __name__ == '__main__': sys.exit(main())
