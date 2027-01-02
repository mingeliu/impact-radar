#!/usr/bin/env python3
"""impact-radar 每日影音產線（claude-a1）。
流程: 取件(hermes 唯讀) → 組旁白 → BlueMagpie 配音 → 合成 mp4 → marker → (YT 上傳 / FB dry-run)
用法: pipeline.py [--date YYYY-MM-DD] [--force] [--no-publish]
結果碼: 0 完成或正常跳過；1 失敗(已寫 logs/alerts.log)。無事件日(hermes 無該日 04_final)跳過。
防重複: state/DATE.video.json 存在即跳過(--force 覆寫)。同時只允許一個實例(flock)。"""
import argparse, fcntl, json, os, re, shutil, subprocess, sys, time, hashlib
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser('~')
CFG = dict(host='HERMES_USER@HERMES_HOST',
           vault='/home/HERMES_USER/my_knowledge_vault/global_impact_radar',
           bm_py=f'{HOME}/work/tts-env/bm/venv6/bin/python', bm_synth=f'{HOME}/work/tts-env/bm/repo/scripts/synth.py',
           mem_max='6500M', synth_timeout=3600, yt_oauth=f'{HOME}/.yt_oauth.json',
           # HyperFrames 動態版（使用者 2026-12-19 核准為預設；失敗自動退回靜態版 mkvideo.py）。路徑全寫死，不依賴互動 shell 環境
           hf_enabled=True, hf_dir=f'{HOME}/work/impact-radar-video-hyperframes', hf_timeout=900, hf_mem='6G',
           hf_ffbin=f'{HOME}/.local/hf-bin', hf_cache=f'{HOME}/hf-home',
           hf_chromium=f'{HOME}/hf-home/pw/chromium-1260/chrome-linux-arm64/chrome',
           # Opuscar 風格版（2026-12-20 模板化；風格 inspired by Lemo-Opuscar news-package，見 CREDITS-opuscar.md）。順序：opuscar → HyperFrames → 靜態。
           # 預設關閉：驗收全過並經核准後，才在 config.json 設 "opus_enabled": true。還原＝config.json 設 false 或移除該鍵
           opus_enabled=False, opus_timeout=900, opus_mem='6G',
           # 固定音色配音（2026-12-20 使用者核准 A 版：固定 voice 向量 + rate1.0 + 響度正規化 + 去股票代碼）。失敗寫 alerts.log 並退回現行逐句配音。
           # 還原＝config.json 設 "voice_fix": false，或 cp pipeline.py.bak-20261220-voicefix pipeline.py
           voice_fix=True,
           # 風格輪替（2026-12-23；見 style_registry.py）。預設關閉＝一律 01（現行 opuscar）。指定單一風格用 style_fixed: "05"
           style_rotation=False, style_fixed=None)
CFG.update(json.load(open(f'{HERE}/config.json')) if os.path.exists(f'{HERE}/config.json') else {})
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', CFG['host']]
os.makedirs(f'{HERE}/logs', exist_ok=True); os.makedirs(f'{HERE}/state', exist_ok=True)

def log(msg, f='pipeline.log'):
    line = f"{datetime.now():%F %T} {msg}"; print(line, flush=True)
    open(f'{HERE}/logs/{f}', 'a', encoding='utf-8').write(line + '\n')

def alert(date, msg):
    """告警留痕：alerts.log（外送通知不在此做，避免動憑證；由人/其他機制讀此檔）。"""
    log(f'[ALERT] {date} {msg}', 'alerts.log'); log(f'[ALERT] {msg}')

def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)

def fetch(date, wd):
    """取 hermes 該日 04_final 與 hero；回傳 (04_final, hero) 路徑，無事件回 None。"""
    src = f"{CFG['vault']}/{date}"
    r = subprocess.run(SSH + [f'test -s {src}/04_final.txt && echo Y || echo N'], capture_output=True, text=True, timeout=60)
    if r.returncode != 0: raise RuntimeError(f'ssh 失敗: {r.stderr.strip()[:200]}')
    if r.stdout.strip() != 'Y': return None
    os.makedirs(wd, exist_ok=True)
    run(['scp', '-q', '-o', 'BatchMode=yes', f"{CFG['host']}:{src}/04_final.txt", f'{wd}/04_final.txt'], timeout=120)
    ls = subprocess.run(SSH + [f"ls -t {CFG['vault']}/site/assets/hero_{date}_*.png 2>/dev/null | head -1"], capture_output=True, text=True, timeout=60).stdout.strip()
    if not ls: raise RuntimeError(f'hermes 找不到 hero_{date}_*.png')
    run(['scp', '-q', '-o', 'BatchMode=yes', f"{CFG['host']}:{ls}", f'{wd}/hero.png'], timeout=120)
    return f'{wd}/04_final.txt', f'{wd}/hero.png'

