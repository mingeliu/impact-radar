#!/usr/bin/env python3
"""repo → hermes 部署（video/hermes/ 鏡像 → hermes 實機）。用法：
  hermes_deploy.py check  [--notify]   唯讀：逐檔列出狀態（同步／repo領先可部署／hermes漂移／無基準），有需處理者 exit 1
  hermes_deploy.py apply  [--only 子目錄/檔名 ...]   先 check；只部署「repo 領先且 hermes 無漂移」的檔案；備份→上傳暫存→編譯＋--help 驗證→換上；任一步失敗即還原
  hermes_deploy.py init                 為「hermes 內容 == repo 鏡像還原後」的檔案寫入基準（pull 之後用）
  hermes_deploy.py rollback [時間戳]     從備份還原一次 apply（預設最新）
規則：漂移（hermes 現況 ≠ 上次基準）一律不覆寫，只報告；不新建 hermes 上不存在的檔；apply 不自動排程，只有 check 排程。
測試用：HSYNC_REMOTE_BASE 指向 hermes 上的沙盒目錄（預設 ~）。主機取自 ~/work/impact-radar-video/pipeline.py。"""
import hashlib, importlib.util, os, re, subprocess, sys, time
_sp = importlib.util.spec_from_file_location('cli_guard', os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags=('--notify',), value_flags=('--only',), pos=(0, 4))
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..')); MIR = os.path.join(REPO, 'video', 'hermes')
BASE = os.environ.get('HSYNC_REMOTE_BASE', '~')
MAP = {'vault-scripts': 'my_knowledge_vault/scripts', 'video_publish': 'video_publish', 'hermes-scripts': '.hermes/scripts',
       'fb-publishing': 'my_knowledge_vault/global_impact_radar/library/analysis/harnesses/fb-publishing/harness/scripts'}
STATE = BASE + '/.hermes/deploy_state'; BACKUP = BASE + '/.hermes/deploy_backup'
def host():
    m = re.search(r"host='([^')]+)'", open(os.path.expanduser('~/work/impact-radar-video/pipeline.py')).read()); return m.group(1)
H = None
def ssh(cmd, inp=None):
    global H; H = H or host()
    return subprocess.run(['ssh', '-o', 'BatchMode=yes', H, cmd], input=inp, capture_output=True, timeout=120)
def unsan(b): return b.replace(b'HERMES_USER', b'minge_hermes')
def sha(b): return hashlib.sha256(b).hexdigest()
def rpath(sub, f): return f'{BASE}/{MAP[sub]}/{f}'
def spath(sub, f): return f'{STATE}/{sub}__{f}.sha'
def items():
    for sub in sorted(MAP):
        d = os.path.join(MIR, sub)
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.endswith('.py'): yield sub, f
SNAP = None
def snapshot(refresh=False):
    """一次 ssh 取回所有檔案的 sha256 與基準（hermes 慢，逐檔 ssh 會超時）"""
    global SNAP
    if SNAP is not None and not refresh: return SNAP
    lines = []
    for sub, f in items():
        lines.append(f'echo "F {sub} {f} $(sha256sum {rpath(sub, f)} 2>/dev/null | cut -d" " -f1) $(cat {spath(sub, f)} 2>/dev/null)"')
    out = ssh('; '.join(lines)).stdout.decode().splitlines(); SNAP = {}
    for l in out:
        p = l.split()
        if p and p[0] == 'F': SNAP[(p[1], p[2])] = (p[3] if len(p) > 3 else '', p[4] if len(p) > 4 else '')
    return SNAP
def status(sub, f):
    want = unsan(open(os.path.join(MIR, sub, f), 'rb').read())
    cs, b = snapshot().get((sub, f), ('', ''))
    # 檔不存在時 sha256sum 無輸出，欄位會位移：基準 64 hex 才算 sha
    if len(cs) != 64: cs, b = '', ''
    if not cs: return 'MISSING', want, None, None
    if len(b) != 64: b = ''
    if cs == sha(want): return 'SYNC', want, cs, b
    if not b: return 'NOBASE', want, cs, b
    if cs != b: return 'DRIFT', want, cs, b
    return 'AHEAD', want, cs, b
def notify(msg):
    code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
    ssh(f"python3 -c \"{code}\"", inp=msg.encode())
NOTE = {'SYNC': '一致', 'AHEAD': 'repo 領先，可部署', 'DRIFT': 'hermes 有漂移（現況≠上次基準），不覆寫；先 hermes_sync.sh pull 確認後再處理',
        'NOBASE': '內容不同且無基準，無法判斷誰領先，不覆寫；人工確認後 pull 或 init', 'MISSING': 'hermes 無此檔，不新建'}
