#!/usr/bin/env python3
"""--posts-only（查核單元結束後跑）要寫 threads_posts.csv、clicks_long.csv 並重算 B 欄下載數；讀不到時保留舊檔並以非 0 結束。全用替身，不連網。"""
import csv, io, json, os, sys, tempfile, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect as C
tmp = tempfile.mkdtemp(); C.A = C.TC.A = tmp
tokdir = tempfile.mkdtemp(); open(f'{tokdir}/.threads_token', 'w').write('x'); os.environ['HOME'] = tokdir
C.keys = lambda: {}; C.yt_metrics = lambda K: {}; C.threads = lambda K: {}; C.posts_table = lambda *a: 0
def fake(url, timeout=30):
    u = getattr(url, 'full_url', url)
    if 'me/threads' in u: d = {'data': [dict(id='1', timestamp='2026-12-30T06:11:10+0000', text='問？', media_type='TEXT_POST', permalink='p')]}
    else: d = {'data': [{'name': 'views', 'values': [{'value': 7}]}]}
    return io.StringIO(json.dumps(d))
C.urllib.request.urlopen = fake
C.clicks = lambda: [dict(d='2026-12-30', ev='xlsx', ch='fb', bot=0, n=2)]
open(f'{tmp}/.click_token', 'w').write('x')
C.TC.write_B({'date': '2026-12-30', 'etf_real_downloads': 0})
sys.argv = ['collect.py', '--posts-only', '--no-fbig', '--no-wiki']
bad = 0
def ok(c, name):
    global bad
    bad += not c; print('PASS' if c else 'FAIL', name)
rd = lambda f: list(csv.DictReader(open(f'{tmp}/{f}', encoding='utf-8')))
C.posts_only()
ok(rd('threads_posts.csv')[0]['at'] == '2026-12-30T14:11:10+08:00', '寫入 threads_posts.csv（台北時間）')
ok(rd('clicks_long.csv')[0]['n'] == '2', '寫入 clicks_long.csv')
ok(rd('outcomes_daily.csv')[0]['etf_real_downloads'] == '2', 'B 欄下載數重算')
C.clicks = lambda: []
try: C.posts_only(); ok(False, '讀不到點擊要非 0 結束')
except SystemExit as e: ok('clicks_long' in str(e.code), '讀不到點擊要非 0 結束')
ok(rd('clicks_long.csv')[0]['n'] == '2', '舊點擊檔保留')
print('失敗', bad); sys.exit(1 if bad else 0)
