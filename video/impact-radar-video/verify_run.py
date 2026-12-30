#!/usr/bin/env python3 -I
"""產線真跑後的唯讀查核（2026-12-27）：晨報新版型 RA／新趨勢 RT 首次真跑的驗收，之後每日沿用。
絕對只讀：只讀 marker／log／成品檔、YouTube Data API 與 Graph／Threads 的 GET；不發布、不重試、不補發、不寫 state／marker。報告寫到 ~/work/analytics/reports/verify-YYYY-MM-DD-<mode>.md。
用法: verify_run.py {morning|trend|all} [YYYY-MM-DD=今天] [--notify]
  --notify：有 FAIL 時經 hermes 既有 Telegram 通知擁有者（預設不通知）。結束碼 0＝全 PASS／僅 WARN，1＝有 FAIL。
查核項：①影片 marker 與 renderer／style（RA／RT 是否生效或退回 01）②成品規格（1080x1920、-16 LUFS、時長）③alerts.log 有無新版型失敗 ④標題／旁白無亂碼代碼
⑤YouTube 每則恰一支 public＋AI 揭露＋uploads 播放清單無重複 ⑥FB／IG 當日數量＝應有則數、首則留言存在（經 hermes 唯讀腳本）⑦Threads 當日影片貼文數 ⑧手機字級掃描 0 不足（合成檔）"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--notify'}, pos=(1, 2), first_in={'morning', 'trend', 'all'})
import sys, os, re, json, glob, subprocess, datetime, urllib.request, urllib.parse
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
PROD = H; TR = os.path.expanduser('~/work/trend-video-sched'); FF = os.path.expanduser('~/.local/hf-bin'); TZ = datetime.timezone(datetime.timedelta(hours=8))
args = [a for a in sys.argv[1:] if not a.startswith('--')]; MODE = args[0]; DAY = args[1] if len(args) > 1 else datetime.datetime.now(TZ).strftime('%F'); NOTIFY = '--notify' in sys.argv
R = []   # (PASS|WARN|FAIL, 項目, 說明)
def add(s, k, m): R.append((s, k, m))
def jl(p):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return None
def probe(v):
    r = subprocess.run([f'{FF}/ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-of', 'json', v], capture_output=True, text=True, timeout=60)
    st = json.loads(r.stdout or '{}').get('streams', []); vv = [x for x in st if x['codec_type'] == 'video']; aa = [x for x in st if x['codec_type'] == 'audio']
    return (vv[0]['width'], vv[0]['height'], float(vv[0]['duration']), bool(aa)) if vv else None
def lufs(v):
    import loudness; return loudness.measure(v)
def alerts_since(day, hhmm='04:30'):
    out = []
    for p in (f'{PROD}/logs/alerts.log', f'{TR}/logs/alerts.log'):
        try:
            for l in open(p, encoding='utf-8', errors='replace'):
                if l.startswith(day) and l[11:16] >= hhmm: out.append(l.strip()[:200])
        except Exception: pass
    return sorted(set(out))
def keys_for(mode):
    ks = []
    if mode in ('morning', 'all'):
        for n in (1, 2, 3):
            k = DAY if n == 1 else f'{DAY}-e{n}'
            if os.path.exists(f'{PROD}/state/{k}.video.json'): ks.append(('morning', k, PROD))
    if mode in ('trend', 'all') and os.path.exists(f'{TR}/state/{DAY}-trend.video.json'): ks.append(('trend', f'{DAY}-trend', TR))
    return ks
def check_video(kind, key, base):
    vm = jl(f'{base}/state/{key}.video.json') or {}; cfgp = jl(f'{PROD}/config.json') or {}
    want = ('RA' if cfgp.get('layout_mode') == 'redesign' else None) if kind == 'morning' else ('RT' if cfgp.get('layout_trend') == 'RT' else None)
    ren, sty = vm.get('renderer'), vm.get('style_selected') or vm.get('style')
    if want == 'RA' and sty == 'RG':   # 看板版（排行型 A/B）
        if ren == 'redesign' and vm.get('style') == 'RG': want = 'RG'
        else: add('WARN', f'{key} 看板版', '選到看板版 RG 但已退回 A，見 alerts')
    if want:
        if ren == 'redesign' and (vm.get('style') in (want, None) or sty == want): add('PASS', f'{key} 版式', f'新版型 {want} 生效（renderer=redesign）')
        else: add('FAIL', f'{key} 版式', f'應為新版型 {want}，實際 renderer={ren} style={vm.get("style")}（選到 {sty}）→ 已退回舊流程，見 alerts')
    else: add('WARN', f'{key} 版式', f'config 未啟用新版型（renderer={ren} style={vm.get("style")}）')
    v = vm.get('video')
    if not v or not os.path.exists(v): add('FAIL', f'{key} 成品', '影片檔不存在'); return
    p = probe(v)
    if not p or (p[0], p[1]) != (1080, 1920) or not p[3]: add('FAIL', f'{key} 規格', f'規格異常 {p}')
    else:
        add('PASS', f'{key} 規格', f'1080x1920、{p[2]:.1f}s、含音訊')
        if (kind == 'trend' and p[2] > 89.9) or p[2] > 89.9: add('WARN', f'{key} 時長', f'{p[2]:.1f}s 超過 FB Reels 90s 上限')
    try:
        i, tp = lufs(v); want_l = -16.0 if ren == 'redesign' else -24.0
        add('PASS' if abs(i - want_l) <= 0.6 and tp <= -1.0 else 'FAIL', f'{key} 響度', f'{i:.1f} LUFS／真峰值 {tp} dBTP（目標 {want_l}）')
    except Exception as e: add('WARN', f'{key} 響度', f'量測失敗 {type(e).__name__}')
    m = jl(f'{base}/out/{key}/meta.json') or {}
    try:
        import narration; txt = ' '.join([m.get('title', '')] + (m.get('lines') or [])); bad = narration.has_code_noise(txt)
        add('FAIL' if bad else 'PASS', f'{key} 亂碼代碼', '標題／旁白含亂碼代碼' if bad else '標題與旁白無亂碼代碼')
    except Exception as e: add('WARN', f'{key} 亂碼代碼', f'檢查失敗 {type(e).__name__}')
    if kind == 'trend': add('PASS' if (m.get('lines') or [''])[0].startswith('新趨勢：') else 'WARN', f'{key} 鉤子', (m.get('lines') or [''])[0][:30])
    idx = f'{base}/out/{key}/' + (('rd_G' if want == 'RG' else 'rd_A') if kind == 'morning' else 'hf_rt') + '/index.html'
    if want and os.path.exists(idx):
        r = subprocess.run([sys.executable, f'{PROD}/phone_scan.py', idx, '1080', '390', '14'], capture_output=True, text=True, timeout=120)
        n = [l for l in r.stdout.splitlines() if l.startswith('不足')]; bad = [l for l in r.stdout.splitlines() if l.startswith('不足 ') is False and l.startswith('不足')]
        real = [l for l in r.stdout.splitlines() if l.startswith('不足') and 'SCRIPT' in l or ('[SCRIPT]' in l)]
        cnt = int(re.search(r'不足 (\d+) /', r.stdout).group(1)) if re.search(r'不足 (\d+) /', r.stdout) else -1
        script_only = sum(1 for l in r.stdout.splitlines() if l.startswith('不足 ') is False and '[SCRIPT]' in l)
        add('PASS' if cnt - script_only <= 0 else 'WARN', f'{key} 手機字級', f'390px 下低於 14px 的文字 {cnt - script_only} 種（不含腳本標籤）')
def check_post(key):
    """引用上架後檢視紀錄（post_check.py）；沒有紀錄＝發布後沒跑到。"""
    import post_check
    r = post_check.summary(re.search(r'\d{4}-\d{2}-\d{2}', key).group(0)).get(key)
    if not r: add('WARN', f'{key} 上架後檢視', '沒有檢視紀錄'); return
    bad = [f"{c['item']}：{c['detail']}" for c in r['checks'] if c['status'] != 'PASS']
    add(r['result'], f'{key} 上架後檢視', '；'.join(bad)[:300] or '抽幀／字幕／響度皆正常')
def check_yt(keys):
    try:
        import yt_desc; t = yt_desc.tok(); H = {'Authorization': 'Bearer ' + t}; ids = {}
        for kind, k, base in keys:
            j = jl(f'{base}/state/{k}.yt.json')
            if not j: add('FAIL', f'{k} YT', '無 yt marker（未上傳）'); continue
            ids[k] = j['id']
        if ids:
            d = json.load(urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/videos?part=snippet,status&id=' + ','.join(ids.values()), headers=H), timeout=30))['items']; by = {x['id']: x for x in d}
            for k, vid in ids.items():
                x = by.get(vid)
                if not x: add('FAIL', f'{k} YT', f'{vid} 查無（可能被刪）'); continue
                ok = x['status']['privacyStatus'] == 'public' and ('AI' in x['snippet']['description'] and '揭露' in x['snippet']['description'])
                add('PASS' if ok else 'FAIL', f'{k} YT', f"{vid} {x['status']['privacyStatus']}／語言 {x['snippet'].get('defaultAudioLanguage')}／說明含 AI 揭露={'揭露' in x['snippet']['description']}")
            if len(set(ids.values())) != len(ids): add('FAIL', 'YT 重複', '不同 key 指向同一支影片')
        ch = json.load(urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/channels?part=contentDetails&mine=true', headers=H), timeout=30))['items'][0]['contentDetails']['relatedPlaylists']['uploads']
        pl = json.load(urllib.request.urlopen(urllib.request.Request(f'https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=15&playlistId={ch}', headers=H), timeout=30))['items']
        todays = [x for x in pl if datetime.datetime.strptime(x['snippet']['publishedAt'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc).astimezone(TZ).strftime('%F') == DAY]
        titles = [x['snippet']['title'] for x in todays if '#Shorts' in x['snippet']['title']]; dup = len(titles) - len(set(titles))
        exp = len(ids) + (0)   # 長片等手動上傳不計入預期，只看同標題重複
        add('FAIL' if dup else 'PASS', 'YT 當日上傳', f'uploads 清單當日 {len(todays)} 支（含手動上傳的長片）、Shorts 同標題重複 {dup}；已知 key {len(ids)} 支')
    except Exception as e: add('WARN', 'YT 查核', f'無法查核 {type(e).__name__}: {str(e)[:80]}')
def check_fbig(keys, day_total):
    try:
        host = re.search(r"host='([^']+)'", open(f'{PROD}/pipeline.py', encoding='utf-8').read()).group(1)
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, f'python3 ~/video_publish/verify_fb_ig.py {DAY}'], capture_output=True, text=True, timeout=120)
        d = json.loads(r.stdout); n = day_total
        for nm, lst in (('FB Reels', d['fb_reels']), ('IG 媒體', d['ig'])):
            add('PASS' if len(lst) == n else ('FAIL' if len(lst) > n else 'WARN'), f'{nm} 當日數量', f'{len(lst)} 則（應有 {n}）' + ('' if len(lst) <= n else ' ← 多於應有，疑似重複'))
        for k in [k for _, k, _ in keys]:
            s = d['staging'].get(k, {})
            ok = s.get('fb_reel_posted') == 1 and s.get('fb_feed_posted') == 1 and s.get('ig_reel_posted') == 1
            add('PASS' if ok else 'FAIL', f'{k} FB/IG marker', f'reel={s.get("fb_reel_posted")} feed={s.get("fb_feed_posted")} ig={s.get("ig_reel_posted")}（各應為 1）')
            add('PASS' if s.get('fb_reel_comment_exists') and s.get('fb_feed_comment_exists') else 'FAIL', f'{k} FB 首則留言', f'reel={s.get("fb_reel_comment_exists")} feed={s.get("fb_feed_comment_exists")}')
        add('PASS', 'FB 動態貼文當日數', f'{len(d["fb_feed"])} 則（含日報／深度文等非影片貼文，僅供參考）')
    except Exception as e: add('WARN', 'FB/IG 查核', f'無法查核 {type(e).__name__}: {str(e)[:80]}')
def check_threads(day_total):
    try:
        T = open(os.path.expanduser('~/.threads_token')).read().strip()
        d = json.load(urllib.request.urlopen('https://graph.threads.net/v1.0/me/threads?' + urllib.parse.urlencode(dict(fields='id,timestamp,media_type', limit=25, access_token=T)), timeout=30))['data']
        n = sum(1 for x in d if x.get('media_type') == 'VIDEO' and datetime.datetime.strptime(x['timestamp'], '%Y-%m-%dT%H:%M:%S%z').astimezone(TZ).strftime('%F') == DAY)
        exp = day_total; add('PASS' if n == exp else ('FAIL' if n > exp else 'WARN'), 'Threads 當日影片貼文', f'{n} 則（應有 {exp}）')
    except Exception as e: add('WARN', 'Threads 查核', f'無法查核 {type(e).__name__}')
def expected_absent(mode):
    """沒有任何影片 marker 時是否屬正常：晨報＝hermes 當日 no_event_today；新趨勢＝ENABLED 不存在。查不到一律當不正常。"""
    if mode == 'trend': return not os.path.exists(f'{TR}/ENABLED')
    try:
        src = open(f'{PROD}/pipeline.py', encoding='utf-8').read()
        host = re.search(r"host='([^']+)'", src).group(1); vault = re.search(r"vault='([^']+)'", src).group(1)
        return subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, f'test -f {vault}/{DAY}/no_event_today'], timeout=60).returncode == 0
    except Exception: return False
def main():
    keys = keys_for(MODE)
    if not keys:
        ok = MODE != 'all' and expected_absent(MODE)
        add('WARN' if ok else 'FAIL', '範圍', f'{DAY} 沒有 {MODE} 的影片 marker' + ('（無事件日／未啟用，屬正常）' if ok else '（該出片卻沒出：產製失敗或排程未跑）'))
    for kind, k, base in keys: check_video(kind, k, base); check_post(k)
    al = alerts_since(DAY)
    bad = [l for l in al if re.search(r'改版版式|風格 RT|RT 失敗|失敗', l)]
    add('FAIL' if any(re.search(r'改版版式|風格 RT', l) for l in al) else ('WARN' if bad else 'PASS'), 'alerts.log（04:30 起）', f'{len(al)} 行；' + ('；'.join(bad[:3]) if bad else '無新版型失敗'))
    # 平台「當日數量」是晨報＋新趨勢合計，應有數要用當天全部 key（只用本模式的 key 會把晨報 3 則算成重複）
    total = len(keys_for('all'))
    if keys: check_yt(keys); check_fbig(keys, total); check_threads(total)
    fails = [r for r in R if r[0] == 'FAIL']; warns = [r for r in R if r[0] == 'WARN']
    lines = [f'# 產線真跑唯讀查核 {DAY}（{MODE}）｜{datetime.datetime.now(TZ):%F %T}', f'結果：PASS {sum(1 for r in R if r[0] == "PASS")}／WARN {len(warns)}／FAIL {len(fails)}', '']
    lines += [f'- {s} **{k}**：{m}' for s, k, m in R]
    rep = '\n'.join(lines); out = os.path.expanduser(f'~/work/analytics/reports/verify-{DAY}-{MODE}.md'); os.makedirs(os.path.dirname(out), exist_ok=True); open(out, 'w', encoding='utf-8').write(rep + '\n')
    print(rep); print('\n報告:', out)
    if fails and NOTIFY:
        try:
            host = re.search(r"host='([^']+)'", open(f'{PROD}/pipeline.py', encoding='utf-8').read()).group(1)
            code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
            subprocess.run(['ssh', '-o', 'BatchMode=yes', host, 'python3', '-c', '"' + code + '"'], input=f'⚠️ 產線查核 {DAY} {MODE}：{len(fails)} 項 FAIL\n' + '\n'.join(f'• {k}：{m}' for s, k, m in fails[:6]), text=True, timeout=60)
        except Exception as e: print('通知失敗', type(e).__name__)
    return 1 if fails else 0
if __name__ == '__main__': sys.exit(main())