def synth(lines, wd):
    """逐段續跑：BlueMagpie 遇 G2P 不支援字元會中止，該句升級嚴格清理(level2)後從該句續跑。"""
    sys.path.insert(0, HERE); import narration
    wav = f'{wd}/wav'; os.makedirs(wav, exist_ok=True)
    level = {}; done = len([f for f in os.listdir(wav) if f.endswith('.wav')])
    t0 = time.time(); tries = 0
    while done < len(lines):
        tries += 1
        if tries > len(lines) + 3: raise RuntimeError('配音重試過多')
        pend = lines[done:]
        tmp = f'{wd}/wav_tmp'; shutil.rmtree(tmp, ignore_errors=True)
        pf = f'{wd}/pending.txt'; open(pf, 'w', encoding='utf-8').write('\n'.join(pend) + '\n')
        cmd = ['systemd-run', '--user', '--scope', '--quiet', f"--setenv=AF_FRONTEND_PYTHON={CFG['bm_py']}", '-p', f"MemoryMax={CFG['mem_max']}", '-p', 'MemorySwapMax=0',
               CFG['bm_py'], CFG['bm_synth'], '-f', pf, '-O', tmp, '--device', 'cpu', '--seed', '0']
        log(f'配音 從第 {done} 句續跑，剩 {len(pend)} 句')
        with open(f'{wd}/synth.log', 'a') as lf:
            r = subprocess.run(cmd, stdout=lf, stderr=lf, timeout=CFG['synth_timeout'], cwd=os.path.dirname(CFG['bm_synth']))
        got = sorted(f for f in os.listdir(tmp)) if os.path.isdir(tmp) else []
        for f in got: os.replace(f'{tmp}/{f}', f'{wav}/{done + int(f[:4]):04d}.wav')
        done += len(got)
        if r.returncode == 0 and done >= len(lines): break
        bad = done
        if bad >= len(lines): break
        lv = level.get(bad, 1) + 1
        if lv > 2: raise RuntimeError(f'第 {bad} 句配音失敗(已升級清理仍失敗): {lines[bad]}')
        log(f'第 {bad} 句配音失敗(rc={r.returncode})，升級清理後重試'); level[bad] = lv
        lines[bad] = narration.sanitize(lines[bad], 2)
    log(f'配音完成 {done} 句，{time.time()-t0:.0f}s')
    return lines

CODE_PAREN = re.compile(r'[（(]\d{4}[）)]')
UNIT_AFTER = '年月日億萬兆元美個檔家點％%人次台座張週天倍成多餘'   # 後面接這些字的 4 位數是金額／年份／數量，不是股號
def strip_codes(l, codes=None):
    """去括號內與緊鄰中文的股票代號（唸出來不自然，且全形括號會讓 G2P 中止）。
    codes＝本事件名單上的股號集合（只刪這些）；None＝沒有名單可查。金額／年份（後接單位）一律保留。
    2026-12-27 修：原本任何「中文＋4 位數」都刪，會把「超過中國的2895億」唸成「超過中國的億」。"""
    l = CODE_PAREN.sub('', l)
    def cut(m): return '' if codes is None or m.group(0) in codes else m.group(0)
    return re.sub(rf'(?<=[一-鿿])\d{{4}}(?![0-9.])(?![{UNIT_AFTER}])(?=[一-鿿，、；。])', cut, l)

def event_codes(wd):
    """wd/04_final.txt 第一則事件的股號集合；沒有檔案回 None。"""
    try:
        import hfvideo
        return set(hfvideo.stock_codes(open(f'{wd}/04_final.txt', encoding='utf-8').read()).values())
    except OSError: return None