def cmd_check(notify_on=False, quiet=False):
    bad = []; res = {}
    for sub, f in items():
        s = status(sub, f)[0]; res[(sub, f)] = s
        if not quiet or s != 'SYNC': print(f'{s:7s} {sub}/{f}  {NOTE[s]}' if s != 'SYNC' else f'{s:7s} {sub}/{f}')
        if s != 'SYNC': bad.append(f'{s} {sub}/{f}')
    if bad and notify_on: notify('hermes 部署鏡像檢查：' + '；'.join(bad[:8]) + (f' …共{len(bad)}' if len(bad) > 8 else ''))
    return res, bad
def cmd_init():
    n = 0
    for sub, f in items():
        s, want, cur, b = status(sub, f)
        if s in ('SYNC', 'AHEAD') and s == 'SYNC':
            ssh(f'mkdir -p {STATE} && cat > {spath(sub, f)}', inp=cur.encode()); n += 1
        else: print(f'略過 {s} {sub}/{f}')
    print(f'基準已寫入 {n} 檔')
def cmd_apply(only):
    res, bad = cmd_check(quiet=False)
    ts = time.strftime('%Y%m%d-%H%M%S'); done = []; fail = []
    for (sub, f), s in res.items():
        if s != 'AHEAD' or (only and f'{sub}/{f}' not in only): continue
        _, want, cur, _b = status(sub, f)
        ssh(f'mkdir -p {STATE}'); rp = rpath(sub, f); bk = f'{BACKUP}/{ts}/{sub}'
        step = '備份'; ok = ssh(f'mkdir -p {bk} && cp -p {rp} {bk}/{f}').returncode == 0
        if ok: step = '上傳暫存'; ok = ssh(f'cat > {rp}.new.{ts}', inp=want).returncode == 0
        if ok:  # 驗證暫存檔：可編譯、--help 零副作用（守門）exit 0
            step = '驗證'
            v = ssh(f'cd {BASE}/{MAP[sub]} && python3 -m py_compile {rp}.new.{ts} && python3 -I {rp}.new.{ts} --help >/dev/null 2>&1 && echo VERIFY_OK || echo VERIFY_FAIL')
            ok = v.stdout.decode().strip().endswith('VERIFY_OK')
            if not ok: print('  驗證輸出:', v.stdout.decode().strip()[-200:], v.stderr.decode().strip()[-200:])
            ssh(f'rm -f {rp}.new.{ts}c; rm -rf {BASE}/{MAP[sub]}/__pycache__/{f}.new*')
        if ok: step = '換上'; ok = ssh(f'chmod --reference {rp} {rp}.new.{ts} && mv {rp}.new.{ts} {rp}').returncode == 0
        if ok:
            back = ssh(f'cat {rp}').stdout
            ok = back == want
        if ok:
            ssh(f'cat > {spath(sub, f)}', inp=sha(want).encode()); done.append(f'{sub}/{f}'); print(f'已部署 {sub}/{f}')
        else:
            ssh(f'[ -f {bk}/{f} ] && cp -p {bk}/{f} {rp}; rm -f {rp}.new.{ts}'); fail.append(f'{sub}/{f}'); print(f'失敗已還原 {sub}/{f}（卡在：{step}）')
    print(f'部署 {len(done)}、失敗 {len(fail)}；備份 {BACKUP}/{ts}' if done or fail else '無可部署項目')
    return 1 if fail else 0
def cmd_rollback(ts):
    if not ts: ts = ssh(f'ls {BACKUP} | sort | tail -1').stdout.decode().strip()
    if not ts: print('無備份'); return 1
    for sub in MAP:
        r = ssh(f'ls {BACKUP}/{ts}/{sub} 2>/dev/null').stdout.decode().split()
        for f in r:
            ssh(f'cp -p {BACKUP}/{ts}/{sub}/{f} {rpath(sub, f)}'); ssh(f'rm -f {spath(sub, f)}'); print(f'已還原 {sub}/{f}（基準已清除，需 init／pull）')
    return 0
if __name__ == '__main__':
    a = sys.argv[1:]; c = a[0] if a else ''
    only = []
    if '--only' in a: only = [a[a.index('--only') + 1]]; 
    if c == 'check': r, bad = cmd_check('--notify' in a); sys.exit(1 if bad else 0)
    elif c == 'apply': sys.exit(cmd_apply(only))
    elif c == 'init': cmd_init()
    elif c == 'rollback': sys.exit(cmd_rollback(a[1] if len(a) > 1 else ''))
    else: print(__doc__, file=sys.stderr); sys.exit(2)
