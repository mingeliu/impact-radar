"""兩欄檢核（2026-12-26，使用者核准；規格出處 llm-wiki notes/outcome-two-column-check.md commit c358bf9，見 docs/TWO-COLUMN-CHECK.md）
A 欄＝實際送出憑證：每則發布的 平台／時間／貼文ID或URL／題材代號（posts.csv，由 collect.py 每日寫）
B 欄＝分層結果計數（outcomes_daily.csv，每日一列）：實質留言、實質私訊、ETF 真人下載、email 確認、購買。
  數值＝已量測（可為 0）；'未量測'＝目前沒有量測管道，絕不填 0。
唯讀：只做 GET；不發布、不互動他人。"""
import os, re, json, csv, glob, datetime, subprocess, urllib.request, urllib.parse, urllib.error
A = os.path.dirname(os.path.abspath(__file__)); PROD = os.path.expanduser('~/work/impact-radar-video'); TR = os.path.expanduser('~/work/trend-video-sched')
UNM = '未量測'
B_COLS = ['date', 'comments_substantive', 'comments_scope', 'dms_substantive', 'etf_real_downloads', 'email_confirmed', 'purchases', 'unmeasured_reason']
def sub_ok(text):
    """實質留言：去空白後 ≥8 字，且不是純連結（本帳號的留言由各平台查詢時排除）"""
    t = (text or '').strip(); return len(t) >= 8 and not re.fullmatch(r'(https?://\S+\s*)+', t)
def post_id(plat, typ, link, yt_id=None, marker=None):
    """貼文 ID：優先用 staging marker 的原生 ID（FB/IG），否則由 permalink 抽取"""
    if marker and re.fullmatch(r'[\d_]+', str(marker)): return str(marker)
    if plat == 'yt': return yt_id or ''
    m = re.search(r'/(?:reel|reels|p|post|videos)/([\w-]+)', link or '')
    return m.group(1) if m else ''
def topic(k):
    """題材代號：晨報 M<MMDD>-E<事件序>（meta.event_no）；新趨勢 T<MMDD>-<題材>（meta.topic）。ref＝人看得懂的原文"""
    trend = k.endswith('-trend'); base = TR if trend else PROD; mmdd = k[5:10].replace('-', '')
    try: m = json.load(open(f'{base}/out/{k}/meta.json', encoding='utf-8'))
    except Exception: m = {}
    if trend: return f"T{mmdd}-{m.get('topic') or '?'}", m.get('topic_zh') or m.get('event_title') or ''
    return f"M{mmdd}-E{m.get('event_no') or (k[12:] or 'e1').lstrip('e')}", m.get('event_title') or ''
def fb_ig_probe():
    """hermes 唯讀 outcome_probe.py：回 {key: {...ids, fb_comments, ig_comments}}, ok；失敗回 ({}, {'fb':False,'ig':False})"""
    try:
        host = re.search(r"host='([^')]+)'", open(f'{PROD}/pipeline.py').read()).group(1)
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, 'python3 ~/video_publish/outcome_probe.py 7'], capture_output=True, text=True, timeout=240)
        if r.returncode: return {}, {'fb': False, 'ig': False}
        j = json.loads(r.stdout); return j.get('keys', {}), j.get('ok', {})
    except Exception as e: print('outcome_probe 失敗', type(e).__name__); return {}, {'fb': False, 'ig': False}
def yt_comments(K, day):
    """YT 當日新增實質留言（排除頻道本人）；任何錯誤回 None（＝該平台未量測）"""
    try:
        import sys; sys.path.insert(0, PROD); import yt_desc as Y
        t = Y.tok(); H = {'Authorization': 'Bearer ' + t}
        me = json.load(urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/channels?part=id&mine=true', headers=H), timeout=30))['items'][0]['id']
        n = 0
        for v in K.values():
            u = 'https://www.googleapis.com/youtube/v3/commentThreads?' + urllib.parse.urlencode(dict(part='snippet', videoId=v['yt_id'], maxResults=50, textFormat='plainText'))
            for it in json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30)).get('items', []):
                s = it['snippet']['topLevelComment']['snippet']
                if s.get('authorChannelId', {}).get('value') == me or not sub_ok(s.get('textDisplay')): continue
                try: d = datetime.datetime.strptime(s['publishedAt'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc).astimezone(datetime.timezone(datetime.timedelta(hours=8))).strftime('%F')
                except Exception: continue
                if d == day: n += 1
        return n
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        return None
    except Exception as e: print('yt comments 失敗', type(e).__name__); return None
def threads_replies(day):
    """Threads 當日新增實質回覆（排除本帳號）；失敗 None"""
    try:
        T = open(os.path.expanduser('~/.threads_token')).read().strip()
        def g(p, **q):
            q['access_token'] = T; return json.load(urllib.request.urlopen('https://graph.threads.net/v1.0/' + p + '?' + urllib.parse.urlencode(q), timeout=30))
        me = g('me', fields='username').get('username'); n = 0
        for x in g('me/threads', fields='id,media_type', limit=25).get('data', []):
            if x.get('media_type') != 'VIDEO': continue
            for r in g(x['id'] + '/replies', fields='text,username,timestamp', limit=50).get('data', []):
                if r.get('username') == me or not sub_ok(r.get('text')): continue
                d = datetime.datetime.strptime(r['timestamp'], '%Y-%m-%dT%H:%M:%S%z').astimezone(datetime.timezone(datetime.timedelta(hours=8))).strftime('%F')
                if d == day: n += 1
        return n
    except Exception as e: print('threads replies 失敗', type(e).__name__); return None
def etf_real_downloads(day):
    """ETF 真人下載＝點擊計數 Worker 的 xlsx 事件、bot=0（clicks_long.csv）；檔案不存在或當日無列＝0 需區分：Worker 未就緒＝未量測"""
    f = f'{A}/clicks_long.csv'
    if not os.path.exists(f): return UNM
    return sum(int(r['n']) for r in csv.DictReader(open(f, encoding='utf-8')) if r['date'] == day and r['event'] == 'xlsx' and r['bot'] == '0')
def build_B(day, K, probe_ok, fb_cm, yt_n, th_n):
    parts = {'yt': yt_n, 'threads': th_n, 'fb': None, 'ig': None}
    if probe_ok.get('fb'): parts['fb'] = sum(v.get('fb_comments') or 0 for v in fb_cm.values())
    if probe_ok.get('ig'): parts['ig'] = sum(v.get('ig_comments') or 0 for v in fb_cm.values())
    meas = {p: n for p, n in parts.items() if n is not None}; miss = [p for p, n in parts.items() if n is None]
    return {'date': day, 'comments_substantive': (sum(meas.values()) if meas else UNM), 'comments_scope': ','.join(sorted(meas)) + (f'｜未量測:{",".join(miss)}' if miss else ''),
            'dms_substantive': UNM, 'etf_real_downloads': etf_real_downloads(day), 'email_confirmed': UNM, 'purchases': UNM,
            'unmeasured_reason': '私訊:無官方唯讀自動化路徑；email:收集未安裝；購買:無購買管道（只走廣告變現）'}
def write_B(row):
    f = f'{A}/outcomes_daily.csv'; rows = []
    if os.path.exists(f): rows = [r for r in csv.DictReader(open(f, encoding='utf-8')) if r['date'] != row['date']]
    rows.append({c: row.get(c, '') for c in B_COLS}); rows.sort(key=lambda r: r['date'])
    with open(f, 'w', newline='', encoding='utf-8') as fo: w = csv.DictWriter(fo, fieldnames=B_COLS); w.writeheader(); w.writerows(rows)
