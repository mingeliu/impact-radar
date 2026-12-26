#!/usr/bin/env python3
"""Cloudflare Workers Build 單次部署新增資產守門（2026-12-27）。
背景：本站由 Workers Builds 從 GitHub 整個 repo 部署成靜態資產；2026-12-26 單一 commit 新增 ≥1.02MB 圖檔（1.02／1.19／1.20／1.55MB 四種組合）時建置約 21 秒內一律失敗（≤0.91MB 皆成功），
失敗期間線上停在舊版，且下一次部署的差異只會更大（根因未確認；2026-12-27 查證顯示單次新增量並非失敗條件，本上限僅為保守經驗值，見 docs/CLI-GUARD-AND-VERIFY.md §4）。本工具在推送前計算「base..head 新增＋修改檔案」的新版大小總和，超過預算就報錯。
用法: check_asset_budget.py [--repo DIR] [--base REF=origin/main] [--head REF=HEAD] [--limit BYTES=900000] [--warn-only]
輸出: 'OK …' 或 'OVER …'（含前 5 大貢獻檔）；超限 exit 1（--warn-only 恆 exit 0，供 hermes 每日建站推送只告警不擋）。環境變數 ALLOW_BIG_ASSETS=1 可明確放行（會印出警語）。
只讀（git diff／cat-file），零副作用。"""
import sys, os, subprocess
def _git(repo, *a): return subprocess.run(['git', '-C', repo, *a], capture_output=True, text=True)
def main(argv):
    if any(a in ('-h', '--help', 'help') for a in argv): print(__doc__.strip()); return 0
    opt = {'--repo': os.getcwd(), '--base': 'origin/main', '--head': 'HEAD', '--limit': '900000'}; warn = False; i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--warn-only': warn = True; i += 1
        elif a in opt and i + 1 < len(argv): opt[a] = argv[i + 1]; i += 2
        else: print(f'未知參數 {a}\n{__doc__.strip()}', file=sys.stderr); return 2
    repo, base, head, limit = opt['--repo'], opt['--base'], opt['--head'], int(opt['--limit'])
    if _git(repo, 'rev-parse', '--verify', '-q', base).returncode: print(f'找不到 base {base}（不檢查）', file=sys.stderr); return 0
    r = _git(repo, 'diff', '--raw', '-z', '--no-renames', '--diff-filter=AM', base, head)
    if r.returncode: print('git diff 失敗：' + r.stderr[-200:], file=sys.stderr); return 0 if warn else 2
    parts = r.stdout.split('\0'); items = []
    for k in range(0, len(parts) - 1, 2):
        meta, path = parts[k], parts[k + 1]; new = meta.split()[3]
        sz = _git(repo, 'cat-file', '-s', new).stdout.strip(); items.append((int(sz or 0), path))
    ign = set()
    try: ign = {l.strip() for l in _git(repo, 'show', f'{head}:.assetsignore').stdout.splitlines() if l.strip() and not l.startswith('#')}
    except Exception: pass
    items = [(s, p) for s, p in items if p not in ign]; total = sum(s for s, _ in items); top = sorted(items, reverse=True)[:5]
    desc = f'新增／修改 {len(items)} 檔，合計 {total:,} bytes（預算 {limit:,}）'
    if total <= limit: print('OK', desc); return 0
    print('OVER', desc + '；前 5 大：' + '、'.join(f'{p}({s:,})' for s, p in top))
    print('→ 超過 Workers Build 單次新增資產預算：請縮小（圖片壓成 JPG／縮尺寸）或拆成多次推送（每次 <0.9MB，並確認前一次建置成功再推下一次）。', file=sys.stderr)
    if os.environ.get('ALLOW_BIG_ASSETS') == '1': print('（ALLOW_BIG_ASSETS=1：明確放行，風險自負）', file=sys.stderr); return 0
    return 0 if warn else 1
if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
