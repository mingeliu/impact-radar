#!/usr/bin/env python3
"""Threads 提問文判定（2026-12-28 起，取代「提問／平述 7 天倍率」）：同一 key 的提問文對影片貼文，各在發後滿 24 小時讀一次觀看與回覆。
每小時跑；只有某一對剛滿 24 小時才呼叫 API；state/ 的 marker 不在時由 posts.csv＋threads_posts.csv 補配對（2026-12-30）；讀到即凍結寫入 threads_pairs.csv。超過 36 小時才第一次讀到的標「逾時」不列入勝負。唯讀。
判定：提問文觀看比影片高 >10%＝勝、低 >10%＝負、其餘平。滿 15 對後：勝場 <50% 且回覆未多於影片 → 建議停提問文。
用法: threads_pairs.py"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(0, 0))
import os, sys, csv, glob, json, datetime, urllib.request, urllib.parse

A = os.path.dirname(os.path.abspath(__file__))
BASES = (os.path.expanduser('~/work/impact-radar-video'), os.path.expanduser('~/work/trend-video-sched'))
TZ = datetime.timezone(datetime.timedelta(hours=8))
DUE_H, LATE_H, MARGIN, MIN_PAIRS = 24, 36, 0.10, 15
SINCE, Q_GAP_S = '2026-12-28', 120   # 提問文起用日；posts.csv 缺提問列時，影片貼文後幾秒內的提問文字貼算同一對
COLS = ['key', 'question_id', 'video_id', 'question_at', 'video_at', 'read_at', 'question_age_h', 'video_age_h',
        'question_views', 'video_views', 'question_replies', 'video_replies', 'result']


def csv_pairs(data=None):
    """state/ 遺失時的第二來源（2026-12-28 晚產線目錄消失，當天 4 對的 marker 沒了）：格式同 markers()。"""
    data = data or A
    posts = load(f'{data}/threads_posts.csv'); by_link = {p['permalink']: p for p in posts}
    rows = [r for r in load(f'{data}/posts.csv') if r['platform'] == 'threads' and r['key'] >= SINCE]
    asked = {r['key']: by_link.get(r['permalink']) for r in rows if r['type'] == 'question_post'}
    when = lambda p: datetime.datetime.fromisoformat(p['at']).astimezone(TZ)
    mark = lambda p: dict(id=p['post_id'], at=f'{when(p):%F %T}')
    out = []
    for r in rows:
        v = by_link.get(r['permalink']) if r['type'] == 'video_post' else None
        if not v: continue
        q = asked.get(r['key']) or next((p for p in posts if p['is_question'] == '1' and p['media_type'] == 'TEXT_POST'
                                         and 0 <= (when(p) - when(v)).total_seconds() <= Q_GAP_S), None)
        if q: out.append((r['key'], mark(q), mark(v)))
    return out


def markers():
    """[(key, 提問文 marker, 影片貼文 marker)]；兩者都有才成一對。state/ 優先，缺的 key 由 CSV 補"""
    out = []
    for base in BASES:
        for q in sorted(glob.glob(f'{base}/state/*.threads_q.json')):
            key = os.path.basename(q)[:-len('.threads_q.json')]
            try: out.append((key, json.load(open(q, encoding='utf-8')), json.load(open(f'{base}/state/{key}.threads.json', encoding='utf-8'))))
            except (OSError, ValueError): pass
    have = {k for k, _, _ in out}
    return out + [x for x in csv_pairs() if x[0] not in have]


def age_h(at, now):
    return (now - datetime.datetime.strptime(at, '%Y-%m-%d %H:%M:%S').replace(tzinfo=TZ)).total_seconds() / 3600


def judge(q_views, v_views, q_age, v_age):
    if max(q_age, v_age) > LATE_H: return '逾時'
    if q_views > v_views * (1 + MARGIN): return '提問勝'
    if q_views < v_views * (1 - MARGIN): return '提問負'
    return '平'


def fetch(media_id):
    token = open(os.path.expanduser('~/.threads_token')).read().strip()
    url = f'https://graph.threads.net/v1.0/{media_id}/insights?' + urllib.parse.urlencode(dict(metric='views,replies', access_token=token))
    data = json.load(urllib.request.urlopen(url, timeout=30))['data']
    got = {d['name']: d['values'][0]['value'] for d in data}
    return got['views'], got['replies']


def load(path):
    try: return list(csv.DictReader(open(path, encoding='utf-8')))
    except FileNotFoundError: return []


def update(now=None, pairs=None, get=fetch, path=None):
    """凍結剛滿 24 小時的對子；回傳 (已凍結列, 尚未滿 24 小時的 key)"""
    now = now or datetime.datetime.now(TZ); path = path or f'{A}/threads_pairs.csv'
    rows = load(path); done = {r['key'] for r in rows}; pending = []
    for key, q, v in markers() if pairs is None else pairs:
        if key in done: continue
        qa, va = age_h(q['at'], now), age_h(v['at'], now)
        if min(qa, va) < DUE_H: pending.append(key); continue
        (qv, qr), (vv, vr) = get(q['id']), get(v['id'])
        rows.append(dict(zip(COLS, [key, q['id'], v['id'], q['at'], v['at'], f'{now:%F %T}', round(qa, 1), round(va, 1), qv, vv, qr, vr, judge(qv, vv, qa, va)])))
    with open(path + '.tmp', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    os.replace(path + '.tmp', path)
    return rows, pending


def summary(rows, pending):
    valid = [r for r in rows if r['result'] != '逾時']
    wins, losses, ties = (sum(r['result'] == x for r in valid) for x in ('提問勝', '提問負', '平'))
    qr, vr = sum(int(r['question_replies']) for r in valid), sum(int(r['video_replies']) for r in valid)
    if len(valid) < MIN_PAIRS: verdict = f'樣本不足（{len(valid)}／{MIN_PAIRS} 對），不下結論'
    elif wins / len(valid) < 0.5 and qr <= vr: verdict = '勝場不到一半且回覆未增 → 建議停提問文'
    else: verdict = '續跑提問文'
    return f'threads 提問文判定(24h 同 key)：有效 {len(valid)} 對（勝 {wins}／負 {losses}／平 {ties}），回覆 提問 {qr}／影片 {vr}，逾時 {len(rows) - len(valid)}，未滿 24h {len(pending)} 對 → {verdict}'


if __name__ == '__main__':
    try:
        rows, pending = update()
        print(summary(rows, pending))
    except Exception as e:
        import sync_wiki
        msg = f'impact-radar Threads 配對判定失敗: {type(e).__name__}'
        print(msg); sync_wiki.alert(msg); sys.exit(1)
