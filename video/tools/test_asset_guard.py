#!/usr/bin/env python3
"""check_asset_budget.py 與 site_push 告警行為測試。全在暫存目錄的本機 repo，不連網、不發訊息。"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); CHK = f'{HERE}/check_asset_budget.py'
SITE = os.path.abspath(f'{HERE}/../hermes/vault-scripts')
T = tempfile.mkdtemp(prefix='asset-guard-'); os.environ['HOME'] = T; os.environ.pop('ALLOW_BIG_ASSETS', None)
def sh(*a, cwd): return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout
def put(rel, data, repo):
    p = f'{repo}/{rel}'; os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f: f.write(data)
def commit(repo):
    sh('git', 'add', '-A', cwd=repo); sh('git', 'commit', '-qm', 'x', '--allow-empty', cwd=repo)
remote, repo = f'{T}/remote.git', f'{T}/site'
sh('git', 'init', '-q', '--bare', '-b', 'main', remote, cwd=T); sh('git', 'clone', '-q', remote, repo, cwd=T)
for k, v in (('user.email', 'test@example.invalid'), ('user.name', 'test'), ('core.hooksPath', '/dev/null')): sh('git', 'config', k, v, cwd=repo)
sh('git', 'checkout', '-qb', 'main', cwd=repo)
put('.assetsignore', b'worker.js\n.git\n', repo); put('index.html', b'a', repo); commit(repo); sh('git', 'push', '-q', 'origin', 'main', cwd=repo)
def check(*extra, env=None):
    r = subprocess.run([sys.executable, CHK, '--repo', repo, *extra], capture_output=True, text=True, env={**os.environ, **(env or {})})
    return r.returncode, r.stdout.strip()
os.makedirs(f'{T}/mod'); sys.path.insert(0, f'{T}/mod')
for f in ('site_push.py', 'cli_guard.py'): shutil.copy(f'{SITE}/{f}', f'{T}/mod/{f}')
shutil.copy(CHK, f'{T}/mod/check_asset_budget.py')
import site_push
SENT = []; site_push._alert = SENT.append
def push():
    SENT.clear(); ok, msg = site_push.safe_push(repo, 'main', 'test'); assert ok, msg; return list(SENT)
def case(name, risk, word=''):
    commit(repo); code, out = check(); sent = push()
    if risk:
        assert code == 1 and out.startswith('RISK') and word in out, (name, code, out)
        assert len(sent) == 1 and word in sent[0], (name, sent)
        assert check('--warn-only')[0] == 0
    else:
        assert code == 0 and out.startswith('OK') and sent == [], (name, code, out, sent)
    print('OK', name, '→', '告警' if risk else '不告警', '|', out[:110])
# 1. 一般更新：比照 12-30（218 檔、約 2.3MB）
for i in range(218): put(f'tag/p{i}.html', os.urandom(10500), repo)
case('一般連動更新 218 檔 2.3MB', False)
# 2. .git 未排除
put('.assetsignore', b'worker.js\n', repo); case('.assetsignore 拿掉 .git', True, '.git')
os.remove(f'{repo}/.assetsignore'); case('.assetsignore 整個不見', True, '.git')
put('.assetsignore', b'.git\n!.git\n', repo); case('!.git 反向納入', True, '.git')
put('.assetsignore', b'worker.js\n.git\nprivate\n', repo); case('還原排除', False)
# 3. 單檔
put('ok.bin', b'\0' * (20 * 1024 * 1024 - 1), repo); case('單檔 20MiB 少 1 byte', False)
put('big.bin', b'\0' * (26 * 1024 * 1024), repo); case('單檔 26MiB', True, 'big.bin')
assert check(env={'ALLOW_BIG_ASSETS': '1'})[0] == 0
case('大檔之後的一般推送仍提醒（看整棵樹）', True, 'big.bin')
os.remove(f'{repo}/big.bin'); os.remove(f'{repo}/ok.bin')
put('private/big.bin', b'\0' * (26 * 1024 * 1024), repo); case('.assetsignore 排除目錄內的大檔', False)
# 4. 總量
for i in range(18000): put(f'many/{i}', b'', repo)
case('檔數 18,000 以上', True, '檔數')
shutil.rmtree(f'{repo}/many')
for i in range(11): put(f'bulk/{i}.bin', bytes([i]) * (19 * 1024 * 1024), repo)
case('合計超過 200MiB', True, '總量')
# 5. 檢查本身失敗要顯形
code, out = check('--head', 'nope'); assert code == 2 and out.startswith('RISK'), (code, out)
code, out = check('--head', 'nope', '--warn-only'); assert code == 0 and out.startswith('RISK'), (code, out)
print('OK 檢查失敗 → RISK')
shutil.rmtree(T)
print('ALL OK')
