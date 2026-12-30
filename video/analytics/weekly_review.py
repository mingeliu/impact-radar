#!/usr/bin/env python3
"""週報（2026-12-27 起口徑＝只看兩欄：A 實際送出憑證／B 分層結果計數；舊的觀看數分組統計改為 --legacy 才輸出）。用法: weekly_review.py [天數=14] [--legacy]
（原）週檢討（2026-12-26）：把最新快照與 experiments.jsonl 合併，依 鉤子型／標題型／風格／時段／引擎 分組統計各平台平均表現，並給出『連續樣本不足或表現墊底』的淘汰建議（只是建議，不自動改產線）。用法: weekly_review.py [DAYS=14]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--legacy'}, pos=(0, 1), pos_re=[r'\d+'])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, csv, datetime, collections
A = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, A)
import two_column as TC
def two_col():
    days = int(next((a for a in sys.argv[1:] if a.isdigit()), 14)); cut = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    P = [r for r in csv.DictReader(open(f'{A}/posts.csv', encoding='utf-8')) if r['key'][:10] >= cut]
    B = [r for r in csv.DictReader(open(f'{A}/outcomes_daily.csv', encoding='utf-8'))] if os.path.exists(f'{A}/outcomes_daily.csv') else []
    B = [r for r in B if r['date'] >= cut]
    print(f'# 週報（近 {days} 天，口徑：只看 A 實際送出／B 分層結果）\n\n## A 欄：實際送出憑證（平台／時間／貼文ID／題材代號）\n')
    print('| 日期 | 題材代號 | 平台 | 類型 | 版式 | 旁白引擎 | FB首留 | 排程 | 實際送出 | 延遲(分) | 旁白殘碼 | 貼文ID |\n|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in sorted(P, key=lambda r: (r['key'], r['platform'], r['type'])):
        dly = (r.get('delay_min') or '—') + ('＊起跑後' if r.get('sched_basis') == 'job_start' and r.get('delay_min') else '') + (' ⚠' if TC.late(r) else '')
        print(f"| {r['key']} | {r['topic_code']} | {r['platform']} | {r['type']} | {r.get('layout') or '—'} | {r.get('voice_engine') or '—'} | {r.get('first_comment') or '—'} | {(r.get('scheduled') or '—')[:5]} | {r['actual_at'][:16].replace('T', ' ')} | {dly} | {r.get('code_noise') or '未檢查'} | {r['post_id'] or '（缺）'} |")
    miss = [r for r in P if not r['post_id'] or not r['actual_at']]
    topics = {r['topic_code'] for r in P if r['topic_code']}
    print(f"\n小計：{len(P)} 則送出；題材數 {len(topics)}（topic_code 去重）；缺貼文ID或時間 {len(miss)} 則\n")
    V = {r['key']: r for r in P}   # 版式與殘碼是「每支影片」的屬性
    lay = collections.Counter(r.get('layout') or '未記錄' for r in V.values())
    print('診斷（A 欄）')
    print('- 版式版本（支數）：' + ('、'.join(f'{k} {n}' for k, n in sorted(lay.items())) or '無'))
    bad = [r for r in V.values() if r.get('code_noise') not in ('clean', '未檢查', None, '')]
    unk = sum(r.get('code_noise') in ('未檢查', None, '') for r in V.values())
    print(f"- 旁白殘碼：命中 {len(bad)}／{len(V)} 支，未檢查 {unk} 支" + ''.join(f"\n  - {r['key']}（{r['code_noise']}）：{r.get('code_noise_hit', '')}" for r in sorted(bad, key=lambda r: r['key'])))
    timed = [r for r in P if r.get('delay_min')]; lt = [r for r in timed if TC.late(r)]
    print(f"- 排程 vs 實際：可比對 {len(timed)} 則，延遲 {len(lt)} 則（晨報 >{TC.LATE_MIN} 分、新趨勢起跑後 >{TC.LATE_MIN + 30} 分）；無法比對 {len(P) - len(timed)} 則（12-26 前或缺時間）"
          + ''.join(f"\n  - {r['key']} {r['platform']}/{r['type']}：{r['delay_min']} 分" for r in sorted(lt, key=lambda r: (r['key'], r['platform'], r['type']))) + '\n')
    PC = {r['key']: r['post_check'] for r in P if r.get('post_check')}   # 每支影片一個結果；沒帶欄位的舊平台列不可蓋掉
    chk = collections.Counter(PC.values())
    print('## 上架後檢視（抽幀／字幕／響度；紀錄 ~/work/analytics/post-check/）\n')
    print('- ' + ('、'.join(f'{k} {n} 支' for k, n in sorted(chk.items())) or '尚無紀錄'))
    for k, v in sorted(PC.items()):
        if v in ('FAIL', '未檢視'): print(f"  - {k}：{v}")
    print()
    print('## B 欄：分層結果計數（每日；「未量測」≠0）\n')
    print('| 日期 | 實質留言 | 實質私訊 | ETF 真人下載 | email 確認 | 購買 | 留言涵蓋 |\n|---|---|---|---|---|---|---|')
    for r in B: print(f"| {r['date']} | {r['comments_substantive']} | {r['dms_substantive']} | {r['etf_real_downloads']} | {r['email_confirmed']} | {r['purchases']} | {r['comments_scope']} |")
    tot = lambda c: (sum(int(r[c]) for r in B if r[c].isdigit()), sum(1 for r in B if not r[c].isdigit()))
    print('\n週合計（只加總有量測的天；括號＝未量測天數）：' + '；'.join((f'{n} {tot(c)[0]}（未量測 {tot(c)[1]} 天）' if tot(c)[0] or len(B) > tot(c)[1] else f'{n} 未量測') for n, c in (('實質留言', 'comments_substantive'), ('實質私訊', 'dms_substantive'), ('ETF真人下載', 'etf_real_downloads'), ('email確認', 'email_confirmed'), ('購買', 'purchases'))))
if '--legacy' not in sys.argv:
    two_col(); sys.exit(0)
import os, sys, json, glob, statistics as S, collections
A = os.path.dirname(os.path.abspath(__file__)); days = int(next((a for a in sys.argv[1:] if a.isdigit()), 14))
snaps = sorted(glob.glob(f'{A}/data/20*.json')); snap = json.load(open(snaps[-1])) if snaps else {'videos': {}}
E = {}
for l in open(f'{A}/experiments.jsonl'):
    if l.strip(): r = json.loads(l); E[r['key']] = r
def val(v, plat):
    p = v.get(plat) or {}
    return {'yt': p.get('views'), 'fb_reel': p.get('views'), 'ig_reel': p.get('views'), 'threads': p.get('views')}.get(plat)
rows = []
for k, v in snap['videos'].items():
    e = E.get(k); 
    if not e: continue
    rows.append(dict(e, yt=val(v, 'yt'), fb=val(v, 'fb_reel'), ig=val(v, 'ig_reel'), th=val(v, 'threads'), ig_share=((v.get('ig_reel') or {}).get('shares')), ig_saved=((v.get('ig_reel') or {}).get('saved')), fb_ret3=(((v.get('fb_reel') or {}).get('ret') or {}).get('3'))))
for r in rows: r['slot'] = (r['slot'] or '??')[:2] + 'h'
rows = [r for r in rows if r['date'] >= (__import__('datetime').date.today() - __import__('datetime').timedelta(days=days)).isoformat()]
print(f'# 週檢討（近 {days} 天，{len(rows)} 支；快照 {snaps[-1][-15:-5] if snaps else "無"}）\n')
def grp(field):
    g = collections.defaultdict(list)
    for r in rows: g[r[field]].append(r)
    print(f'## 依 {field}\n| {field} | n | YT 平均 | FB Reel 平均 | IG 平均 | Threads 平均 | FB 3s 留存 |\n|---|---|---|---|---|---|---|')
    m = lambda L, k: round(S.mean([x[k] for x in L if isinstance(x[k], (int, float))]), 1) if any(isinstance(x[k], (int, float)) for x in L) else '-'
    scores = {}
    for key, L in sorted(g.items(), key=lambda kv: str(kv[0])):
        print(f"| {key} | {len(L)} | {m(L,'yt')} | {m(L,'fb')} | {m(L,'ig')} | {m(L,'th')} | {m(L,'fb_ret3')} |"); scores[key] = (len(L), m(L, 'fb'))
    ok = {k: v for k, v in scores.items() if v[0] >= 3 and isinstance(v[1], float) and k not in (None, 'None', '??h')}
    if len(ok) >= 2:
        worst = min(ok, key=lambda k: ok[k][1]); best = max(ok, key=lambda k: ok[k][1])
        if worst != best: print(f"\n> 建議：{field}=`{worst}`（n={ok[worst][0]}，FB 平均 {ok[worst][1]}）連續落後 `{best}`（{ok[best][1]}）→ 下週減少或淘汰；樣本 <3 的組別不下結論。\n")
    print()
for f in ('hook_type', 'title_type', 'style', 'slot', 'voice', 'kind'): grp(f)
