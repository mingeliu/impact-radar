#!/usr/bin/env python3
"""python3 -I video/tools/test_attribution.py — 導流連結題材參數、首則留言欄、下載口徑重算（不連網、不發布）。"""
import csv, importlib.util, os, sys, tempfile, types, urllib.parse, ast
V = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
def load(name, path):
    sp = importlib.util.spec_from_file_location(name, f'{V}/{path}'); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
ok = 0
def check(c, msg):
    global ok
    assert c, msg
    ok += 1
P = load('platform_copy', 'social-publish/platform_copy.py'); P._LIVE['ok'] = True
def q(text):
    u = next(w for w in text.split() if '/etf-calendar/go/' in w); u = u[u.index('https://'):]
    return urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
base = dict(title='t #Shorts', description='摘要\n受益股：甲、乙\n完整報告', link='https://x/2026-12-30', lines=['結論。'], event_title='事件 標題')
for key, meta, want in (('2026-12-30-e2', dict(base, event_no=2), 'M1230-E2'), ('2026-12-30', base, 'M1230-E1'), ('2026-12-30-trend', dict(base, topic='a/b'), 'T1230')):
    for name, text in (('yt', P.yt(meta, key)['description']), ('ig', P.ig(meta, key)['caption']), ('threads', P.threads(meta, key)['text']), ('fb_comment', P.fb_comment(meta, key))):
        d = q(text); check(d.get('topic') == [want] and d.get('utm_source') == ['fb' if name == 'fb_comment' else name], (key, name, d))
long_meta = dict(base, description='長' * 600 + '\n受益股：甲\n完整報告')
check(len(P.threads(long_meta, '2026-12-30')['text']) <= 500 and 'topic=M1230-E1' in P.threads(long_meta, '2026-12-30')['text'], 'threads 超長時參數被截')
check('topic=' not in P.landing('yt', 'longform'), '無題材不帶參數')

# first_comment 欄（只取 collect.py 的函式，不載入整支）
src = open(f'{V}/analytics/collect.py', encoding='utf-8').read(); ns = {}
exec('\n'.join(ast.get_source_segment(src, n) for n in ast.parse(src).body if (isinstance(n, ast.FunctionDef) and n.name == 'mark_first_comment') or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'FC_SINCE')), ns)
rows = ns['mark_first_comment']([dict(platform=p, key=k, first_comment=v) for p, k, v in (('yt', '2026-12-30', ''), ('fb', '2026-12-25', '0'), ('fb', '2026-12-26', '0'), ('fb', '2026-12-30', '1'), ('fb', '2026-12-30', '—'))])
check([r['first_comment'] for r in rows] == ['不適用', '未上線', '0', '1', '—'], rows)

T = load('two_column', 'analytics/two_column.py'); T.A = tempfile.mkdtemp()
with open(f'{T.A}/clicks_long.csv', 'w') as f: f.write('date,event,channel,bot,n,topic\n2026-12-26,xlsx,site,0,2,M1226\n2026-12-26,xlsx,test,0,1,\n2026-12-26,csv,fb,0,5,\n2026-12-26,xlsx,direct,1,9,\n')
for d, v in (('2026-12-25', '7'), ('2026-12-26', '3'), ('2026-12-27', T.UNM)): T.write_B(dict(date=d, etf_real_downloads=v))
T.refresh_downloads()
got = {r['date']: r['etf_real_downloads'] for r in csv.DictReader(open(f'{T.A}/outcomes_daily.csv'))}
check(got == {'2026-12-25': '7', '2026-12-26': '2', '2026-12-27': T.UNM}, got)
print(f'OK {ok} 項')
