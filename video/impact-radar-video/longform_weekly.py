#!/usr/bin/env python3
"""每週長片（outlier 選題庫）產線：取題 → 腳本（程式生成）→ 配音 → 渲染 → 上傳排程（週日 19:00 公開）→ API 回讀 → 佇列狀態。
用法: longform_weekly.py run|verify|status
  run    產製並上傳下一個週日場次（週六 timer）。同場次已有 uploaded/done 即跳過（防重複）。
  verify 回讀已排程影片；公開且通過才標 done；週日查無本週場次即告警。
防重複：上傳前寫 yt.json.intent；marker 寫不進回失敗＋告警；重跑先查自己頻道上傳清單（含 private／publishAt），
查到認領、查不到才上傳、回查失敗不上傳。跨週遺留的 intent 由 run 開頭先認領。
環境變數（僅供演練）：LONGFORM_STUB=ok|fail-produce|fail-memory|fail-upload（不產片、不上傳、不發 Telegram、不 commit；須同時指定 LONGFORM_QUEUE 為演練用副本）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 1), first_in={'run', 'verify', 'status'})
import datetime as dt, fcntl, glob, json, os, re, shutil, subprocess, sys, time, traceback, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.expanduser('~/work/social-publish'))
REPO = os.path.expanduser('~/work/repos/impact-radar'); REAL_QUEUE = f'{REPO}/docs/longform_queue.json'
QUEUE = os.environ.get('LONGFORM_QUEUE', REAL_QUEUE); STUB = os.environ.get('LONGFORM_STUB', '')
TZ = dt.timezone(dt.timedelta(hours=8)); MIN_SEC, MAX_SEC, LOW_WATER = 480, 720, 4
GENERATORS = ('calc_etf', 'combo', 'budget', 'versus', 'crossover')   # 數據型模板
OUT = f'{H}/out' if not STUB else os.path.dirname(os.path.abspath(QUEUE)) + '/out'
now = lambda: dt.datetime.now(TZ)

def log(s):
    line = f'{now():%F %T} {s}'; print(line, flush=True)
    if not STUB: os.makedirs(f'{H}/logs', exist_ok=True); open(f'{H}/logs/longform.log', 'a', encoding='utf-8').write(line + '\n')

def alert(msg):
    """既有 Telegram 通道（同 cred_watch：經 ssh 用 hermes 的 fb_token_tool.tg）。"""
    if STUB: print('[ALERT-STUB]', msg, flush=True); return
    log('[ALERT] ' + msg); open(f'{H}/logs/alerts.log', 'a', encoding='utf-8').write(f'{now():%F %T} [ALERT] longform {msg}\n')
    try:
        host = re.search(r"host='([^']+)'", open(f'{H}/pipeline.py', encoding='utf-8').read()).group(1)
        code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
        r = subprocess.run(['ssh', '-o', 'BatchMode=yes', host, 'python3', '-c', '"' + code + '"'], input='⚠️ 全球衝擊雷達・每週長片：\n' + msg, text=True, capture_output=True, timeout=90)
        log(f'Telegram rc={r.returncode} {r.stderr[-200:]}')
    except Exception as e: log(f'Telegram 送出失敗 {type(e).__name__}: {e}')

def load(): return json.load(open(QUEUE, encoding='utf-8'))
def save(q, why):
    tmp = QUEUE + '.tmp'; json.dump(q, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); os.replace(tmp, QUEUE)
    if STUB or QUEUE != REAL_QUEUE: return
    git = lambda *a: subprocess.run(['git', '-C', REPO, *a], capture_output=True, text=True, timeout=180)
    git('add', 'docs/longform_queue.json')
    if git('diff', '--cached', '--quiet', '--', 'docs/longform_queue.json').returncode == 0: return
    r = git('commit', '-m', f'data: longform queue {why}\n\nCo-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>', '--', 'docs/longform_queue.json')
    for c in (('pull', '-q', '--rebase', '--autostash', 'origin', 'main'), ('push', '-q', 'origin', 'main')):
        if r.returncode == 0: r = git(*c)
    if r.returncode: alert(f'佇列已寫入本機但 commit/push 失敗：{(r.stderr or r.stdout)[-200:]}')

def producible(it):
    if it['status'] != 'pending' or it.get('lane') != 'long': return False
    g = it.get('generator')
    return g in GENERATORS or (g == 'decode' and len(it.get('facts') or []) >= 6)

def pick(q):
    """模式一試算型與模式四解碼型交替，其次模式二、五；只挑有模板／素材可自動產製者；同級依 rank。"""
    done = [i for i in q['items'] if i.get('publish_date') and i['status'] in ('uploaded', 'done')]
    last = max(done, key=lambda i: i['publish_date'])['mode'] if done else 4
    order = ([4, 1] if last == 1 else [1, 4]) + [2, 5]
    c = [i for i in q['items'] if producible(i)]
    c.sort(key=lambda i: (order.index(i['mode']) if i['mode'] in order else 9, i.get('priority', 999), i['rank']))
    return c[0] if c else None

def next_slot(t):
    d = t + dt.timedelta(days=(6 - t.weekday()) % 7); s = d.replace(hour=19, minute=0, second=0, microsecond=0)
    return s if s > t + dt.timedelta(minutes=30) or d.date() == t.date() else s + dt.timedelta(days=7)

def check_low(q):
    n = sum(producible(i) for i in q['items']); raw = sum(i['status'] == 'pending' and i.get('lane') == 'long' for i in q['items'])
    if n < LOW_WATER: alert(f'可自動產製的長片題目只剩 {n} 支（<{LOW_WATER}；佇列 pending 長片題 {raw} 支，其餘缺模板或查證素材）。請補挖或補素材：docs/longform_queue.json')
    return n

# ---------------- 產製 ----------------
# 2027-01-02 起跑門檻按階段實際峰值（本機 11.6GB，常駐服務吃掉後平時可用約 6.4GB，舊的單一 6.5GB 永遠等不到）
NEED_GB = dict(配音=4.5, 渲染=3.0)
class MemoryShort(RuntimeError):
    """主機記憶體不足：與題目無關，不重試、不換題。"""

def mem_avail():
    return int(re.search(r'MemAvailable:\s+(\d+)', open('/proc/meminfo').read()).group(1)) / 1024 / 1024

def mem_wait(stage, tries=60):
    gb = NEED_GB[stage]
    for _ in range(tries):
        avail = mem_avail()
        if avail >= gb: return
        log(f'{stage}：可用記憶體 {avail:.1f}GB < {gb}，60 秒後再試'); time.sleep(60)
    raise MemoryShort(f'記憶體長時間不足（{stage}需 {gb}GB，可用 {avail:.1f}GB）')

def make_script(item, wd):
    if item['generator'] == 'calc_etf':
        import longform_calc; s = longform_calc.build(item['params'], today=now().date())
    elif item['generator'] == 'decode':
        import longform_decode; s = longform_decode.build(item)
    else:
        import longform_more; s = longform_more.build(item['generator'], item['params'], today=now().date())
    json.dump(s, open(f'{wd}/script.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); return s

def synth(s, wd):
    """BV2 男聲 A 韻律；失敗自動退 BlueMagpie 並寫 alerts.log（沿用 pipeline.synth_fixed）。"""
    import pipeline as P
    P.CFG['synth_timeout'] = 6 * 3600   # 長片句數多，BlueMagpie 退路很慢
    n = len(s['speech'])
    if os.path.exists(f'{wd}/voice_used.json') and all(os.path.exists(f'{wd}/wav/{k:04d}.wav') for k in range(n)) and open(f'{wd}/speech.txt', encoding='utf-8').read().split('\n')[:-1] == s['speech']:
        log('配音沿用既有 wav'); return
    open(f'{wd}/speech.txt', 'w', encoding='utf-8').write('\n'.join(s['speech']) + '\n')
    mem_wait('配音'); P.synth_fixed(list(s['speech']), wd)

def engine_of(wd): return json.load(open(f'{wd}/voice_used.json'))['engine']

def validate(wd):
    import pipeline as P
    r = subprocess.run([f"{P.CFG['hf_ffbin']}/ffprobe", '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-show_entries', 'format=duration', '-of', 'json', f'{wd}/video.mp4'], capture_output=True, text=True, timeout=120, check=True)
    j = json.loads(r.stdout); st = {x['codec_type']: x for x in j['streams']}; d = float(j['format']['duration'])
    if (st['video']['width'], st['video']['height']) != (1920, 1080): raise RuntimeError('解析度不是 1920x1080')
    if abs(float(st['video']['duration']) - float(st['audio']['duration'])) > 0.6: raise RuntimeError('音視訊長度不一致')
    if not MIN_SEC <= d <= MAX_SEC: raise RuntimeError(f'片長 {d:.0f}s 不在 {MIN_SEC}–{MAX_SEC}s')
    return d

def produce(item, wd):
    if STUB:
        if STUB == 'fail-produce': raise RuntimeError('stub: 產製失敗')
        if STUB == 'fail-memory': raise MemoryShort('stub: 記憶體不足')
        return dict(title=item['title'], lines=[], intro='', tags=[], sources=[], chapters=[], thumb=[])
    import longform_render
    s = make_script(item, wd) if not os.path.exists(f'{wd}/script.json') else json.load(open(f'{wd}/script.json', encoding='utf-8'))
    synth(s, wd)
    if not os.path.exists(f'{wd}/video.mp4'): mem_wait('渲染'); longform_render.render(wd, wd.rsplit('long-weekly-', 1)[1])
    try: d = validate(wd)
    except Exception: os.remove(f'{wd}/video.mp4'); raise
    try: longform_render.thumbnail(wd, s['thumb'])
    except Exception as e: log(f'縮圖產生失敗（不阻斷）{e}')
    log(f'成片 {d:.1f}s {wd}/video.mp4'); return s

# ---------------- YouTube ----------------
def api(path, data=None, method=None, headers=None, timeout=60):
    import yt_desc
    h = {'Authorization': 'Bearer ' + yt_desc.tok(), **(headers or {})}
    return urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/' + path, data, method=method, headers=h), timeout=timeout)

def get_video(vid):
    d = json.load(api(f'youtube/v3/videos?part=snippet,status,contentDetails,processingDetails&id={vid}'))
    return d['items'][0] if d.get('items') else None

def find_by_title(title):
    """防重複第二道：頻道最近 50 支上傳中已有同標題就沿用，不重傳。"""
    up = json.load(api('youtube/v3/channels?part=contentDetails&mine=true'))['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    for it in json.load(api(f'youtube/v3/playlistItems?part=snippet&maxResults=50&playlistId={up}'))['items']:
        if it['snippet']['title'] == title: return it['snippet']['resourceId']['videoId']

def yt_intent_find(it):
    import publish_intent as pi, yt_desc
    return pi.yt_find(yt_desc.tok(), it)

def save_yt_marker(mk, vid, it):
    """原子寫 yt.json 並清 intent；寫不進：alerts.log＋Telegram、保留 intent、丟例外（本次回失敗）。"""
    import publish_intent as pi
    if not pi.save_marker(mk, json.dumps(dict(id=vid, title=it['title'], publish_at=it['publish_at']), ensure_ascii=False), f'長片 {vid}', (f'{H}/logs/alerts.log',)):
        raise OSError(f'長片已上傳（{vid}）但 marker 寫入失敗')

def set_thumbnail(vid, wd):
    try:
        api(f'upload/youtube/v3/thumbnails/set?videoId={vid}', open(f'{wd}/thumb.png', 'rb').read(), 'POST', {'Content-Type': 'image/png'}, 120); log('縮圖已設定')
    except Exception as e: log(f'縮圖未設定（{getattr(e, "code", type(e).__name__)}），檔案保留 {wd}/thumb.png')

def recover(q, date):
    """其他場次遺留的 intent（上次結果不明、之後沒在同一場次重跑）：查到就認領進佇列，避免同題再傳一支。查不到平台丟例外。"""
    import publish_intent as pi
    for p in sorted(glob.glob(f'{OUT}/long-weekly-*/yt.json.intent')):
        mk = p[:-len('.intent')]; wd = os.path.dirname(mk); d = wd.rsplit('long-weekly-', 1)[1]
        if d == date: continue   # 本場次由 upload() 處理
        rank = json.load(open(f'{wd}/item.json'))['rank']; item = next(i for i in q['items'] if i['rank'] == rank)
        if item['status'] in ('uploaded', 'done'): os.remove(p); continue
        it = pi.read_intent(mk)
        vid = json.load(open(mk))['id'] if os.path.exists(mk) else yt_intent_find(it)
        if not vid: log(f'{d} 場次遺留的上傳紀錄：頻道上沒有該影片，清除'); os.remove(p); continue
        save_yt_marker(mk, vid, it)
        item.update(status='uploaded', video_id=vid, title=it['title'], publish_at=it['publish_at'], publish_date=d); item.pop('last_error', None)
        save(q, f'recovered #{rank} {vid}'); alert(f'{d} 場次上次結果不明的上傳已認領 https://youtu.be/{vid}（#{rank}），請確認公開狀態')

def description(s, wd, date):
    import longform_render, platform_copy, voice_engine
    _, durs = longform_render.durations(wd, len(s['lines']))
    ch = '\n'.join(f'{int(t) // 60:02d}:{int(t) % 60:02d} {n}' for t, n in longform_render.chapters_at(s, durs))
    lp = platform_copy.utm('https://impact-radar.mingeliu.workers.dev/etf-calendar/go/yt/', 'yt', 'longform_desc', f'weekly-{date}')
    return (f"{s['intro']}\n\n章節\n{ch}\n\n📊 免費下載｜台股高股息 ETF 除息行事曆＋配息試算表：\n{lp}\n\n資料來源\n" + '\n'.join('・' + x for x in s['sources']) +
            f"\n\n【AI 揭露】本影片文稿與畫面由程式自動產生，{voice_engine.disclosure(engine_of(wd))}。\n【免責聲明】僅整理公開資料供資訊參考與試算，不構成任何投資建議；過去配息不代表未來，投資請自行評估風險。\n\n#台股 #ETF #高股息 #全球衝擊雷達")

def upload(s, wd, slot, date):
    mk = f'{wd}/yt.json'
    if os.path.exists(mk): return json.load(open(mk))['id']
    if STUB:
        if STUB == 'fail-upload': raise RuntimeError('stub: 上傳失敗')
        json.dump(dict(id='STUBVIDEOID'), open(mk, 'w')); return 'STUBVIDEOID'
    title = s['title']; desc = description(s, wd, date); assert len(title) <= 100 and len(desc) < 5000
    open(f'{wd}/description.txt', 'w', encoding='utf-8').write(desc)
    import publish_intent as pi
    it = pi.read_intent(mk)   # 讀不到／壞掉丟例外＝不上傳
    vid = it and yt_intent_find(it)   # 回查失敗丟例外＝不上傳
    if vid: log(f'上次上傳已在頻道上（{vid}），認領不重傳')
    else:
        vid = find_by_title(title); it = dict(title=title, publish_at=slot.isoformat())
        if vid: log(f'頻道已有同標題影片 {vid}，沿用不重傳')
    if not vid:
        status = dict(selfDeclaredMadeForKids=False, containsSyntheticMedia=True)
        if slot > now() + dt.timedelta(minutes=15): status.update(privacyStatus='private', publishAt=slot.isoformat())
        else: status.update(privacyStatus='public')
        body = dict(snippet=dict(title=title, description=desc, tags=s['tags'], categoryId='25', defaultLanguage='zh-TW', defaultAudioLanguage='zh-TW'), status=status)
        size = os.path.getsize(f'{wd}/video.mp4')
        init = api('upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', json.dumps(body).encode(), 'POST',
                   {'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)})
        pi.write_intent(mk, **it)   # 寫不進丟例外＝不上傳
        r = json.load(urllib.request.urlopen(urllib.request.Request(init.headers['Location'], open(f'{wd}/video.mp4', 'rb').read(), method='PUT', headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)}), timeout=1800))
        vid = r['id']
    save_yt_marker(mk, vid, it)
    log(f'UPLOADED https://youtu.be/{vid}')
    set_thumbnail(vid, wd)
    return vid

def iso_secs(s):
    m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', s or '') ; return sum(int(v or 0) * k for v, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0

def readback(vid, title, slot, wait=0):
    """回傳 (狀態 'public'|'scheduled', 回讀摘要)；不合格丟例外。"""
    if STUB: return 'scheduled', dict(id=vid)
    end = time.time() + wait
    while True:
        v = get_video(vid)
        if v is None: raise RuntimeError(f'API 查無影片 {vid}')
        sec = iso_secs(v['contentDetails'].get('duration'))
        if sec or time.time() >= end: break
        time.sleep(60)
    st = v['status']
    info = dict(id=vid, title=v['snippet']['title'], seconds=sec, privacy=st.get('privacyStatus'), publishAt=st.get('publishAt'), upload=st.get('uploadStatus'),
                containsSyntheticMedia=st.get('containsSyntheticMedia'), ai_disclosure_in_desc='【AI 揭露】' in v['snippet']['description'], processing=v.get('processingDetails', {}).get('processingStatus'))
    log(f'API 回讀 {json.dumps(info, ensure_ascii=False)}')
    bad = []
    if info['title'] != title: bad.append('標題不符')
    if sec < MIN_SEC: bad.append(f'時長 {sec}s < {MIN_SEC}')
    if st.get('uploadStatus') in ('failed', 'rejected', 'deleted'): bad.append('uploadStatus ' + st['uploadStatus'])
    if not info['ai_disclosure_in_desc']: bad.append('說明缺 AI 揭露')
    if st.get('containsSyntheticMedia') is False: bad.append('containsSyntheticMedia=false')
    if st.get('privacyStatus') == 'public': state = 'public'
    elif st.get('publishAt') and dt.datetime.fromisoformat(st['publishAt'].replace('Z', '+00:00')) == slot and slot > now() - dt.timedelta(minutes=10): state = 'scheduled'
    else: state = None; bad.append(f"公開狀態/排程不符 {st.get('privacyStatus')} {st.get('publishAt')}")
    if bad: raise RuntimeError('回讀未通過: ' + '、'.join(bad))
    return state, info

def twice(name, fn):
    for i in (1, 2):
        try: return fn()
        except MemoryShort: raise
        except Exception as e:
            log(f'{name} 第 {i} 次失敗: {type(e).__name__}: {str(e)[:300]}\n{traceback.format_exc()[-800:]}')
            if i == 2: raise RuntimeError(f'{name} 重試後仍失敗: {type(e).__name__}: {str(e)[:250]}')
            time.sleep(1 if STUB else 120)

def attempt(q, item, wd, date):
    """取題並產製；回傳腳本。同一場次記 publish_date。"""
    if os.path.exists(f'{wd}/item.json') and json.load(open(f'{wd}/item.json'))['rank'] != item['rank']:
        if os.path.exists(f'{wd}/yt.json.intent'): raise RuntimeError(f'{wd} 有結果不明的上傳紀錄，不清除工作目錄（先到頻道確認）')
        shutil.rmtree(wd)
    os.makedirs(wd, exist_ok=True); json.dump(dict(rank=item['rank']), open(f'{wd}/item.json', 'w'))
    log(f'{date} 取題 #{item["rank"]} 模式{item["mode"]} {item["title"]}')
    item['publish_date'] = date; save(q, f'start #{item["rank"]} {date}')
    return twice('產製', lambda: produce(item, wd))

def run():
    q = load(); slot = next_slot(now()); date = f'{slot:%F}'
    if not STUB:
        try: recover(q, date)
        except Exception as e: alert(f'{date} 場次中止：先前場次的上傳結果不明且回查／認領失敗：{type(e).__name__}: {str(e)[:250]}'); return 1
    hit = [i for i in q['items'] if i.get('publish_date') == date and i['status'] in ('uploaded', 'done')]
    if hit: log(f'{date} 場次已有 #{hit[0]["rank"]} {hit[0]["status"]} {hit[0].get("video_id")}，跳過（防重複）'); return 0
    started = [i for i in q['items'] if i.get('publish_date') == date and i['status'] == 'pending']
    item = started[0] if started else pick(q)
    if not item: alert(f'{date} 場次無可產製題目，本週長片缺席。'); return 1
    wd = f'{OUT}/long-weekly-{date}'
    try:
        try: s = attempt(q, item, wd, date)
        except MemoryShort: raise   # 主機問題：保留本場次題目，排除後重跑沿用
        except Exception as e:   # 查證不過／產製失敗：不上這題，改取下一題，避免整週缺片
            if os.path.exists(f'{wd}/yt.json.intent'): raise   # 這題可能已傳上去，不換題
            item.update(last_error=str(e)[:300], publish_date=None); save(q, f'skip #{item["rank"]}')
            rest = dict(q, items=[i for i in q['items'] if i is not item]); nxt = pick(rest)
            if not nxt: item['publish_date'] = date; raise
            alert(f'{date} 場次 #{item["rank"]} 產製失敗，改用 #{nxt["rank"]}：{str(e)[:200]}')
            item = nxt; s = attempt(q, item, wd, date)
        vid = twice('上傳', lambda: upload(s, wd, slot, date))
        item.update(video_id=vid, title=s['title'], publish_at=slot.isoformat()); save(q, f'uploaded-unverified #{item["rank"]}')
        state, info = twice('回讀驗證', lambda: readback(vid, s['title'], slot, wait=2400))
    except Exception as e:
        item['last_error'] = str(e)[:300]; save(q, f'failed #{item["rank"]}')
        alert(f'{date} 場次失敗（#{item["rank"]}）：{str(e)[:300]}；佇列未標完成。手動重跑：longform_weekly.py run'); check_low(q); return 1
    item.update(status='done' if state == 'public' else 'uploaded', readback=info); item.pop('last_error', None)
    save(q, f'{item["status"]} #{item["rank"]} {vid}'); log(f'完成 {item["status"]} https://youtu.be/{vid} 公開時間 {slot.isoformat()}')
    if not STUB:   # 2026-12-30 上架後檢視（抽幀／字幕／響度）；異常告警，不影響本場次結果
        try:
            import post_check; post_check.after_publish(f'long-weekly-{date}', log, alert)
        except Exception as e: alert(f'上架後檢視沒跑成 {type(e).__name__}: {e}')
    check_low(q); return 0

def verify():
    q = load(); t = now(); rc = 0
    for it in [i for i in q['items'] if i['status'] == 'uploaded']:
        slot = dt.datetime.fromisoformat(it['publish_at'])
        try:
            state, info = readback(it['video_id'], it['title'], slot)
            if state == 'public': it.update(status='done', readback=info); save(q, f'done #{it["rank"]}')
        except Exception as e: rc = 1; alert(f'{it["publish_date"]} 場次回讀異常（{it.get("video_id")}）：{e}')
    if t.weekday() == 6 and not any(i.get('publish_date') == f'{t:%F}' and i['status'] in ('uploaded', 'done') for i in q['items']):
        rc = 1; alert(f'今天（{t:%F}）19:00 場次尚無已上傳影片，請查 logs/longform.log；手動：longform_weekly.py run')
    return rc

if __name__ == '__main__':
    if STUB and QUEUE == REAL_QUEUE: sys.exit('演練模式必須指定 LONGFORM_QUEUE 副本')
    cmd = sys.argv[1]
    if cmd == 'status':
        q = load(); n = pick(q); print('可產製', sum(producible(i) for i in q['items']), '下一支', n and (n['rank'], n['title']), '場次', next_slot(now()).isoformat()); sys.exit(0)
    lk = open((f'{H}/state/longform.lock' if not STUB else QUEUE + '.lock'), 'w')
    try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: log('已有長片實例執行中，跳過'); sys.exit(0)
    try: sys.exit(run() if cmd == 'run' else verify())
    except SystemExit: raise
    except Exception as e: alert(f'{cmd} 未預期例外 {type(e).__name__}: {str(e)[:300]}'); raise
