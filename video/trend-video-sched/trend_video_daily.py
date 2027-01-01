#!/usr/bin/env python3 -I
"""每日下午新趨勢影音（opuscar 四章節、A 版固定音色），**發布版**（使用者 2026-12-20 決定不等影子校準直接發）。
- 啟用開關：同目錄 ENABLED 檔（刪除＝停用）；無 ENABLED 且無 --force → 退出 0。--no-publish 只產片不發。
- 步驟：取件(hermes 唯讀) → 內容檢查（fallback/過短不發）→ 影子門檻紀錄(不擋) → 旁白 → TTS → composition → 渲染 → 驗證(≤90s 才合 FB Reels) → YT Shorts → FB Reels＋FB 動態連 YT。
- 所有 marker/staging 以 KEY=DATE-trend 為鍵，與每日影音（03:40，key=DATE）完全分離：state/KEY.video.json、KEY.yt.json、hermes staging/KEY/{fb_reel_posted,fb_feed_posted}.txt。
- 失敗只寫 logs/alerts.log（並附記每日產線 alerts.log），不影響其他產線；已發的步驟靠 marker 不重發。
用法：trend_video_daily.py [DATE] [--force] [--no-publish] [--stop-after fetch|lines|tts]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--force', '--no-publish'}, value_flags={'--stop-after'}, pos=(0, 1), pos_re=[r'\d{4}-\d{2}-\d{2}'])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, json, re, subprocess, time, shutil, glob, wave
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
HOME = os.path.expanduser('~'); PROD = f'{HOME}/work/impact-radar-video'; HF = f'{HOME}/work/impact-radar-video-hyperframes'; HC = f'{HOME}/hf-home'
HOST = 'HERMES_USER@HERMES_HOST'; RAWDIR = '/home/HERMES_USER/my_knowledge_vault/new_trend_analysis'
BM = f'{HOME}/work/tts-env/bm'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', HOST]
args = [a for a in sys.argv[1:] if not a.startswith('--')]; FORCE = '--force' in sys.argv
STOP = sys.argv[sys.argv.index('--stop-after') + 1] if '--stop-after' in sys.argv else ''
if STOP in args: args.remove(STOP)
DATE = args[0] if args else time.strftime('%Y-%m-%d')
KEY = f'{DATE}-trend'; WD = f'{HERE}/out/{KEY}'; NOPUB = '--no-publish' in sys.argv; os.makedirs(f'{HERE}/state', exist_ok=True); os.makedirs(f'{HERE}/logs', exist_ok=True)
STATE = f'{HERE}/state/{KEY}.json'; SITE = 'https://impact-radar.mingeliu.workers.dev'
def log(m): print(f'[{time.strftime("%H:%M:%S")}] {m}', flush=True)
def alert(m):
    line = f'{time.strftime("%F %T")} [ALERT] {KEY} 新趨勢影音: {m}\n'
    for p in (f'{HERE}/logs/alerts.log', f'{PROD}/logs/alerts.log'):
        try: open(p, 'a').write(line)
        except Exception: pass
    log('ALERT ' + m)
def st(**kw):
    d = json.load(open(STATE)) if os.path.exists(STATE) else {}; d.update(kw, ts=time.strftime('%FT%T')); json.dump(d, open(STATE, 'w'), ensure_ascii=False, indent=1)
def run(cmd, **kw): return subprocess.run(cmd, capture_output=True, text=True, **kw)

def fetch():
    r = run(SSH + [f'ls {RAWDIR}/{DATE}/01_raw_*.txt 2>/dev/null | head -1'], timeout=60)
    f = r.stdout.strip()
    if not f: return None
    os.makedirs(WD, exist_ok=True); raw = f'{WD}/01_raw_trend.txt'
    r = run(SSH + [f'cat "{f}"'], timeout=60)
    if r.returncode or len(r.stdout) < 1000: raise RuntimeError('取件失敗或內容過短')
    open(raw, 'w', encoding='utf-8').write(r.stdout); return raw

def fit_len(L, R, limit=87.0):
    """TTS 後實測總長 > limit（FB Reels 上限 90s）→ 由第四章往前捨棄各章第二句（連同其 wav），重新編號到 wav_fit/。回傳 (L, R, wav_dir, total)。"""
    import opusvideo as O, subtext as ST, wave
    gp = ST.gaps(L, 'v2', {a for a, _ in R['chapters']})   # 2027-01-01：依內容分級的停頓會比固定 GAP 長，取兩者較長者估總長
    def dur(k):
        w = wave.open(f'{WD}/wav/{k:04d}.wav'); x, _ = ST.stretch(w.readframes(w.getnframes()), L[k], 'v2'); return max(w.getnframes() / w.getframerate() + O.GAP, len(x) / 2 / w.getframerate() + gp[k])
    d = [dur(k) for k in range(len(L))]; keep = list(range(len(L))); ch = [tuple(c) for c in R['chapters']]
    for c in (3, 2, 1, 0):
        if sum(d[k] for k in keep) <= limit: break
        a, b = ch[c]
        if b > a and b in keep: keep.remove(b); ch[c] = (a, a)
    tot = sum(d[k] for k in keep)
    if len(keep) == len(L): return L, R, f'{WD}/wav', tot
    m = {o: n for n, o in enumerate(keep)}; shutil.rmtree(f'{WD}/wav_fit', ignore_errors=True); os.makedirs(f'{WD}/wav_fit')
    for o, n in m.items(): shutil.copyfile(f'{WD}/wav/{o:04d}.wav', f'{WD}/wav_fit/{n:04d}.wav')
    R2 = dict(R); R2['chapters'] = [(m[a], m[a] if a == b else m[b]) for a, b in ch]; R2['disc'] = m[R['disc']]; R2['hook'] = m[R['hook']]; R2['leads'] = {m[k]: v for k, v in R.get('leads', {}).items()}
    log(f'旁白過長，捨棄 {len(L) - len(keep)} 句第二句，總長 {tot:.1f}s'); return [L[k] for k in keep], R2, f'{WD}/wav_fit', tot

def trend_meta(t, L, R=None):
    import urllib.request
    link = f'{SITE}/trend/{DATE}'
    try: ok = urllib.request.urlopen(urllib.request.Request(link, headers={'User-Agent': 'Mozilla/5.0'}), timeout=15).status == 200
    except Exception: ok = False
    if not ok: link = f'{SITE}/trend/'
    import trendnarr, narration
    topic = t['topic'].strip(); topic_zh = trendnarr.trend_title(t) or narration.zh(topic); title = f'新趨勢：{topic_zh}'
    if len(title) > 88: title = title[:87] + '…'
    title += ' #Shorts'
    hook = L[0].replace('今日新趨勢：', '', 1).replace('新趨勢：', '', 1)
    src = f'（原題：{topic}）' if topic_zh != topic else ''
    follow = (R or {}).get('follow', '')
    desc = (f'{hook}{src}\n\n' + '｜'.join(R_NAMES(t)) + f'\n\n完整報告：{link}\n\n' + (f'{follow}\n\n' if follow else '') +
            '【AI 揭露】本影片文稿由 AI 彙整後生成，旁白為 AI 合成語音（BlueMagpie TTS），畫面為程式自動合成。\n'
            '【免責聲明】內容僅供資訊參考，不構成投資建議。\n\n#Shorts #新趨勢 #全球衝擊雷達')
    return dict(title=title, description=desc, link=link, tags=['Shorts', '新趨勢', '全球衝擊雷達'], event_title=topic_zh, topic_zh=topic_zh, lines=L, follow=follow, follow_variant=(R or {}).get('follow_variant', 'none'))
def R_NAMES(t): return [s[1] for s in t['sections']]

def pick_style():
    """與晨報同一份 config.json／同日同風格；任何問題回 01。"""
    try:
        sys.path.insert(0, PROD); import style_registry
        _cfg = json.load(open(f'{PROD}/config.json'))
        if _cfg.get('layout_trend') == 'RT': return 'RT'   # 2026-12-27：移除 layout_trend 即回到風格輪替
        return style_registry.pick(DATE, _cfg)
    except Exception as e: alert(f'風格挑選失敗，用 01: {type(e).__name__}: {e}'); return '01'

def render(L, R, meta, wavd, tmp, style):
    """composition → HyperFrames 渲染 → 驗證，成功回傳旁白總秒數。"""
    if style == 'RT':   # 2026-12-27 新趨勢專用版式（手機可讀）；config.json 的 layout_trend 開關，失敗由 main 退回 01
        sys.path.insert(0, HERE); sys.path.insert(0, PROD); import redesign_trend
        return redesign_trend.make(L, R, meta, wavd, tmp, WD, DATE)
    import trendvideo
    shutil.rmtree(f'{WD}/hf', ignore_errors=True); total = trendvideo.build(L, R, meta, wavd, f'{WD}/hf', f'{HF}/assets', style)
    if os.path.exists(tmp): os.remove(tmp)
    env = dict(os.environ, HYPERFRAMES_CACHE_DIR=f'{HC}/cache', XDG_CACHE_HOME=f'{HC}/xdg', HYPERFRAMES_BROWSER_PATH=f'{HC}/pw/chromium-1260/chrome-linux-arm64/chrome', PATH=f'{HF}/node/bin:{HOME}/.local/hf-bin:/usr/bin:/bin')
    cli = os.path.realpath(f'{HF}/node_modules/.bin/hyperframes')
    r = run(['systemd-run', '--user', '--scope', '--quiet', '-u', f'trendvideo-render-{DATE}', '-p', 'MemoryMax=6G', '-p', 'MemorySwapMax=0', '-p', 'RuntimeMaxSec=900',
             f'{HF}/node/bin/node', cli, 'render', f'{WD}/hf', '-o', tmp, '-q', 'looks', '--quiet'], cwd=f'{WD}/hf', env=env, timeout=960)
    run(['systemctl', '--user', 'kill', '--signal=SIGKILL', f'trendvideo-render-{DATE}.scope'])
    if r.returncode: raise RuntimeError(f'渲染失敗 rc={r.returncode}: {(r.stdout + r.stderr)[-300:]}')
    # 驗證：1080x1920、影音俱全、時長與旁白差 ≤0.6s
    p = json.loads(run([f'{HOME}/.local/hf-bin/ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-of', 'json', tmp]).stdout)['streams']
    v = [s for s in p if s['codec_type'] == 'video']; a = [s for s in p if s['codec_type'] == 'audio']; bad = []
    if not v or (v[0]['width'], v[0]['height']) != (1080, 1920): bad.append('解析度')
    if not a: bad.append('無音訊')
    if v and abs(float(v[0]['duration']) - total) > 0.6: bad.append('時長')
    if bad: raise RuntimeError(f'成品驗證不過: {bad}')
    return total

def publish():
    """YT → FB（Reels＋動態連 YT）。各步驟獨立：一步失敗只 alert，不影響下一步與其他產線；各自 marker 防重複。"""
    vm = json.load(open(f'{HERE}/state/{KEY}.video.json'))
    if vm['seconds'] > 89: alert(f'影片 {vm["seconds"]}s 超過 FB Reels 90 秒上限，FB 步驟會被拒（YT 仍上傳）')
    bad = 0
    for name, cmd in (('YT', [sys.executable, '-I', f'{HERE}/yt_upload.py', KEY]), ('FB', [sys.executable, '-I', f'{HERE}/fb_video.py', KEY, '--publish'])):
        env = dict(os.environ, **({'FB_VIDEO_CONFIRM': 'yes-publish'} if name == 'FB' else {}))
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=env)
            log(f'{name} rc={r.returncode} {(r.stdout + r.stderr).strip()[-400:]}')
            if r.returncode: alert(f'{name} 發布步驟失敗 rc={r.returncode}: {(r.stdout + r.stderr).strip()[-200:]}'); bad += 1
        except Exception as e: alert(f'{name} 發布例外 {type(e).__name__}: {e}'); bad += 1
    try:  # Threads + IG Reels（config.json social_mode: off(預設)/dry/publish）；失敗只 alert
        sp = os.path.expanduser('~/work/social-publish/social_publish.py')
        if json.load(open(f'{HERE}/config.json')).get('social_mode', 'off') != 'off' and os.path.exists(sp):
            r = subprocess.run([sys.executable, '-I', sp, HERE, KEY, '--publish'], capture_output=True, text=True, timeout=3000, env=dict(os.environ, SOCIAL_CONFIRM='yes-publish'))
            log(f'SOCIAL rc={r.returncode} {(r.stdout + r.stderr).strip()[-400:]}')
            if r.returncode: alert(f'SOCIAL(Threads/IG) 步驟失敗 rc={r.returncode}'); bad += 1
    except Exception as e: alert(f'SOCIAL 步驟例外 {type(e).__name__}: {e}'); bad += 1
    try:   # 2026-12-30 上架後逐支檢視（抽幀／字幕／響度）；異常告警，不影響發布結果
        sys.path.insert(0, PROD); import post_check; post_check.after_publish(KEY, log, alert)
    except Exception as e: alert(f'上架後檢視沒跑成 {type(e).__name__}: {e}')
    st(stage='published' if not bad else 'publish_partial', publish_failures=bad)
    return 0

def main():
    if not (os.path.exists(f'{HERE}/ENABLED') or FORCE): log('未啟用（無 ENABLED 檔、無 --force），不執行'); return 0
    import fcntl; lk = open(f'{HERE}/state/run.lock', 'w')
    try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: log('已有實例執行中，跳過'); return 0
    done_video = os.path.exists(STATE) and json.load(open(STATE)).get('stage') in ('done', 'published') and os.path.exists(f'{WD}/video_trend.mp4')
    if done_video and not FORCE:
        log('影片已產出（marker），只補發布步驟（各平台自有 marker 防重複）')
        return publish() if not NOPUB else 0
    st(stage='fetch'); raw = fetch()
    if not raw: log('hermes 今日無新趨勢分析檔，跳過'); st(stage='skip_no_raw'); alert('hermes 今日無新趨勢分析檔，不出片'); return 0
    txt = open(raw, encoding='utf-8').read()
    if 'O2 無回應' in txt or '由系統直接撰寫' in txt or len(txt.encode()) < 3000:
        st(stage='skip_bad_raw'); alert('分析檔為 fallback 內容或過短，不出片、不發布'); return 0
    import trend_page, trendnarr
    t = trend_page.parse_trend(raw); t['date'] = DATE; L, R = trendnarr.build(t)
    # 影子門檻（只記錄、不擋）：用與選題相同的評分器
    try:
        sys.path.insert(0, f'{HERE}/gate'); import trend_gate
        sc = trend_gate.score({'name': t['topic'], 'desc': '', 'source': t.get('source', '')}); st(gate=sc); log(f'門檻影子分數 total={sc["total"]} passed={sc["passed"]}（僅記錄）')
    except Exception as e: log(f'門檻略過: {e}')
    open(f'{WD}/lines.txt', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    meta = dict(roles=R, topic=t['topic'], date=t['date'], source=t['source'], url=t['url'], **trend_meta(t, L, R))
    import frame_words; frame_words.check(*L, meta['title'], meta['description'])   # 產出前掃描禁用框架字眼
    json.dump(meta, open(f'{WD}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    st(stage='lines', lines=len(L)); log(f'旁白 {len(L)} 句')
    if STOP in ('fetch', 'lines'): return 0
    # TTS（A 版固定音色；約 13 分、約 5GB RAM，systemd scope 限額）
    st(stage='tts')
    shutil.rmtree(f'{WD}/wav', ignore_errors=True)
    env = dict(os.environ, AF_FRONTEND_PYTHON=f'{BM}/venv6/bin/python')
    sys.path.insert(0, PROD); import voice_engine; bv2_ok = False
    if voice_engine.engine() == 'bv2':   # 2026-12-24 男聲（BertVITS2pp 克隆）；失敗 → 清空 wav 退回下方 BlueMagpie
        try:
            r0 = run(voice_engine.bv2_cmd('lines.txt', 'wav', 0), cwd=WD, timeout=2400)
            open(f'{WD}/synth_bv2.log', 'w').write(r0.stdout + r0.stderr)
            n0 = len(glob.glob(f'{WD}/wav/*.wav')); bv2_ok = (r0.returncode == 0 and n0 == len(L))
            if not bv2_ok: raise RuntimeError(f'BV2 rc={r0.returncode} wav={n0}/{len(L)}')
            log(f'男聲配音(BertVITS2pp)完成 {n0} 句')
        except Exception as e:
            alert(f'男聲(BertVITS2pp)配音失敗，退回 BlueMagpie: {type(e).__name__}: {e}'); shutil.rmtree(f'{WD}/wav', ignore_errors=True)
    r = bv2_ok or run(['systemd-run', '--user', '--scope', '--quiet', f'--setenv=AF_FRONTEND_PYTHON={BM}/venv6/bin/python', '--setenv=SYNTH_RATE=1.02', '--setenv=SYNTH_QC=1', '--setenv=SYNTH_QC_RETRY_TOTAL=4', '-p', 'MemoryMax=6500M', '-p', 'MemorySwapMax=0', '-p', 'RuntimeMaxSec=3000',
             f'{BM}/venv6/bin/python', f'{PROD}/synth_fixed.py', 'lines.txt', 'wav', '0'], cwd=WD, env=env, timeout=3100)
    if r is not True: open(f'{WD}/synth.log', 'w').write(r.stdout + r.stderr)
    n = len(glob.glob(f'{WD}/wav/*.wav'))
    if r is not True and (r.returncode or n != len(L)): raise RuntimeError(f'TTS 失敗 rc={r.returncode} wav={n}/{len(L)}')
    try:   # 2026-12-25：AI 揭露句依實際引擎改寫（原寫死 BlueMagpie）；失敗只 alert
        eng_used = 'bv2' if bv2_ok else 'bluemagpie'; voice_engine.mark_used(WD, eng_used)
        meta['description'] = voice_engine.fix_text(meta['description'], eng_used); json.dump(meta, open(f'{WD}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); log(f'揭露句依實際引擎={eng_used}')
    except Exception as e: alert(f'揭露句改寫失敗（meta 仍為預設 BlueMagpie 字樣）: {type(e).__name__}: {e}')
    if STOP == 'tts': return 0
    # composition + 渲染
    st(stage='render')
    sys.path.insert(0, PROD); L, R, wavd, _ = fit_len(L, R); meta['roles'] = R; meta['lines'] = L
    tmp = f'{WD}/video_trend.tmp.mp4'; out = f'{WD}/video_trend.mp4'
    picked = used = pick_style()
    try: total = render(L, R, meta, wavd, tmp, picked)
    except Exception as e:
        if picked == '01': raise
        alert(f'風格 {picked} 失敗，退回 01: {type(e).__name__}: {str(e)[:300]}'); used = '01'; total = render(L, R, meta, wavd, tmp, used)
    try:  # 響度統一 -24 LUFS（2026-12-21）；失敗只記錄、保留原檔
        import loudness; b4, af = loudness.normalize(tmp, -16.0 if used == 'RT' else loudness.TARGET); log(f'響度 {b4:.1f} → {af:.1f} LUFS')
    except Exception as e: log(f'[WARN] 響度統一失敗，保留原檔: {e}')
    os.replace(tmp, out)
    json.dump(dict(date=KEY, video=out, bytes=os.path.getsize(out), seconds=round(total, 1), topic=t['topic'], renderer='opuscar' if used == '01' else ('redesign' if used == 'RT' else 'theme'), style=used, style_selected=picked, made_at=time.strftime('%F %T')), open(f'{HERE}/state/{KEY}.video.json', 'w'), ensure_ascii=False, indent=1)
    json.dump(meta, open(f'{WD}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    st(stage='done', video=out, seconds=round(total, 1)); log(f'影片完成: {out} {total:.1f}s')
    return 0 if NOPUB else publish()

if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as e:
        alert(f'{type(e).__name__}: {str(e)[:300]}'); st(stage='failed', error=str(e)[:300]); sys.exit(1)
