#!/usr/bin/env python3
"""每日數據迴圈（2026-12-26）：唯讀抓 YT／FB／IG／Threads 逐支指標 → data/YYYY-MM-DD.json 快照 ＋ metrics_long.csv（長表）＋ experiments.jsonl（每 key 一筆實驗紀錄，只寫一次）。
來源：YT＝videos.list（state/*.yt.json）；FB／IG＝ssh hermes 執行 ~/video_publish/metrics_fb_ig.py（token 只在 hermes）；Threads＝本機 token。官方 API、不互動他人、不印 token。
用法: collect.py [--no-fbig]"""
import os, sys, json, glob, csv, re, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error
A = os.path.dirname(os.path.abspath(__file__)); D = f'{A}/data'; os.makedirs(D, exist_ok=True)
PROD = os.path.expanduser('~/work/impact-radar-video'); TR = os.path.expanduser('~/work/trend-video-sched')
TODAY = datetime.datetime.now().strftime('%F')
def keys():
    out = {}
    for base in (PROD, TR):
        for f in sorted(glob.glob(f'{base}/state/*.yt.json')):
            k = os.path.basename(f)[:-8]; j = json.load(open(f)); out[k] = dict(base=base, yt_id=j['id'], at=j.get('at'))
    return out
def yt_metrics(K):
    sys.path.insert(0, PROD); import yt_desc as Y
    t = Y.tok(); ids = [v['yt_id'] for v in K.values()]; res = {}
    for i in range(0, len(ids), 50):
        u = 'https://www.googleapis.com/youtube/v3/videos?' + urllib.parse.urlencode(dict(part='statistics,snippet,contentDetails', id=','.join(ids[i:i+50])))
        for v in json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'Authorization': 'Bearer ' + t}), timeout=30)).get('items', []):
            m = re.match(r'PT(?:(\d+)M)?(?:(\d+)S)?', v['contentDetails']['duration']); st = v['statistics']
            res[v['id']] = dict(views=int(st.get('viewCount', 0)), likes=int(st.get('likeCount', 0)), comments=int(st.get('commentCount', 0)), dur=int(m.group(1) or 0) * 60 + int(m.group(2) or 0), title=v['snippet']['title'], published=v['snippet']['publishedAt'])
    return {k: res.get(v['yt_id']) for k, v in K.items()}
def fb_ig():
    try:
        sys.path.insert(0, PROD); import re as _re
        host = _re.search(r"host='([^')]+)'", open(f'{PROD}/pipeline.py').read()).group(1)
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, 'python3 ~/video_publish/metrics_fb_ig.py 60'], capture_output=True, text=True, timeout=300)
        if r.returncode: print('fb/ig 失敗', r.stderr[-200:]); return {}
        return json.loads(r.stdout)
    except Exception as e: print('fb/ig 例外', type(e).__name__, str(e)[:120]); return {}
def yt_analytics(K):
    """YouTube Analytics（留存／平均觀看百分比）：需專案啟用 YouTube Analytics API＋token 含 yt-analytics.readonly；未就緒回 {}（不當錯誤）。"""
    try:
        sys.path.insert(0, PROD); import yt_desc as Y
        t = Y.tok(); res = {}; ids = {v['yt_id']: k for k, v in K.items()}
        for vid, k in ids.items():
            u = 'https://youtubeanalytics.googleapis.com/v2/reports?' + urllib.parse.urlencode(dict(ids='channel==MINE', startDate='2026-12-01', endDate=TODAY, metrics='views,averageViewPercentage,averageViewDuration,subscribersGained', filters=f'video=={vid}'))
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'Authorization': 'Bearer ' + t}), timeout=30)); row = (r.get('rows') or [[0, 0, 0, 0]])[0]
            res[k] = dict(a_views=row[0], avg_view_pct=row[1], avg_view_sec=row[2], subs_gained=row[3])
        return res
    except urllib.error.HTTPError as e:
        print('yt analytics 未就緒 HTTP', e.code); return {}
    except Exception as e: print('yt analytics 例外', type(e).__name__); return {}
