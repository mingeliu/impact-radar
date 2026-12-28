#!/usr/bin/env python3
"""版式 A/B 留存對照（2026-12-27）：晨報 A 版（redesign:RA）對看板版 B（redesign:RG），只讀 data/ 快照與影片 marker。
用法: ab_review.py [起日=2026-12-28] [迄日=2027-01-03]　→ 印出 markdown。
規則：每支取「發布後第 6 天」的快照（沒有就取最新）；B 與 A 任一邊少於 3 支就不下結論。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(0, 2), pos_re=[r'\d{4}-\d{2}-\d{2}', r'\d{4}-\d{2}-\d{2}'])
import os, sys, json, glob, datetime, statistics

A_DIR = os.path.dirname(os.path.abspath(__file__))
PROD = os.path.expanduser('~/work/impact-radar-video')
sys.path.insert(0, A_DIR)
import two_column as TC

MIN_N = 3
MARGIN = 0.10   # 中位數相差超過 10% 才說哪邊較好
METRICS = [('fb_watch', 'FB 平均觀看比例'), ('fb_ret3', 'FB 3 秒留存'), ('fb_ret10', 'FB 10 秒留存'), ('ig_watch', 'IG 平均觀看比例'),
           ('fb_views', 'FB 觀看'), ('ig_views', 'IG 觀看'), ('yt_views', 'YT 觀看')]
RETENTION = {'fb_watch', 'fb_ret3', 'fb_ret10', 'ig_watch'}


def metrics(video):
    fb = video.get('fb_reel') or {}
    ig = video.get('ig_reel') or {}
    yt = video.get('yt') or {}
    length = fb.get('length') or yt.get('dur')
    ret = fb.get('ret') or {}
    ratio = lambda ms: round(ms / 1000 / length, 3) if ms and length else None
    return {'fb_watch': ratio(fb.get('post_video_avg_time_watched')), 'fb_ret3': ret.get('3'), 'fb_ret10': ret.get('10'),
            'ig_watch': ratio(ig.get('ig_reels_avg_watch_time')), 'fb_views': fb.get('views'), 'ig_views': ig.get('views'), 'yt_views': yt.get('views')}


def snapshot_for(key):
    want = datetime.date.fromisoformat(key[:10]) + datetime.timedelta(days=6)
    found = []
    for path in glob.glob(f'{A_DIR}/data/20*.json'):
        day = datetime.date.fromisoformat(os.path.basename(path)[:-5])
        video = json.load(open(path, encoding='utf-8')).get('videos', {}).get(key)
        if video:
            found.append((day, video))
    if not found:
        return None, None
    later = sorted(x for x in found if x[0] >= want)
    day, video = later[0] if later else max(found, key=lambda x: x[0])
    return day, video


def collect(start, end, markers=None):
    rows = []
    for path in sorted(glob.glob(f'{markers or PROD}/state/20*.video.json')):
        key = os.path.basename(path)[:-len('.video.json')]
        if not (start <= key[:10] <= end) or key.endswith('-trend'):
            continue
        layout = TC.layout_of(json.load(open(path, encoding='utf-8')))
        arm = TC.layout_arm(json.load(open(path, encoding='utf-8')))
        if not arm:
            continue
        day, video = snapshot_for(key)
        rows.append(dict(key=key, arm=arm, layout=layout, snapshot=str(day or '—'), m=metrics(video) if video else {}))
    return rows


def report(rows, start, end):
    out = [f'# 版式 A/B 留存對照（{start} ～ {end}）', '',
           f"樣本：A（redesign:RA）{sum(r['arm'] == 'A' for r in rows)} 支，B（redesign:RG）{sum(r['arm'] == 'B' for r in rows)} 支，退回A（不列入兩組中位數）{sum(r['arm'] == '退回A' for r in rows)} 支。", '',
           '| key | 版式 | 快照 | ' + ' | '.join(name for _, name in METRICS) + ' |', '|' + '---|' * (3 + len(METRICS))]
    fmt = lambda v: '—' if v is None else f'{v:g}'
    for r in rows:
        out.append(f"| {r['key']} | {r['arm']} | {r['snapshot']} | " + ' | '.join(fmt(r['m'].get(k)) for k, _ in METRICS) + ' |')
    out += ['', '| 指標 | A 中位數（n） | B 中位數（n） | 判讀 |', '|---|---|---|---|']
    verdicts = []
    for k, name in METRICS:
        a = [r['m'][k] for r in rows if r['arm'] == 'A' and r['m'].get(k) is not None]
        b = [r['m'][k] for r in rows if r['arm'] == 'B' and r['m'].get(k) is not None]
        ma = statistics.median(a) if a else None
        mb = statistics.median(b) if b else None
        if len(a) < MIN_N or len(b) < MIN_N:
            verdict = f'樣本不足（各需 ≥{MIN_N}），不下結論'
        elif not ma or abs(mb - ma) / ma <= MARGIN:
            verdict = '差距在 10% 內，看不出差異'
        else:
            verdict = 'B 較高' if mb > ma else 'A 較高'
        if k in RETENTION:
            verdicts.append(verdict)
        out.append(f'| {name} | {fmt(ma)}（{len(a)}） | {fmt(mb)}（{len(b)}） | {verdict} |')
    if verdicts and all(v.startswith('樣本不足') for v in verdicts):
        conclusion = '樣本不足，不能判斷 B 是否較好；維持 A，要判斷需再排至少 3 支排行型題目用 B。'
    elif verdicts.count('B 較高') >= 2 and 'A 較高' not in verdicts:
        conclusion = '留存指標偏向 B。'
    elif verdicts.count('A 較高') >= 2 and 'B 較高' not in verdicts:
        conclusion = '留存指標偏向 A。'
    else:
        conclusion = '留存指標沒有一致方向。'
    out += ['', f'**結論**：{conclusion}', '', '限制：不同天、不同題材，不是隨機分流；YT 留存 API 未啟用，只列觀看數。']
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    start = sys.argv[1] if len(sys.argv) > 1 else '2026-12-28'
    end = sys.argv[2] if len(sys.argv) > 2 else '2027-01-03'
    print(report(collect(start, end), start, end))
