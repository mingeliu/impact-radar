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
# ---- 診斷欄（2026-12-27）：版式版本／旁白殘碼／排程 vs 實際 ----
TZ = datetime.timezone(datetime.timedelta(hours=8))
SLOT = {'': '07:10', 'e2': '07:25', 'e3': '07:40'}
LATE_MIN = 10
def layout_of(marker):
    """版式版本＝state/KEY.video.json 的 renderer:style（redesign:RA、theme:21…）；HyperFrames／靜態退路沒有 style 只記 renderer；無 marker 為空"""
    r, st = marker.get('renderer') or '', marker.get('style') or ''
    return f'{r}:{st}' if st else r
def layout_arm(marker):
    """版式 A/B 分組：A（RA）／B（看板版 RG）／退回A（選了 RG 但產線退回）；其他版式為空"""
    r, st = marker.get('renderer'), marker.get('style')
    if marker.get('style_selected') == 'RG' and (r, st) != ('redesign', 'RG'): return '退回A'
    return {('redesign', 'RA'): 'A', ('redesign', 'RG'): 'B'}.get((r, st), '')
def voice_of(workdir):
    """實際配音引擎＝out/KEY/voice_used.json（12-26 起才寫）；沒有就回 None，不依日期推測"""
    try: return json.load(open(f'{workdir}/voice_used.json'))['engine']
    except Exception: return None
def noise_status(title, lines, detect):
    """旁白殘碼：clean／title／narration／title+narration；沒有可查的文字＝未檢查（不得當 clean）。回 (狀態, 命中片段)"""
    if not title and not lines: return '未檢查', ''
    hits = [(n, m) for n, t in (('title', title or ''), ('narration', ' '.join(lines or []))) for m in [detect(t)] if m]
    return ('+'.join(n for n, _ in hits) or 'clean'), '；'.join(dict.fromkeys(m for _, m in hits))
def code_noise(k):
    """用產線同一個 narration.CODE_NOISE 查實際配音稿 lines.txt（沒有才用 meta.lines）與標題"""
    base = TR if k.endswith('-trend') else PROD
    try:
        import sys
        if PROD not in sys.path: sys.path.insert(0, PROD)
        import narration
    except Exception as e: print('殘碼檢查載入失敗', type(e).__name__); return '未檢查', ''
    title, lines = '', []
    try: m = json.load(open(f'{base}/out/{k}/meta.json', encoding='utf-8')); title = m.get('title', ''); lines = m.get('lines') or []
    except Exception: pass
    try: lines = [l for l in open(f'{base}/out/{k}/lines.txt', encoding='utf-8').read().split('\n') if l.strip()] or lines
    except Exception: pass
    return noise_status(title, lines, lambda t: (lambda m: m.group(0) if m else '')(narration.CODE_NOISE.search(t)))
def schedule(k, actual):
    """回 (排程說明, 排程時刻 ISO, 延遲分, 基準)。晨報基準＝發布時刻(publish)；新趨勢只有起跑時間(job_start，延遲含約 20 分產製)。
    12-26 前排程不同，不推算延遲；actual 為帶時區的 datetime 或 None"""
    date = k[:10]; trend = k.endswith('-trend')
    label = '14:00(起跑,約14:20發布)' if trend else SLOT.get(k[11:], '')
    basis = 'job_start' if trend else 'publish'
    if not label or date < '2026-12-26': return label, '', '', basis
    h, m = map(int, label[:5].split(':')); at = datetime.datetime(*map(int, date.split('-')), h, m, tzinfo=TZ)
    return label, at.isoformat(), (round((actual - at).total_seconds() / 60, 1) if actual else ''), basis
def late(row):
    """診斷用：晨報超過排程 10 分鐘、新趨勢超過起跑 40 分鐘算延遲"""
    try: d = float(row['delay_min'])
    except (ValueError, KeyError, TypeError): return False
    return d > (LATE_MIN + 30 if row.get('sched_basis') == 'job_start' else LATE_MIN)
def post_id(plat, typ, link, yt_id=None, marker=None):
    """貼文 ID：優先用 staging marker 的原生 ID（FB/IG），否則由 permalink 抽取"""
    if marker and re.fullmatch(r'[\d_]+', str(marker)): return str(marker)
    if plat == 'yt': return yt_id or ''
    m = re.search(r'/(?:reel|reels|p|post|posts|videos)/([\w-]+)', link or '')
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
            if x.get('media_type') not in ('VIDEO', 'TEXT_POST'): continue   # 2026-12-28：含提問文下的回覆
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
    return sum(int(r['n']) for r in csv.DictReader(open(f, encoding='utf-8')) if r['date'] == day and r['event'] == 'xlsx' and r['bot'] == '0' and r['channel'] != 'test' and not r.get('flag'))   # test＝自家驗證用通道
def refresh_downloads():
    """outcomes_daily 各日的 ETF 真人下載依現行定義從 clicks_long 重算（定義改版後舊列不再落差）；未量測的列、早於計數器第一筆的列不動。"""
    f = f'{A}/outcomes_daily.csv'; c = f'{A}/clicks_long.csv'
    if not (os.path.exists(f) and os.path.exists(c)): return
    first = min((r['date'] for r in csv.DictReader(open(c, encoding='utf-8'))), default=None)
    rows = list(csv.DictReader(open(f, encoding='utf-8')))
    for r in rows:
        if first and r['date'] >= first and r['etf_real_downloads'] != UNM: r['etf_real_downloads'] = etf_real_downloads(r['date'])
    with open(f, 'w', newline='', encoding='utf-8') as fo: w = csv.DictWriter(fo, fieldnames=B_COLS); w.writeheader(); w.writerows(rows)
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