def threads(K):
    try:
        T = open(os.path.expanduser('~/.threads_token')).read().strip()
        def g(p, **q):
            q['access_token'] = T; return json.load(urllib.request.urlopen('https://graph.threads.net/v1.0/' + p + '?' + urllib.parse.urlencode(q), timeout=30))
        items = g('me/threads', fields='id,timestamp,text,media_type', limit=50).get('data', []); res = {}
        for x in items:
            if x.get('media_type') != 'VIDEO': continue
            ins = {a['name']: a['values'][0]['value'] for a in g(x['id'] + '/insights', metric='views,likes,replies,reposts,quotes,shares').get('data', [])}
            ts = datetime.datetime.strptime(x['timestamp'], '%Y-%m-%dT%H:%M:%S%z').astimezone(datetime.timezone(datetime.timedelta(hours=8)))
            best = None
            for k, v in K.items():   # 以 YT 發布時刻（state at，台北時間）最近 ≤40 分配對
                try: at = datetime.datetime.strptime(v['at'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=ts.tzinfo)
                except Exception: continue
                d = abs((ts - at).total_seconds())
                if d <= 2400 and (best is None or d < best[0]): best = (d, k)
            if best: res[best[1]] = ins
        return res
    except Exception as e: print('threads 例外', type(e).__name__, str(e)[:120]); return {}
def experiment(k, v, yt):
    base = v['base']; meta = {}
    try: meta = json.load(open(f"{base}/out/{k}/meta.json", encoding='utf-8'))
    except Exception: pass
    vm = {}
    try: vm = json.load(open(f"{base}/state/{k}.video.json"))
    except Exception: pass
    used = {}
    try: used = json.load(open(f"{base}/out/{k}/voice_used.json"))
    except Exception: pass
    at = v.get('at') or ''
    title = (yt or {}).get('title', meta.get('title', ''))
    return dict(key=k, kind='trend' if k.endswith('-trend') else 'morning', recorded=TODAY, hook_type=meta.get('hook_type', 'question'), hook=(meta.get('lines') or [''])[0][:40],
                title_type=('impact+stocks' if meta.get('hook_type') == 'impact' else ('topic_cn' if k.endswith('-trend') else 'event+stocks')), title_len=len(title),
                style=vm.get('style'), renderer=vm.get('renderer'), voice=used.get('engine') or ('bv2' if k >= '2026-12-25' else 'bluemagpie'), slot=at[11:16], date=at[:10], dur=(yt or {}).get('dur'))
def main():
    K = keys(); snap = dict(date=TODAY, collected_at=time.strftime('%FT%T+08:00'), checked_at=time.strftime('%FT%T+08:00'), videos={},
                gaps=dict(yt_viewed_vs_swiped='未驗證:YT Analytics API 目前未啟用(403),啟用後才能確認是否有此指標;Studio 介面有', fb_ai_label='FB video_reels 無可讀的 AI 標籤欄位', yt_ai_label='containsSyntheticMedia 可寫不可讀'))
    ytm = yt_metrics(K); fbig = {} if '--no-fbig' in sys.argv else fb_ig(); th = threads(K); yan = yt_analytics(K)
    for k, v in K.items():
        snap['videos'][k] = dict(yt=dict(ytm.get(k) or {}, **(yan.get(k) or {})) if ytm.get(k) else None, **{p: x for p, x in (fbig.get(k) or {}).items()}, threads=th.get(k))
    json.dump(snap, open(f'{D}/{TODAY}.json', 'w'), ensure_ascii=False)
    new = not os.path.exists(f'{A}/metrics_long.csv')
    with open(f'{A}/metrics_long.csv', 'a', newline='') as f:
        w = csv.writer(f)
        if new: w.writerow(['date', 'key', 'platform', 'metric', 'value'])
        for k, p in snap['videos'].items():
            for plat, d in p.items():
                if not isinstance(d, dict): continue
                for m, val in d.items():
                    if isinstance(val, (int, float)) and not isinstance(val, bool): w.writerow([TODAY, k, plat, m, val])
                    elif isinstance(val, dict) and m == 'ret':
                        for s, x in val.items(): w.writerow([TODAY, k, plat, f'ret_{s}s', x])
    have = set()
    if os.path.exists(f'{A}/experiments.jsonl'): have = {json.loads(l)['key'] for l in open(f'{A}/experiments.jsonl') if l.strip()}
    n = 0
    with open(f'{A}/experiments.jsonl', 'a') as f:
        for k, v in K.items():
            if k not in have: f.write(json.dumps(experiment(k, v, ytm.get(k)), ensure_ascii=False) + '\n'); n += 1
    print(f'快照 {TODAY}: {len(K)} 支，新實驗紀錄 {n}，FB/IG {len(fbig)} key，Threads {len(th)}')
if __name__ == '__main__': main()
