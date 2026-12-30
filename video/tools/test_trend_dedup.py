#!/usr/bin/env python3
"""新趨勢近 7 天同題去重的行為測試（暫存 HOME＋stub，不連網、不發文）：python3 -I video/tools/test_trend_dedup.py"""
import contextlib, importlib.util, io, json, os, shutil, subprocess, sys, tempfile, time, types
from datetime import datetime, timedelta
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = tempfile.mkdtemp(); os.environ['HOME'] = HOME
ARC = f'{HOME}/my_knowledge_vault/new_trend_analysis'; POOL = f'{HOME}/.hermes/trending_topics.json'
TODAY = datetime.now().strftime('%Y-%m-%d')
def day(n): return (datetime.now() - timedelta(days=n)).strftime('%Y-%m-%d')
def gh(name): return dict(source='GitHub Trending', name=name, desc='', url=f'https://github.com/{name}', stars=9)
def raw(n, fname, name, url, body='內' * 2000, age=0):
    os.makedirs(f'{ARC}/{day(n)}', exist_ok=True); p = f'{ARC}/{day(n)}/{fname}'
    open(p, 'w', encoding='utf-8').write(f'# 主題：{name}\n# 來源：x\n# URL：{url}\n# 分析時間：x\n\n{body}')
    os.utime(p, (time.time() - age,) * 2); return p
def repo(n, name, **kw): return raw(n, f'01_raw_{name.replace("/", "_")}.txt', name, f'https://github.com/{name}', **kw)

sys.modules['trend_gate'] = types.SimpleNamespace(off=lambda f: False, shadow_log=lambda *a, **k: None,
    rank=lambda ts: [(dict(total=1, tw=0, hook=0, heat=0, passed=True), t) for t in ts])   # 依 pool 順序排名
sys.modules['tw_trend_sources'] = types.SimpleNamespace(enabled=lambda: False)
spec = importlib.util.spec_from_file_location('ntc', f'{ROOT}/hermes/hermes-scripts/new_trend_collector.py')   # cron 實際執行的那份
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
M.gh_api = lambda *a, **k: {'items': []}; M.hn_top = lambda: []; M.arxiv_cs = lambda: []
spawned = []
subprocess.Popen = lambda cmd, **k: spawned.append(cmd[3])
subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=1, stdout='', stderr='')

def reset(): shutil.rmtree(ARC, ignore_errors=True); shutil.rmtree(f'{HOME}/.hermes', ignore_errors=True); spawned.clear()
def run(cands):
    M.gh_trending_top15 = lambda: [dict(c) for c in cands]; spawned.clear()
    out = io.StringIO()
    with contextlib.redirect_stdout(out): M.collect()
    return (spawned[0] if spawned else None), out.getvalue()

n_ok = 0
def check(cond, msg):
    global n_ok
    assert cond, msg
    n_ok += 1; print('OK', msg)
try:
    for n in (1, 2, 7):
        reset(); repo(n, 'QwenLM/qwen-code')
        pick, log = run([gh('QwenLM/qwen-code'), gh('a/next')])
        check(pick == 'a/next' and '[去重] 剔除 QwenLM/qwen-code' in log, f'{n} 天前已發 → 剔除、補位下一候選')
    reset(); repo(8, 'QwenLM/qwen-code')
    check(run([gh('QwenLM/qwen-code'), gh('a/next')])[0] == 'QwenLM/qwen-code', '8 天前已發 → 可再選')

    reset(); repo(2, 'zai-org/GLM-4.5')
    hn = dict(source='Hacker News', name='GLM-4.5 is out', desc='', url='https://github.com/ZAI-org/glm-4.5/')
    check(run([hn, gh('a/next')])[0] == 'a/next', '同 repo 換標題／大小寫／來源 → 剔除')
    reset(); raw(3, '01_raw_s.txt', 'Show HN: Sentinel – OSS', 'https://narioinc.github.io/sentinel-v2/')
    s = dict(source='Hacker News', name='Show HN: Sentinel – OSS', desc='', url='https://narioinc.github.io/sentinel-v2')
    check(run([s, gh('a/next')])[0] == 'a/next', '非 GitHub 同網址 → 剔除')
    reset(); raw(1, '01_raw_p.txt', 'Paper A title here', 'https://arxiv.org/list/cs.AI/recent')
    p = dict(source='arXiv cs.AI', name='Paper B title here', desc='', url='https://arxiv.org/list/cs.AI/recent')
    check(run([p])[0] == 'Paper B title here', 'arXiv 共用清單頁網址不誤擋')

    reset(); repo(1, 'a/b', body='O2 無回應' + '內' * 2000); repo(2, 'c/d', body='短')
    check(run([gh('a/b')])[0] == 'a/b', 'fallback 稿不算已發')
    shutil.rmtree(f'{HOME}/.hermes')
    check(run([gh('c/d')])[0] == 'c/d', '過短稿不算已發')

    reset(); repo(1, 'win/shadowed', age=3600); raw(1, '01_raw_dram.txt', '記憶體注入題', 'https://example.com/dram')
    check(run([gh('win/shadowed')])[0] == 'win/shadowed', '被注入檔取代、沒上線的自動稿不算已發')

    reset(); repo(1, 'a/b')
    pick, log = run([gh('a/b')])
    check(pick is None and '沒有可選主題' in log and json.load(open(POOL))['updated'] == TODAY, '無候選 → 不崩潰、不啟動分析、有 log')
    check(not os.path.exists(f'{ARC}/{TODAY}'), '無候選 → 當日目錄不產新稿')
    reset(); check(run([])[0] is None, '來源全空、無歷史 → 不崩潰')

    # 注入題：昨天／今天同題已存在，收集器也不得改動當日注入檔，發佈器仍選到它
    reset(); raw(1, '01_raw_dram.txt', '記憶體題', 'https://example.com/dram')
    inj = raw(0, '01_raw_dram.txt', '記憶體題', 'https://example.com/dram', body='內' * 3000); before = open(inj, 'rb').read()
    run([gh('a/next')])
    sp = importlib.util.spec_from_file_location('pub', f'{ROOT}/hermes/vault-scripts/new_trend_publisher.py')
    P = importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
    check(open(inj, 'rb').read() == before and P.find_latest_analysis() == inj, '注入題不被擋：檔案未動、發佈器照選')

    # 模擬本次事故：pool 把舊題擠掉後又當新題收回來
    reset(); repo(2, 'QwenLM/qwen-code')
    check(run([gh('QwenLM/qwen-code')] + [gh(f'x/{i}') for i in range(25)])[0] == 'x/0', 'pool 沒有 analyzed 標記仍由歷史檔擋下')
    # 開關與乾跑
    reset(); seen = []
    sys.modules['trend_gate'].off = lambda f: f == 'gate_pick'
    sys.modules['trend_gate'].shadow_log = lambda *a, **k: seen.append(a[1])
    pick, log = run([gh('a/b')])
    check(pick == 'a/b' and '隨機挑選' in log and seen == ['a/b'], '排序選題關閉 → 隨機挑、仍寫影子紀錄')
    reset(); M.DRY = True; pick, log = run([gh('a/b')]); M.DRY = False
    check(pick is None and not os.path.exists(POOL) and '[dry-run]' in log, '--dry-run 不寫 pool、不啟動分析')
    print(f'全部通過（{n_ok} 項）')
finally:
    shutil.rmtree(HOME, ignore_errors=True)
