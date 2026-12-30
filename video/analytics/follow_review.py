#!/usr/bin/env python3
"""追蹤理由句上線前後 7 天對照（2026-12-30）。只讀 metrics_long.csv（帳號追蹤數）與 data/ 快照（FB Reel 單支帶來的追蹤數）。
用法: follow_review.py [上線日=2026-12-31]　→ 印出 markdown。
限制：全部影片都加句子，沒有同期對照組，只能看前後差；標題公式同日改版，兩者分不開。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(0, 1), pos_re=[r'\d{4}-\d{2}-\d{2}'])
import csv, glob, json, os, sys, datetime

A = os.path.dirname(os.path.abspath(__file__))
START = '2026-12-31'
PLATFORMS = [('yt', 'subscribers'), ('fb', 'followers'), ('ig', 'followers'), ('threads', 'followers')]
MIN_GAIN = 10   # 兩期增量差小於這個數，視為看不出差異（帳號追蹤數個位數時單一人就是大幅波動）


def account(path):
    out = {}
    for r in csv.DictReader(open(path, encoding='utf-8')):
        if r['key'] == '_account': out[(r['date'], r['platform'], r['metric'])] = float(r['value'])
    return out


def gain(acc, plat, metric, start, end):
    """[start, end] 內最早與最晚一筆的差 → (增量, 天數, 起, 迄)；不足兩天回 None（未量測≠0）。"""
    days = sorted(d for d, p, m in acc if p == plat and m == metric and start <= d <= end)
    if len(days) < 2: return None
    n = (datetime.date.fromisoformat(days[-1]) - datetime.date.fromisoformat(days[0])).days
    return int(acc[(days[-1], plat, metric)] - acc[(days[0], plat, metric)]), n, days[0], days[-1]


def reel_follows(start):
    """最新快照裡每支 FB Reel 的 post_video_followers，按發布日分上線前 7 天／上線後 7 天。"""
    last = {}
    for p in sorted(glob.glob(f'{A}/data/20*.json')):
        for k, v in json.load(open(p, encoding='utf-8')).get('videos', {}).items():
            n = (v.get('fb_reel') or {}).get('post_video_followers')
            if n is not None: last[k] = n
    d0 = datetime.date.fromisoformat(start)
    res = {'前': [], '後': []}
    for k, n in last.items():
        off = (datetime.date.fromisoformat(k[:10]) - d0).days
        if -7 <= off < 0: res['前'].append(n)
        elif 0 <= off < 7: res['後'].append(n)
    return res


def report(start=START):
    d = lambda n: (datetime.date.fromisoformat(start) + datetime.timedelta(days=n)).isoformat()
    acc = account(f'{A}/metrics_long.csv')
    out = [f'# 追蹤理由句：上線前後 7 天（上線日 {start}）', '',
           '帳號追蹤數取每日 23:40 收數；括號是實際有資料的起迄日。帳號數據 2026-12-26 才開始收，前期可能不足 7 天，故以日均比較。', '',
           '| 平台 | 前期增量 | 後期增量 | 判讀 |', '|---|---|---|---|']
    for plat, metric in PLATFORMS:
        a, b = gain(acc, plat, metric, d(-8), d(-1)), gain(acc, plat, metric, d(-1), d(6))
        if a is None or b is None: verdict = '資料缺，不下結論'
        else:
            diff = (b[0] / b[1] - a[0] / a[1]) * 7
            verdict = f'換算 7 天差距小於 {MIN_GAIN}，看不出差異' if abs(diff) < MIN_GAIN else '後期較多' if diff > 0 else '後期較少'
        fmt = lambda x: '未量測' if x is None else f'{x[0]}／{x[1]} 天（{x[2][5:]}→{x[3][5:]}）'
        out.append(f'| {plat} | {fmt(a)} | {fmt(b)} | {verdict} |')
    r = reel_follows(start)
    out += ['', 'FB Reel 單支帶來的追蹤數（最新快照）：' + '；'.join(f'{k}期 {len(v)} 支、合計 {sum(v)}' for k, v in r.items()),
            '', '限制：沒有同期對照組；標題公式與追蹤句同日上線，分不開；題材與檔期不同。']
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    print(report(sys.argv[1] if len(sys.argv) > 1 else START))