def _disclose(wd, eng):
    """2026-12-25：AI 揭露句依實際引擎改寫 meta.json（YT 說明欄來源）；失敗只 alert，不擋產線。"""
    try:
        import voice_engine; voice_engine.mark_used(wd, eng)
        if os.path.exists(f'{wd}/meta.json'): log(f'揭露句依實際引擎={eng} 改寫 meta.json: {voice_engine.fix_meta(f"{wd}/meta.json", eng)}')
    except Exception as e: alert(wd, f'揭露句改寫失敗（meta 仍為預設 BlueMagpie 字樣）: {type(e).__name__}: {e}')

def synth_fixed(lines, wd):
    """固定音色配音：synth_fixed.py 第0句建 voice，後續沿用；某句失敗(G2P)→該句升級清理後以同一 voice 續跑。回傳去代碼後的 lines；任何無法完成 → 丟例外由呼叫端退回現行配音。"""
    sys.path.insert(0, HERE); import narration
    codes = event_codes(wd); lines = [strip_codes(l, codes) for l in lines]
    wav = f'{wd}/wav'; shutil.rmtree(wav, ignore_errors=True); os.makedirs(wav); vp = f'{wd}/voice.npy'
    if os.path.exists(vp): os.remove(vp)
    import voice_engine
    if voice_engine.engine() == 'bv2':   # 2026-12-24 男聲（BertVITS2pp 克隆，MIT）；任何失敗 → 清空 wav 退回下方 BlueMagpie（Apache-2.0）
        t0 = time.time()
        try:
            pf = f'{wd}/pending_bv2.txt'; open(pf, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
            with open(f'{wd}/synth_bv2.log', 'a') as lf:
                r = subprocess.run(voice_engine.bv2_cmd(pf, wav, 0), stdout=lf, stderr=lf, timeout=2400, cwd=HERE)
            n = len([f for f in os.listdir(wav) if f.endswith('.wav')])
            if r.returncode or n != len(lines): raise RuntimeError(f'BV2 rc={r.returncode} wav={n}/{len(lines)}')
            log(f'男聲配音(BertVITS2pp)完成 {n} 句，{time.time()-t0:.0f}s'); _disclose(wd, 'bv2'); return lines
        except Exception as e:
            alert(wd, f'男聲(BertVITS2pp)配音失敗，退回 BlueMagpie: {type(e).__name__}: {e}'); shutil.rmtree(wav, ignore_errors=True); os.makedirs(wav)
    done = 0; t0 = time.time(); level = {}
    for tries in range(len(lines) + 3):
        if done >= len(lines): break
        tmp = f'{wd}/wav_tmp'; shutil.rmtree(tmp, ignore_errors=True)
        pf = f'{wd}/pending.txt'; open(pf, 'w', encoding='utf-8').write('\n'.join(lines[done:]) + '\n')
        cmd = ['systemd-run', '--user', '--scope', '--quiet', f"--setenv=AF_FRONTEND_PYTHON={CFG['bm_py']}", '--setenv=SYNTH_RATE=1.02', '--setenv=SYNTH_QC=1', '--setenv=SYNTH_QC_RETRY_TOTAL=2',  # 2026-12-23：晨報同新趨勢 rate1.02+異常偵測重合成；每事件重合成上限 2（3 事件序列產製，須趕 07:10/07:25/07:40 發布）
               '-p', f"MemoryMax={CFG['mem_max']}", '-p', 'MemorySwapMax=0',
               CFG['bm_py'], f'{HERE}/synth_fixed.py', pf, tmp, str(done)] + ([vp] if done and os.path.exists(vp) else [])
        log(f'固定音色配音 從第 {done} 句續跑，剩 {len(lines) - done} 句')
        with open(f'{wd}/synth.log', 'a') as lf:
            r = subprocess.run(cmd, stdout=lf, stderr=lf, timeout=CFG['synth_timeout'], cwd=os.path.dirname(CFG['bm_synth']))
        got = sorted(os.listdir(tmp)) if os.path.isdir(tmp) else []
        for f in got: os.replace(f'{tmp}/{f}', f'{wav}/{done + int(f[:4]):04d}.wav')
        done += len(got)
        if r.returncode == 0 and done >= len(lines): break
        if done == 0 and not os.path.exists(vp): raise RuntimeError(f'第 0 句固定音色失敗 rc={r.returncode}')
        lv = level.get(done, 1) + 1
        if lv > 2: raise RuntimeError(f'第 {done} 句固定音色配音失敗(已升級清理): {lines[done]}')
        log(f'第 {done} 句固定音色配音失敗(rc={r.returncode})，升級清理後重試'); level[done] = lv; lines[done] = narration.sanitize(lines[done], 2)
    if done < len(lines) or len([f for f in os.listdir(wav) if f.endswith('.wav')]) != len(lines): raise RuntimeError(f'固定音色配音不完整 {done}/{len(lines)}')
    log(f'固定音色配音完成 {done} 句，{time.time()-t0:.0f}s'); _disclose(wd, 'bluemagpie')
    return lines

def hf_validate(video, total):
    """成品驗證：1080x1920、有視訊與音訊、兩者長度與旁白總長相差 <=0.6s、檔案 >200KB。回傳 None 表通過，否則原因字串。"""
    if not os.path.exists(video) or os.path.getsize(video) < 200_000: return '成品不存在或過小'
    r = subprocess.run([f"{CFG['hf_ffbin']}/ffprobe", '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-of', 'json', video], capture_output=True, text=True, timeout=60)
    if r.returncode: return f'ffprobe 失敗: {r.stderr[-200:]}'
    st = json.loads(r.stdout)['streams']; v = [x for x in st if x['codec_type'] == 'video']; a = [x for x in st if x['codec_type'] == 'audio']
    if not v or not a: return f'缺視訊或音訊串流 v={len(v)} a={len(a)}'
    if (v[0].get('width'), v[0].get('height')) != (1080, 1920): return f"解析度 {v[0].get('width')}x{v[0].get('height')}"
    for n, x in (('視訊', v[0]), ('音訊', a[0])):
        if abs(float(x['duration']) - total) > 0.6: return f"{n}長度 {x['duration']}s 與旁白 {total:.1f}s 不符"
    return None

def make_hf(wd, lines, date, out, style='hf'):
    """動態版：產 composition → systemd scope(MemoryMax/MemorySwapMax/RuntimeMaxSec) 渲染 → 驗證 → 原子換入 out。失敗丟例外（呼叫端退下一層）。
    style='hf' 用 hfvideo（通用版面）；style='opus' 用 opusvideo（深色新聞包裝）；style='sNN' 為輪替風格（style_themes），同一個渲染器與護欄。"""
    sys.path.insert(0, HERE)
    themed = re.fullmatch(r's(\d\d)', style)
    if style == 'opus': import opusvideo as mod   # 延後 import：opusvideo 有任何問題不影響 HyperFrames 層
    elif themed: import style_themes
    else: import hfvideo as mod
    build = (lambda *a: style_themes.build(themed.group(1), *a)) if themed else mod.build
    tmo, mem = (CFG['opus_timeout'], CFG['opus_mem']) if style == 'opus' or themed else (CFG['hf_timeout'], CFG['hf_mem'])
    hd = f'{wd}/{style}'; shutil.rmtree(hd, ignore_errors=True)
    total = build(lines, f'{wd}/wav', date, open(f'{wd}/04_final.txt', encoding='utf-8').read(), hd, f"{CFG['hf_dir']}/assets")
    import frame_words; frame_words.check_html(f'{hd}/index.html')
    import narration; narration.check_stocks(lines, open(f'{wd}/04_final.txt', encoding='utf-8').read())
    tmp = f'{wd}/video_{style}.mp4'
    if os.path.exists(tmp): os.remove(tmp)
    unit = f'hfrender-{style}-{date}-{os.getpid()}'
    env = dict(os.environ, HYPERFRAMES_CACHE_DIR=f"{CFG['hf_cache']}/cache", XDG_CACHE_HOME=f"{CFG['hf_cache']}/xdg", HYPERFRAMES_BROWSER_PATH=CFG['hf_chromium'],
               PATH=f"{CFG['hf_dir']}/node/bin:{CFG['hf_ffbin']}:/usr/bin:/bin")
    cli = os.path.realpath(f"{CFG['hf_dir']}/node_modules/.bin/hyperframes")
    cmd = ['systemd-run', '--user', '--scope', '--quiet', '-u', unit, '-p', f"MemoryMax={mem}", '-p', 'MemorySwapMax=0', '-p', f"RuntimeMaxSec={tmo}",
           f"{CFG['hf_dir']}/node/bin/node", cli, 'render', hd, '-o', tmp, '-q', 'looks', '--quiet']
    t0 = time.time(); log(f'動態版[{style}]渲染開始 unit={unit} timeout={tmo}s')
    with open(f'{wd}/{style}_render.log', 'w') as lf:
        try: r = subprocess.run(cmd, stdout=lf, stderr=lf, timeout=tmo + 30, env=env, cwd=hd)
        except subprocess.TimeoutExpired:
            subprocess.run(['systemctl', '--user', 'kill', '--signal=SIGKILL', f'{unit}.scope'], capture_output=True); raise RuntimeError('渲染逾時')
    subprocess.run(['systemctl', '--user', 'kill', '--signal=SIGKILL', f'{unit}.scope'], capture_output=True)  # 清殘留 chrome（scope 已結束則無作用）
    if r.returncode: raise RuntimeError(f'渲染失敗 rc={r.returncode}: {open(f"{wd}/{style}_render.log", errors="replace").read()[-300:]}')
    bad = hf_validate(tmp, total)
    if bad: raise RuntimeError(f'成品驗證不過: {bad}')
    os.replace(tmp, out); log(f'動態版[{style}]完成，渲染 {time.time()-t0:.0f}s')

def pick_style(date):
    """當日風格 id；註冊表任何問題一律回 01，不擋產線。"""
    try:
        if CFG.get('layout_mode') == 'redesign': return CFG.get('layout_morning', 'RA')   # 2026-12-26：固定欄目版式（取代 30 風格輪替；關閉＝config 移除 layout_mode）
        sys.path.insert(0, HERE); import style_registry
        return style_registry.pick(date, CFG)
    except Exception as e:
        alert(date, f'風格挑選失敗，用 01: {type(e).__name__}: {str(e)[:200]}'); return '01'

def board_for(key, title):
    """B 版「看板」只給 config 指定的排行型題目（key 與標題都要對得上）；回傳設定或 None。任何問題一律 None（走 A）。"""
    try:
        for c in CFG.get('layout_board', []):
            if c.get('key') == key and c.get('title_contains') and c['title_contains'] in title: return c
    except Exception as e: alert(key, f'看板版設定讀取失敗，走 A: {type(e).__name__}: {e}')
    return None

def make_video(wd, lines, hero, date, out, style='01', rank=None):
    """style 不是 01 時先渲染該風格（回傳 'theme'），失敗退回下列順序。
    順序：opuscar（若啟用）→ HyperFrames → 靜態版；任何一層失敗（例外、逾時、驗證不過）寫 alerts.log 並退下一層，確保當日有影片。回傳 'opuscar'、'hyperframes' 或 'static'。"""
    if style == 'RG':   # 2026-12-27 看板版（redesign_board.py，排行型 A/B）；任何失敗退 A 版
        try:
            sys.path.insert(0, HERE); import redesign_board; redesign_board.produce(wd, lines, date, out, rank); return 'board'
        except Exception as e:
            alert(date, f'看板版 RG 失敗，退回 A: {type(e).__name__}: {str(e)[:300]}')
            if os.path.exists(out): os.remove(out)
        style = 'RA'
    if style in ('RA', 'RB', 'RC'):   # 2026-12-26 版式改版（redesign.py）；失敗退回下列舊流程（01 opuscar → …）
        try:
            sys.path.insert(0, HERE); import redesign; redesign.make(wd, lines, date, out, style[1]); return 'redesign'
        except Exception as e:
            alert(date, f'改版版式 {style} 失敗，退回 01: {type(e).__name__}: {str(e)[:300]}')
            if os.path.exists(out): os.remove(out)
        style = '01'
    if style != '01':
        try: make_hf(wd, lines, date, out, f's{style}'); return 'theme'
        except Exception as e:
            alert(date, f'風格 {style} 失敗，退回 01: {type(e).__name__}: {str(e)[:300]}')
            if os.path.exists(out): os.remove(out)
    if CFG.get('opus_enabled'):
        try: make_hf(wd, lines, date, out, 'opus'); return 'opuscar'
        except Exception as e:
            alert(date, f'opuscar 版失敗，退回 HyperFrames: {type(e).__name__}: {str(e)[:300]}')
            if os.path.exists(out): os.remove(out)
    if CFG.get('hf_enabled'):
        try: make_hf(wd, lines, date, out); return 'hyperframes'
        except Exception as e:
            alert(date, f'動態版失敗，退回靜態版: {type(e).__name__}: {str(e)[:300]}')
            if os.path.exists(out): os.remove(out)
    r = subprocess.run([f'{HERE}/venv/bin/python', '-I', f'{HERE}/mkvideo.py', f'{wd}/lines.txt', f'{wd}/wav', hero, out, f'{wd}/frames'], capture_output=True, text=True, timeout=900)
    if r.returncode: raise RuntimeError(f'合成失敗: {r.stderr[-300:]}')
    log(r.stdout.strip()); shutil.rmtree(f'{wd}/frames', ignore_errors=True); return 'static'

def publish_all(date):
    fb_pub = CFG.get('fb_mode') == 'publish'  # 使用者 2026-12-19 核准真發；config.json 改回 dry-run 即停
    for name, cmd in (('YT', [sys.executable, '-I', f'{HERE}/yt_upload.py', date]), ('FB', [sys.executable, '-I', f'{HERE}/fb_video.py', date] + (['--publish'] if fb_pub else []))):
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=dict(os.environ, **({'FB_VIDEO_CONFIRM': 'yes-publish'} if fb_pub and name == 'FB' else {})))
        log(f'{name} rc={r.returncode} {(r.stdout + r.stderr).strip()[-300:]}')
        if r.returncode: alert(date, f'{name} 發布步驟失敗 rc={r.returncode}')
    # Threads + IG Reels（2026-12-20 加；config.json social_mode: off(預設)/dry/publish；失敗只 alert，不影響其他步驟）
    try:
        sp = os.path.expanduser('~/work/social-publish/social_publish.py')
        if CFG.get('social_mode', 'off') != 'off' and os.path.exists(sp):
            r = subprocess.run([sys.executable, '-I', sp, HERE, date, '--publish'], capture_output=True, text=True, timeout=3000, env=dict(os.environ, SOCIAL_CONFIRM='yes-publish'))
            log(f'SOCIAL rc={r.returncode} {(r.stdout + r.stderr).strip()[-300:]}')
            if r.returncode: alert(date, f'SOCIAL(Threads/IG) 步驟失敗 rc={r.returncode}')
    except Exception as e: alert(date, f'SOCIAL 步驟例外 {type(e).__name__}: {e}')
    try:   # 2026-12-30 上架後逐支檢視（抽幀／字幕／響度）；異常告警，不影響發布結果
        sys.path.insert(0, HERE); import post_check; post_check.after_publish(date, log, lambda m: alert(date, m))
    except Exception as e: alert(date, f'上架後檢視沒跑成 {type(e).__name__}: {e}')

