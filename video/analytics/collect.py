#!/usr/bin/env python3
"""每日數據迴圈（2026-12-26）：唯讀抓 YT／FB／IG／Threads 逐支指標 → data/YYYY-MM-DD.json 快照 ＋ metrics_long.csv（長表）＋ experiments.jsonl（每 key 一筆實驗紀錄，只寫一次）。
來源：YT＝videos.list（state/*.yt.json）；FB／IG＝ssh hermes 執行 ~/video_publish/metrics_fb_ig.py（token 只在 hermes）；Threads＝本機 token。官方 API、不互動他人、不印 token。
最後把 clicks_long.csv／posts.csv／threads_posts.csv 同步到 llm-wiki（sync_wiki.py）。
--posts-only：更新 posts.csv（含首則留言憑證）、threads_posts.csv、clicks_long.csv（並重算既有 B 欄下載數）後同步，不寫指標／快照；晨報 08:10 與新趨勢 15:05 查核單元結束後跑，當批當天就看得到。
用法: collect.py [--no-fbig] [--no-wiki] [--posts-only]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--no-fbig', '--no-wiki', '--posts-only'}, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, glob, csv, re, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import two_column as TC   # 2026-12-27 兩欄檢核（A 憑證欄位／B 分層計數）
PROBE_OK = {'fb': False, 'ig': False}
TH_LINK = {}   # Threads 貼文 ID → permalink（提問文列要用）
PROBE = {}   # key → hermes outcome_probe 結果（含 FB/IG 原生貼文 ID）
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
        items = g('me/threads', fields='id,timestamp,text,media_type,permalink', limit=50).get('data', []); res = {}
        TH_LINK.update({x['id']: x.get('permalink') for x in items})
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
            if best: res[best[1]] = dict(ins, _ts=ts.isoformat(), _permalink=x.get('permalink'))
        return res
    except Exception as e: print('threads 例外', type(e).__name__, str(e)[:120]); return {}
def threads_posts(snap):
    """本帳號近 100 則貼文成效 → threads_posts.csv（含 is_question：內文去網址後有問號）。唯讀。
    舊的「提問／平述 7 天倍率」2026-12-28 停用（影片文案也多含問號、貼文型態混雜）；判定改看 threads_pairs.py。"""
    try:
        T = open(os.path.expanduser('~/.threads_token')).read().strip()
        def g(p, **q):
            q['access_token'] = T; return json.load(urllib.request.urlopen('https://graph.threads.net/v1.0/' + p + '?' + urllib.parse.urlencode(q), timeout=30))
        rows = []
        for x in g('me/threads', fields='id,timestamp,text,media_type,permalink', limit=100).get('data', []):
            try: ins = {a['name']: a['values'][0]['value'] for a in g(x['id'] + '/insights', metric='views,likes,replies,reposts,quotes,shares').get('data', [])}
            except Exception: ins = {}   # 轉發等沒有成效的貼文：留空，不當 0
            ts = datetime.datetime.strptime(x['timestamp'], '%Y-%m-%dT%H:%M:%S%z').astimezone(datetime.timezone(datetime.timedelta(hours=8)))
            rows.append(dict(post_id=x['id'], at=ts.isoformat(), media_type=x.get('media_type', ''), is_question=int(bool(re.search(r'[？?]', re.sub(r'https?://\S+', '', x.get('text', ''))))),
                             **{m: ins.get(m, '') for m in ('views', 'likes', 'replies', 'reposts', 'quotes', 'shares')}, permalink=x.get('permalink', '')))
        if rows:
            with open(f'{A}/threads_posts.csv', 'w', newline='', encoding='utf-8') as fo:
                w = csv.DictWriter(fo, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        snap['threads_posts'] = rows
        return len(rows)
    except Exception as e: print('threads_posts 例外', type(e).__name__, str(e)[:120]); return None
def _iso8(t):
    try:
        d = datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if 'T' in t and not t[-5:].lstrip('+-').isdigit() else datetime.datetime.strptime(t, '%Y-%m-%dT%H:%M:%S%z')
        return d.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
    except Exception: return None
def views_7d(key, cur):
    """近 7 天 YT 觀看增量＝今日累計 − 最接近「7 天前」的快照累計；歷史不足 7 天回 None（缺口，非 0）。"""
    try:
        tgt = datetime.date.today() - datetime.timedelta(days=7); best = None
        for f in glob.glob(f'{D}/20*.json'):
            d = datetime.date.fromisoformat(os.path.basename(f)[:-5])
            if d <= tgt and (best is None or d > best[0]): best = (d, f)
        if not best: return None
        old = (json.load(open(best[1])).get('videos', {}).get(key, {}).get('yt') or {}).get('views')
        return None if old is None else cur - old
    except Exception: return None
def keep_history(rows, path):
    """posts.csv 不得因 state/、out/ 遺失而掉列或掉值（2026-12-28 目錄消失事故）：本次沒產生的舊列保留；本次空白欄位沿用舊值。"""
    try: old = list(csv.DictReader(open(path, encoding='utf-8')))
    except FileNotFoundError: return rows
    ident = lambda r: (r['key'], r['platform'], r['type'])
    prev = {ident(r): r for r in old}
    out = [{k: (prev.get(ident(r), {}).get(k) or v) if v in ('', '—', None) else v for k, v in r.items()} for r in rows]
    seen = {ident(r) for r in rows}
    cols = list(rows[0]) if rows else []
    out += [{c: r.get(c, '') for c in cols} if cols else r for r in old if ident(r) not in seen]
    return sorted(out, key=lambda r: r['key'])   # 穩定排序：同 key 維持原順序


FC_SINCE = '2026-12-26'   # FB 首則留言流程上線日；此前的貼文實查（2026-12-30 Graph 唯讀）皆無本粉專留言
def mark_first_comment(rows):
    """首則留言欄不留空白：1＝已發（有 ID）；0＝流程上線後該發而沒有憑證；未上線＝上線前沒發；不適用＝非 FB（產線不發首則留言）；—＝取不到。"""
    for r in rows:
        if r['platform'] != 'fb': r['first_comment'] = '不適用'
        elif r['key'][:10] < FC_SINCE and str(r['first_comment']) == '0': r['first_comment'] = '未上線'
    return rows

PC_SINCE = '2026-12-31'   # 上架後檢視完整上線日；之前的片沒有紀錄＝不適用
def _record(key):
    try: return json.load(open(f'{A}/post-check/{key[:10]}/{key}.json', encoding='utf-8'))
    except Exception: return None
def checked(key):
    """上架後檢視結果（post_check.py 的紀錄）：PASS／WARN／FAIL／未檢視；上線前的片留空白。"""
    try: return json.load(open(f'{A}/post-check/{key[:10]}/{key}.json', encoding='utf-8'))['result']
    except Exception: return '未檢視' if key[:10] >= PC_SINCE else ''

def check_detail(key):
    """(非 PASS 項目, 檢視時間)；沒有紀錄回空字串。PASS 全過寫「無」，避免 keep_history 沿用舊異常。"""
    r = _record(key)
    if not r: return '', ''
    return '；'.join(f"{c['status']} {c['item']}" for c in r.get('checks', []) if c['status'] != 'PASS') or '無', r.get('checked_at', '')

def posts_table(K, snap, fbig):
    """每 key×平台一列字串型欄位（permalink／類型／首則留言／AI 標籤／排程 vs 實際／batch）→ posts.csv（每次覆寫為最新狀態）。"""
    rows = []
    for k, v in K.items():
        trend = k.endswith('-trend'); date = k[:10]; noise, noise_hit = TC.code_noise(k)
        batch = f"{date}-{'PM-trend' if trend else 'AM'}"
        p = snap['videos'].get(k, {})
        try: vj = json.load(open(f"{v['base']}/state/{k}.video.json")); layout, arm = TC.layout_of(vj), TC.layout_arm(vj)
        except Exception: layout = arm = ''
        try: mj = json.load(open(f"{v['base']}/out/{k}/meta.json", encoding='utf-8'))
        except Exception: mj = None
        fv = '' if mj is None else mj.get('follow_variant', 'none')   # 追蹤句 A/B：none＝上線前的片；空白＝meta 讀不到
        def add(plat, typ, link, actual, ai, cid=None, cl=None, **ig):
            a = _iso8(actual) if actual else None
            sched, sched_at, dly, basis = TC.schedule(k, a)
            rows.append(dict(batch_id=batch, key=k, kind='trend' if trend else 'morning', platform=plat, type=typ, permalink=link or '', post_id=TC.post_id(plat, typ, link, v.get('yt_id'), (PROBE.get(k) or {}).get({('fb','reel'):'fb_reel_id',('fb','feed_link_post'):'fb_feed_id'}.get((plat, typ), 'ig_id') if plat in ('fb','ig') else '')), topic_code=TC.topic(k)[0], topic_ref=TC.topic(k)[1], scheduled=sched, actual_at=a.isoformat() if a else '', delay_min=dly, first_comment=cl if cl is not None else ('—' if plat == 'fb' else ''), voice_engine=TC.voice_of(f"{v['base']}/out/{k}") or '—', first_comment_id=cid or '', ai_label=ai, layout=layout, scheduled_at=sched_at, sched_basis=basis, code_noise=noise, code_noise_hit=noise_hit, ig_sends=ig.get('sends', ''), ig_trial=ig.get('trial', ''), ig_package=ig.get('package', ''), layout_arm=arm, ig_saved=ig.get('saved', ''), follow_variant=fv, post_check=checked(k), post_check_items=check_detail(k)[0], post_check_at=check_detail(k)[1]))
        yt = p.get('yt') or {}
        if yt: add('yt', 'short', f"https://youtube.com/shorts/{v['yt_id']}", v.get('at') and v['at'].replace(' ', 'T') + '+08:00', 'set_unverifiable(containsSyntheticMedia 可寫不可讀)')
        r = p.get('fb_reel') or {}
        if r: add('fb', 'reel', ('https://www.facebook.com' + r['permalink']) if (r.get('permalink') or '').startswith('/') else r.get('permalink'), r.get('created'), 'no_api', r.get('first_comment_id'), r.get('first_comment'))
        f = p.get('fb_feed') or {}
        if f: add('fb', 'feed_link_post', f.get('permalink'), f.get('created'), 'n/a', f.get('first_comment_id'), f.get('first_comment'))
        i = p.get('ig_reel') or {}
        if i:
            try: m = json.load(open(f"{v['base']}/state/{k}.ig.json"))
            except Exception: m = {}
            p['ig_reel'] = i = dict(i, sends=i.get('shares'), trial=int(bool(m.get('trial'))), packaged=int(m.get('package') not in (None, '', 'none')))
            add('ig', i.get('media_type') or 'reel', i.get('permalink'), i.get('created'), {1: 'labeled', 0: 'NOT_labeled'}.get(i.get('is_ai_generated'), 'unknown'),
                sends='null' if i['sends'] is None else i['sends'], saved='null' if i.get('saved') is None else i['saved'], trial=i['trial'], package=m.get('package', ''))
        t = p.get('threads') or {}
        if t: add('threads', 'video_post', t.get('_permalink'), t.get('_ts'), 'text_disclosure_only')
        try: q = json.load(open(f"{v['base']}/state/{k}.threads_q.json"))   # 2026-12-28 提問文也是一則送出
        except Exception: q = None
        if q:
            link = TH_LINK.get(q['id'])
            add('threads', 'question_post', link, q['at'].replace(' ', 'T') + '+08:00', 'text_disclosure_only')
            if not link: rows[-1]['post_id'] = q['id']
    rows = mark_first_comment(keep_history(rows, f'{A}/posts.csv'))
    if rows:
        with open(f'{A}/posts.csv', 'w', newline='', encoding='utf-8') as fo:
            w = csv.DictWriter(fo, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    snap['post_check'] = {k: dict(result=r['result'], lufs=r.get('lufs'), rhythm=r.get('rhythm'), issues=[c['item'] + '：' + c['detail'] for c in r['checks'] if c['status'] != 'PASS'])
                          for k in K for r in [_record(k)] if r}
    print('上架後檢視：' + ('；'.join(f"{k} {v['result']}" for k, v in snap['post_check'].items() if k[:10] == TODAY) or '今日無紀錄'))
    snap['posts'] = rows   # 每日快照一併入庫（posts.csv 只留最新狀態，歷史看 data/日期.json）
    return len(rows)
def clicks():
    """點擊計數 Worker（video/click-counter）：GET /_stats?t=token → 每日×事件×通路×bot；Worker 未上線（404／403）回 {}＝缺口。"""
    try:
        t = open(f'{A}/.click_token').read().strip()
        r = json.load(urllib.request.urlopen(urllib.request.Request('https://impact-radar.mingeliu.workers.dev/_stats?' + urllib.parse.urlencode(dict(t=t)), headers={'User-Agent': 'impact-radar-analytics/1.0'}), timeout=30))
        return r.get('rows', [])
    except Exception as e: print('點擊計數 Worker 未就緒', type(e).__name__); return []
def click_flags(rows):
    """每列的可疑標記（clicks_long.flag）。非 bot 只代表 UA 沒被認出是機器人，不等於真人：
    ① ig 通路帶題材代號——IG 說明欄網址點不了，卻每則固定有進站；② 同日同事件同通路 3 則以上題材次數完全相同。判為「疑自動抓取」。"""
    group = {}
    for r in rows:
        if not int(r['bot']) and r.get('topic'): group.setdefault((r['d'], r['ev'], r['ch']), []).append(int(r['n']))
    even = {k for k, v in group.items() if len(v) >= 3 and len(set(v)) == 1}
    return ['疑自動抓取' if not int(r['bot']) and r.get('topic') and (r['ch'] == 'ig' or (r['d'], r['ev'], r['ch']) in even) else '' for r in rows]
def write_clicks():
    """clicks_long.csv 全量重寫；讀不到回 []、保留舊檔。"""
    ck = clicks()
    if ck:
        with open(f'{A}/clicks_long.csv', 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['date', 'event', 'channel', 'bot', 'n', 'topic', 'flag']); w.writerows([[r['d'], r['ev'], r['ch'], r['bot'], r['n'], r.get('topic', ''), fl] for r, fl in zip(ck, click_flags(ck))])
    return ck
def experiment(k, v, yt):
    base = v['base']; meta = {}
    try: meta = json.load(open(f"{base}/out/{k}/meta.json", encoding='utf-8'))
    except Exception: pass
    vm = {}
    try: vm = json.load(open(f"{base}/state/{k}.video.json"))
    except Exception: pass
    at = v.get('at') or ''
    title = (yt or {}).get('title', meta.get('title', ''))
    return dict(key=k, kind='trend' if k.endswith('-trend') else 'morning', recorded=TODAY, hook_type=meta.get('hook_type'), hook=(meta.get('lines') or [''])[0][:40],
                title_type=('impact+stocks' if meta.get('hook_type') == 'impact' else ('topic_cn' if k.endswith('-trend') else 'event+stocks')), title_len=len(title),
                post_check=checked(k), style=vm.get('style'), renderer=vm.get('renderer'), voice=TC.voice_of(f"{base}/out/{k}"), slot=at[11:16], date=at[:10], dur=(yt or {}).get('dur'),
                follow_variant=meta.get('follow_variant', 'none'), follow_line=meta.get('follow', ''))
def posts_only():
    K = keys(); snap = dict(videos={})
    ytm = yt_metrics(K); fbig = {} if '--no-fbig' in sys.argv else fb_ig(); th = threads(K)
    for k in K: snap['videos'][k] = dict(yt=ytm.get(k), **{p: x for p, x in (fbig.get(k) or {}).items()}, threads=th.get(k))
    global PROBE
    PROBE = {} if '--no-fbig' in sys.argv else TC.fb_ig_probe()[0]
    n = posts_table(K, snap, fbig)
    print(f'posts.csv {n} 列')
    th_n = threads_posts(snap); ck = write_clicks()   # 2026-12-30 這兩檔原本只有 23:40 寫，查核時點看不到當天
    if ck: TC.refresh_downloads()
    print(f'threads_posts.csv {th_n} 列，clicks_long.csv {len(ck)} 列')
    if '--no-wiki' not in sys.argv:
        import sync_wiki; sync_wiki.sync_or_alert(A)
    bad = [m for m, fail in (('FB/IG 取不到，當批 FB／IG 列未寫入', not (fbig or '--no-fbig' in sys.argv)),
                             ('Threads 貼文成效取不到，threads_posts.csv 未更新', not th_n), ('點擊計數讀不到，clicks_long.csv 未更新', not ck)) if fail]
    if bad: sys.exit('；'.join(bad))   # 讓單元失敗告警（能寫的已寫、已同步）

def main():
    if '--posts-only' in sys.argv: return posts_only()
    K = keys(); snap = dict(date=TODAY, collected_at=time.strftime('%FT%T+08:00'), checked_at=time.strftime('%FT%T+08:00'), videos={},
                gaps=dict(yt_viewed_vs_swiped='未驗證:YT Analytics API 目前未啟用(403),啟用後才能確認是否有此指標;Studio 介面有', fb_ai_label='FB video_reels 無可讀的 AI 標籤欄位', yt_ai_label='containsSyntheticMedia 可寫不可讀'))
    ytm = yt_metrics(K); fbig = {} if '--no-fbig' in sys.argv else fb_ig(); th = threads(K); yan = yt_analytics(K)
    for k, v in K.items():
        snap['videos'][k] = dict(yt=dict(ytm.get(k) or {}, **(yan.get(k) or {})) if ytm.get(k) else None, **{p: x for p, x in (fbig.get(k) or {}).items()}, threads=th.get(k))
    for k, p in snap['videos'].items():
        if p.get('yt'): p['yt']['views_7d'] = views_7d(k, p['yt'].get('views', 0))
    acc = fbig.get('_account') or {}
    try: acc['threads'] = dict(followers=json.load(urllib.request.urlopen('https://graph.threads.net/v1.0/me/threads_insights?' + urllib.parse.urlencode(dict(metric='followers_count', access_token=open(os.path.expanduser('~/.threads_token')).read().strip())), timeout=30))['data'][0]['total_value']['value'])
    except Exception as e: print('threads followers 取不到', type(e).__name__)
    try:
        sys.path.insert(0, PROD); import yt_desc as Y
        ch = json.load(urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/channels?part=statistics&mine=true', headers={'Authorization': 'Bearer ' + Y.tok()}), timeout=30))['items'][0]['statistics']
        acc['yt'] = dict(subscribers=int(ch.get('subscriberCount', 0)), videos=int(ch.get('videoCount', 0)))
    except Exception as e: print('yt channel 取不到', type(e).__name__)
    global PROBE, PROBE_OK
    PROBE, PROBE_OK = ({}, {'fb': False, 'ig': False}) if '--no-fbig' in sys.argv else TC.fb_ig_probe()
    snap['account'] = acc; snap['posts_rows'] = posts_table(K, snap, fbig)
    threads_posts(snap)
    try:
        import threads_pairs as PR; print(PR.summary(*PR.update()))
    except Exception as e: print('threads 配對判定失敗', type(e).__name__, str(e)[:120])
    json.dump(snap, open(f'{D}/{TODAY}.json', 'w'), ensure_ascii=False)
    if os.path.exists(f'{A}/metrics_long.csv'):   # 同日重跑＝覆寫該日列（2026-12-26 去重）
        _rows = list(csv.reader(open(f'{A}/metrics_long.csv', encoding='utf-8'))); csv.writer(open(f'{A}/metrics_long.csv', 'w', newline='', encoding='utf-8')).writerows([r for i, r in enumerate(_rows) if i == 0 or r[0] != TODAY])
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
    with open(f'{A}/metrics_long.csv', 'a', newline='') as f:
        w = csv.writer(f)
        for plat, d in acc.items():
            for m, val in (d or {}).items():
                if isinstance(val, (int, float)): w.writerow([TODAY, '_account', plat, m, val])
    ck = write_clicks()
    try:   # 兩欄檢核 B 欄：每日入庫 outcomes_daily.csv（唯讀量測；任何一項失敗只標未量測，不影響其他）
        _ok = PROBE_OK; yn = TC.yt_comments(K, TODAY); tn = TC.threads_replies(TODAY)
        row = TC.build_B(TODAY, K, _ok, PROBE, yn, tn)
        if not ck: row['etf_real_downloads'] = TC.UNM   # 本次沒讀到計數器，舊檔不能代表今天
        TC.write_B(row)
        if ck: TC.refresh_downloads()   # 過去各日依同一定義重算
        print('B欄', {k: row[k] for k in ('comments_substantive', 'comments_scope', 'etf_real_downloads')})
    except Exception as e: print('B欄失敗', type(e).__name__, str(e)[:120])
    have = set()
    if os.path.exists(f'{A}/experiments.jsonl'): have = {json.loads(l)['key'] for l in open(f'{A}/experiments.jsonl') if l.strip()}
    n = 0
    with open(f'{A}/experiments.jsonl', 'a') as f:
        for k, v in K.items():
            if k not in have: f.write(json.dumps(experiment(k, v, ytm.get(k)), ensure_ascii=False) + '\n'); n += 1
    print(f'快照 {TODAY}: {len(K)} 支，新實驗紀錄 {n}，FB/IG {len(fbig)} key，Threads {len(th)}')
    try:   # 2026-12-27 版式 A/B：觀察期滿（12-28～01-03）後自動產一次對照報告
        out = f'{A}/reports/ab-board-2027-01-04.md'
        if TODAY >= '2027-01-04' and not os.path.exists(out):
            import ab_review as AB
            os.makedirs(f'{A}/reports', exist_ok=True)
            open(out, 'w', encoding='utf-8').write(AB.report(AB.collect('2026-12-28', '2027-01-03'), '2026-12-28', '2027-01-03')); print('A/B 對照報告', out)
    except Exception as e: print('A/B 對照失敗', type(e).__name__, str(e)[:120])
    try:   # 2026-12-30 追蹤句：上線滿 7 天自動產一次追蹤增量報告
        out = f'{A}/reports/follow-hook-2027-01-07.md'
        if TODAY >= '2027-01-07' and not os.path.exists(out):
            import follow_review as FR
            os.makedirs(f'{A}/reports', exist_ok=True)
            open(out, 'w', encoding='utf-8').write(FR.report()); print('追蹤增量報告', out)
    except Exception as e: print('追蹤增量報告失敗', type(e).__name__, str(e)[:120])
    if '--no-wiki' not in sys.argv:
        import sync_wiki; sync_wiki.sync_or_alert(A)
if __name__ == '__main__': main()
