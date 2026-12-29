#!/usr/bin/env python3
"""Cloudflare Workers Build 資產守門（2026-12-30 改寫）。只抓會讓建置失敗或外洩的真正風險，一般連動更新（多頁、大量小檔）不告警。
背景：本站由 Workers Builds 把整個 repo 當靜態資產上傳。2026-12-28 建置失敗的根因是 .git 未排除、pack 超過單檔 25 MiB；舊版的「單次新增 0.9MB」預算來自已推翻的假說，已移除。
檢查 --head 的整棵樹（不看單次增量）：
  1. .assetsignore 沒有排除 .git
  2. 任一資產單檔 ≥ 20 MiB（平台上限 25 MiB）
  3. 總量異常：≥ 18,000 檔（免費方案上限 20,000）或合計 ≥ 200 MiB（平台未列總量上限，此為自訂異常值）
用法: check_asset_budget.py [--repo DIR] [--head REF=HEAD] [--base REF] [--warn-only]（--base 僅為相容舊呼叫，不使用）
輸出: 'OK …' 或 'RISK …'；有風險 exit 1（--warn-only 恆 exit 0，供 hermes 建站推送只告警不擋）。環境變數 ALLOW_BIG_ASSETS=1 可明確放行。
只讀（git ls-tree／show），零副作用。"""
import sys, os, subprocess, fnmatch
MAX_FILE = 20 * 1024 * 1024
MAX_FILES = 18000
MAX_TOTAL = 200 * 1024 * 1024
GIT_RULES = {'.git', '/.git', '.git/', '/.git/', '**/.git'}
def _git(repo, *a): return subprocess.run(['git', '-C', repo, *a], capture_output=True, text=True)
def _ignored(path, patterns):
    parts = path.split('/')
    for p in patterns:
        p = p.strip('/')
        if fnmatch.fnmatchcase(path, p) or any(fnmatch.fnmatchcase('/'.join(parts[:i]), p) for i in range(1, len(parts))): return True
    return False
def main(argv):
    if any(a in ('-h', '--help', 'help') for a in argv): print(__doc__.strip()); return 0
    opt = {'--repo': os.getcwd(), '--base': '', '--head': 'HEAD'}; warn = False; i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--warn-only': warn = True; i += 1
        elif a in opt and i + 1 < len(argv): opt[a] = argv[i + 1]; i += 2
        else: print(f'未知參數 {a}\n{__doc__.strip()}', file=sys.stderr); return 2
    repo, head = opt['--repo'], opt['--head']
    r = _git(repo, 'ls-tree', '-r', '-l', '-z', '--full-tree', head)
    if r.returncode:   # 檢查本身壞掉也要顯形（呼叫端看到 RISK 就告警）
        print('RISK 資產檢查無法執行：git ls-tree 失敗：' + r.stderr.strip()[-200:]); return 0 if warn else 2
    ig = _git(repo, 'show', f'{head}:.assetsignore')
    pats = [l.strip() for l in ig.stdout.splitlines() if l.strip() and not l.startswith('#')] if ig.returncode == 0 else []
    items = []
    for rec in r.stdout.split('\0'):
        if not rec: continue
        meta, path = rec.split('\t', 1); size = meta.split()[3]
        if size != '-' and not _ignored(path, pats): items.append((int(size), path))
    total = sum(s for s, _ in items); biggest = max((s for s, _ in items), default=0); risks = []
    if not GIT_RULES & set(pats) or any(p.startswith('!') and '.git' in p[1:].split('/') for p in pats):
        risks.append('.assetsignore 沒有排除 .git（會公開 .git，pack 超過 25 MiB 時建置失敗）')
    big = sorted((x for x in items if x[0] >= MAX_FILE), reverse=True)
    if big: risks.append('單檔接近或超過 25 MiB：' + '、'.join(f'{p}({s:,})' for s, p in big[:5]))
    if len(items) >= MAX_FILES: risks.append(f'資產檔數異常 {len(items):,}（上限 20,000）')
    if total >= MAX_TOTAL: risks.append(f'資產總量異常 {total:,} bytes（警戒 {MAX_TOTAL:,}）')
    desc = f'資產 {len(items):,} 檔，合計 {total:,} bytes，最大單檔 {biggest:,}'
    if not risks: print('OK', desc); return 0
    print('RISK', '；'.join(risks) + f'（{desc}）')
    if os.environ.get('ALLOW_BIG_ASSETS') == '1': print('（ALLOW_BIG_ASSETS=1：明確放行，風險自負）', file=sys.stderr); return 0
    return 0 if warn else 1
if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