MAX_EVENTS = 3  # 2026-12-21 使用者定案：晨報最多 3 則事件各做一支影音（事件不足只做實際則數）

def keyof(date, n):
    """事件 1 沿用 KEY=DATE（相容既有 marker／staging），事件 n>=2 為 DATE-e{n}。"""
    return date if n == 1 else f'{date}-e{n}'

def produce(date, n, text, hero, force):
    """產第 n 則事件的影片；成功或已有 marker 回傳 True，失敗回傳 False（已 alert，不擋其他則）。"""
    key = keyof(date, n); marker = f'{HERE}/state/{key}.video.json'
    if os.path.exists(marker) and not force: log(f'{key} 已產過影片(marker)，跳過'); return True
    wd = f'{HERE}/out/{key}'; t0 = time.time()
    try:
        import narration
        os.makedirs(wd, exist_ok=True)
        if n == 1:
            ftext = text
        else:
            ftext = narration.relabel_single(narration.events(text)[n - 1]); shutil.copy(hero, f'{wd}/hero.png')
        open(f'{wd}/04_final.txt', 'w', encoding='utf-8').write(ftext)
        p, lines = narration.build(ftext)
        m = narration.meta(p, date, lines); m['key'] = key; m['event_no'] = n
        import frame_words; frame_words.check(*lines, m['title'], m['description'])   # 產出前掃描禁用框架字眼
        narration.check_stocks(lines, ftext)   # 名單只准個股
        json.dump(m, open(f'{wd}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if force: shutil.rmtree(f'{wd}/wav', ignore_errors=True)
        if CFG.get('voice_fix'):
            try: lines = synth_fixed(list(lines), wd)
            except Exception as e:
                alert(key, f'固定音色配音失敗，退回現行配音: {type(e).__name__}: {e}'); shutil.rmtree(f'{wd}/wav', ignore_errors=True); lines = synth(lines, wd)
        else: lines = synth(lines, wd)
        open(f'{wd}/lines.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
        out = f'{wd}/video.mp4'
        picked = pick_style(date)
        board = board_for(key, p['title']) if picked == 'RA' else None
        if board: picked = 'RG'
        renderer = make_video(wd, lines, f'{wd}/hero.png', date, out, picked, rank=(board or {}).get('rank'))
        used = picked if renderer in ('theme', 'redesign') else ('01' if renderer == 'opuscar' else None)
        if renderer == 'board': renderer, used = 'redesign', 'RG'
        elif renderer == 'redesign' and picked == 'RG': used = 'RA'   # 看板版失敗退回 A：layout 欄位記實際版式   # HyperFrames／靜態版不屬任何風格
        try:  # 響度統一 -24 LUFS（2026-12-21）；失敗 alert、保留原檔
            import loudness; b4, af = loudness.normalize(out, -16.0 if renderer == 'redesign' else loudness.TARGET); log(f'[{key}] 響度 {b4:.1f} → {af:.1f} LUFS')
        except Exception as e: alert(key, f'響度統一失敗，保留原檔: {e}')
        sha = hashlib.sha256(open(out, 'rb').read()).hexdigest()
        info = dict(date=key, video=out, bytes=os.path.getsize(out), sha256=sha, event=p['title'], renderer=renderer, style=used, style_selected=picked, made_at=f'{datetime.now():%F %T}', secs=round(time.time()-t0))
        json.dump(info, open(marker, 'w'), ensure_ascii=False, indent=1)
        log(f'完成 [{key}][{renderer}][style={used}] {out} {info["bytes"]}B 耗時 {info["secs"]}s'); return True
    except Exception as e:
        alert(key, f'影片產線失敗(第{n}則): {type(e).__name__}: {e}'); return False

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', default=f'{datetime.now():%F}'); ap.add_argument('--force', action='store_true')
    ap.add_argument('--no-publish', action='store_true')
    ap.add_argument('--publish-only', action='store_true', help='只發布既有影片（07:10/07:25/07:40 三個 timer，各帶 --event N），不重產')
    ap.add_argument('--event', type=int, default=1, help='第幾則事件（1~3；publish-only 用）'); a = ap.parse_args(); date = a.date
    if a.publish_only:
        key = keyof(date, a.event)
        pl = open(f'{HERE}/state/publish.lock', 'w')  # 與產製鎖分開：發布不被產製擋住，三則發布也互不擋（各自不同時刻）
        try: fcntl.flock(pl, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: log('已有發布實例執行中，跳過'); return 0
        if not os.path.exists(f'{HERE}/state/{key}.video.json'):
            log(f'{key} publish-only：無影片 marker（該日事件不足、無事件日，或產製失敗——失敗已於 06:00 告警）'); return 0
        log(f'{key} publish-only 開始'); publish_all(key); return 0
    lock = open(f'{HERE}/state/run.lock', 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: log('已有實例執行中，跳過'); return 0
    try:
        wd = f'{HERE}/out/{date}'
        got = fetch(date, wd)
        if got is None: log(f'{date} hermes 無 04_final（無事件日），跳過'); return 0
        sys.path.insert(0, HERE); import narration
        text = open(got[0], encoding='utf-8').read()
        total = len(narration.events(text)); cnt = max(1, min(MAX_EVENTS, total))
        log(f'{date} 事件數（去重後）{total}，產製 {cnt} 則')
    except Exception as e:
        alert(date, f'取件失敗: {type(e).__name__}: {e}'); return 1
    rc = 0
    for n in range(1, cnt + 1):
        ok = produce(date, n, text, got[1], a.force)
        if not ok: rc = 1
        elif not a.no_publish: publish_all(keyof(date, n))
    return rc

if __name__ == '__main__': sys.exit(main())
