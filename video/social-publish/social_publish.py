#!/usr/bin/env python3 -I
"""Threads + IG Reels 程式化發布（晨報與新趨勢兩條影音共用）。
用法: social_publish.py BASE_DIR KEY [--publish] [--probe-container]
  BASE_DIR = 影音產線目錄（含 config.json、state/KEY.video.json、out/KEY/meta.json）；KEY = DATE 或 DATE-trend
模式（BASE_DIR/config.json 的 social_mode）：未設或 off → 直接略過；dry → 只唯讀檢查；publish → 真發
真發需同時：social_mode=publish ＋ --publish ＋ env SOCIAL_CONFIRM=yes-publish，缺一即 dry-run。
憑證：Threads token 在 ~/.threads_token（本機）；IG 用 hermes ~/.env 的粉專 token（只在 hermes 執行）；GitHub 走 gh 登入。皆不輸出。
公開網址：把影片推到 mingeliu/impact-radar 的孤兒分支 media（每次單一 commit、強制覆蓋；發完清空），
  取 https://raw.githubusercontent.com/mingeliu/impact-radar/media/KEY.mp4。
2026-12-28 流量方案（BASE_DIR/config.json 開關）：threads_question＝另發一則提問文（只發當天的 KEY）；ig_package＝IG 版影片前 3 秒蓋字卡；ig_trial＝試驗 Reel（帳號不合格會退回一般 Reel；預設關）
各平台獨立、marker 防重複（state/KEY.threads.json、KEY.threads_q.json、KEY.ig.json）；發布前寫 .intent、重跑先回查平台（publish_intent.py）；任何失敗只寫 alerts.log（marker 寫入失敗另發 Telegram），回傳碼 0/1 由呼叫端當 alert。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--publish', '--probe-container'}, value_flags={'--input'}, pos=(2, 2))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, json, time, base64, subprocess, urllib.request, urllib.parse, urllib.error
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__)); H = 'HERMES_USER@HERMES_HOST'; RD = 'video_publish'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', H]
REPO = 'mingeliu/impact-radar'; BR = 'media'; TB = 'https://graph.threads.net/v1.0/'
BASE = os.path.abspath(sys.argv[1]); KEY = sys.argv[2]; PUB = '--publish' in sys.argv
def log(m, f='social.log'):
    l = f'{datetime.now():%F %T} [{KEY}] {m}'; print(l); open(f'{HERE}/logs/{f}', 'a').write(l + '\n')
def alert(m):
    for p in (f'{HERE}/logs/alerts.log', f'{BASE}/logs/alerts.log'):
        try: open(p, 'a').write(f'{datetime.now():%F %T} [ALERT] [social {KEY}] {m}\n')
        except OSError: pass
    log('[ALERT] ' + m)
def sh(cmd, **kw): return subprocess.run(cmd, capture_output=True, text=True, **kw)
def tok(): return open(os.path.expanduser('~/.threads_token')).read().strip()
def tcall(m, path, **p):
    t = tok(); p['access_token'] = t; q = urllib.parse.urlencode(p)
    req = urllib.request.Request(TB + path + ('?' + q if m == 'GET' else ''), data=q.encode() if m == 'POST' else None, method=m)
    try: return json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e: raise RuntimeError(f'Threads HTTP {e.code} {e.read()[:300].decode(errors="replace").replace(t, "***")}')
def load():
    vm = json.load(open(f'{BASE}/state/{KEY}.video.json')); meta = json.load(open(f'{BASE}/out/{KEY}/meta.json', encoding='utf-8'))
    ym = f'{BASE}/state/{KEY}.yt.json'; yt = 'https://youtu.be/' + json.load(open(ym))['id'] if os.path.exists(ym) else None
    secs = vm.get('seconds')
    if not secs:
        r = sh([os.path.expanduser('~/.local/hf-bin/ffprobe'), '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', vm['video']])
        try: secs = round(float(r.stdout.strip()), 1)
        except ValueError: secs = None
    return vm['video'], secs, meta, yt
def texts(meta, yt):
    """Threads / IG 文案由 platform_copy 分版產生（失敗則退回舊版通用文案）"""
    try:
        sys.path.insert(0, HERE); import platform_copy
        return platform_copy.threads(meta, KEY, yt)['text'], platform_copy.ig(meta, KEY)
    except Exception as e:
        log(f'platform_copy 失敗，退回通用文案: {e}')
        title = meta['title'].replace(' #Shorts', ''); link = meta['link']; ai = '【AI 揭露】文稿與旁白由 AI 生成，僅供資訊參考，非投資建議。'
        return f'{title}\n\n完整報告：{link}\n{ai}'[:500], dict(caption=f'{title}\n\n完整報告：{link}\n{ai}', cover_text=None)
def make_cover(cover_text, out):
    """封面圖 1080x1920 JPEG（Chrome headless 截圖＋ffmpeg 轉 jpg）；新趨勢深藍青、晨報黑金，與影片配色一致"""
    import glob
    ch = glob.glob(os.path.expanduser('~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell'))[0]
    trend = KEY.endswith('-trend'); bg, fg, ac = ('#0A1020', '#EAF2FF', '#22D3EE') if trend else ('#121417', '#F4F1E8', '#F2CF1D')
    l1, l2 = (cover_text + ['', ''])[:2]
    html = f'''<html><body style="margin:0;width:1080px;height:1920px;background:{bg};font-family:'Noto Sans CJK TC',sans-serif;color:{fg};display:flex;flex-direction:column;justify-content:center;padding:0 90px;box-sizing:border-box">
<div style="font-size:42px;letter-spacing:6px;color:{ac};margin-bottom:60px">{'NEW TREND · 新趨勢' if trend else '全球衝擊雷達 · 台股'}</div>
<div style="font-size:{(lambda m: min(130, max(64, int(900 / (m + 0.4)) // 4 * 4)) if '<br>' in l1 else (130 if m <= 8 else (96 if m <= 9 else 78)))(max(len(x) for x in l1.split('<br>')))}px;font-weight:900;line-height:1.25;color:{ac};text-wrap:balance;word-break:keep-all;line-break:strict">{l1}</div>
<div style="font-size:{72 if len(l2) <= 14 else 56}px;font-weight:700;line-height:1.4;margin-top:50px;text-wrap:balance;word-break:keep-all;line-break:strict">{l2}</div>
<div style="height:10px;width:220px;background:{ac};margin-top:70px"></div></body></html>'''
    h = out + '.html'; open(h, 'w', encoding='utf-8').write(html)
    r = sh([ch, '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--window-size=1080,1920', '--virtual-time-budget=2000', f'--screenshot={out}.png', 'file://' + h], timeout=60)
    r = sh([os.path.expanduser('~/.local/hf-bin/ffmpeg'), '-y', '-loglevel', 'error', '-i', out + '.png', '-q:v', '3', out], timeout=60)
    if r.returncode or not os.path.exists(out): raise RuntimeError('封面產生失敗 ' + r.stderr[-200:])
    return out
# ---- 公開網址 ----
def gh(*a, inp=None):
    r = subprocess.run(['gh', 'api', *a], input=inp, capture_output=True, text=True, timeout=600)
    if r.returncode: raise RuntimeError(f'gh api {a[0]} rc={r.returncode} {r.stderr[-300:]}')
    return json.loads(r.stdout) if r.stdout.strip() else {}
def host_check():
    r = gh(f'repos/{REPO}'); ok = r.get('permissions', {}).get('push') and not r.get('private')
    return f'repo 公開={not r.get("private")} 可推={bool(r.get("permissions", {}).get("push"))}', bool(ok)
def make_ig_video(video, card):
    """IG 版：前 3 秒在字幕帶上方蓋字卡（結論大字＋一個數字），音軌原樣。失敗丟例外（呼叫端用原片）。"""
    import glob, html as H_
    head, num, unit = card
    ch = glob.glob(os.path.expanduser('~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell'))[0]
    parts = [p for p in head.replace('，', '，\n').replace('——', '——\n').split('\n') if p]
    size = max(64, min(104, int(940 / max(len(p) for p in parts))))
    count = f'<div style="margin-top:36px;color:#ff8a1f;font-weight:900;line-height:1"><span style="font-size:300px">{H_.escape(num)}</span><span style="font-size:80px;color:#fff;margin-left:20px">{H_.escape(unit)}</span></div>' if num else ''
    doc = f'''<html><body style="margin:0;width:1080px;height:880px;overflow:hidden;background:#0a1630;color:#fff;font-family:'Noto Sans CJK TC',sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;border-bottom:12px solid #ff8a1f;box-sizing:border-box">
<div style="font-size:{size}px;font-weight:900;line-height:1.3;padding:0 60px">{"<br>".join(H_.escape(p) for p in parts)}</div>
{count}</body></html>'''
    base = f'{HERE}/logs/igcard_{KEY}'; open(base + '.html', 'w', encoding='utf-8').write(doc)
    sh([ch, '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--window-size=1080,880', '--virtual-time-budget=2000', f'--screenshot={base}.png', 'file://' + base + '.html'], timeout=60)
    ff = os.path.expanduser('~/.local/hf-bin/ffmpeg'); out = f'{HERE}/logs/ig_{KEY}.mp4'
    r = sh([ff, '-y', '-loglevel', 'error', '-i', video, '-i', base + '.png', '-filter_complex', "[0:v][1:v]overlay=0:250:enable='lt(t,3)',format=yuv420p[v]",
            '-map', '[v]', '-map', '0:a', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-c:a', 'copy', '-movflags', '+faststart', out], timeout=900)
    if r.returncode: raise RuntimeError('ffmpeg ' + r.stderr[-200:])
    def probe(f):
        j = json.loads(sh([os.path.expanduser('~/.local/hf-bin/ffprobe'), '-v', 'error', '-show_entries', 'stream=codec_type,width,height:format=duration', '-of', 'json', f]).stdout)
        v = [x for x in j['streams'] if x['codec_type'] == 'video'][0]
        return v['width'], v['height'], float(j['format']['duration']), any(x['codec_type'] == 'audio' for x in j['streams'])
    a, b = probe(video), probe(out)
    if b[:2] != (1080, 1920) or abs(a[2] - b[2]) > 0.3 or not b[3] or os.path.getsize(out) > 100_000_000: raise RuntimeError(f'IG 版規格不符 {b}（原片 {a}）')
    return out
def intent_lib():
    sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video')); import publish_intent
    return publish_intent
LOGS = (f'{HERE}/logs/alerts.log', f'{BASE}/logs/alerts.log')
def threads_marker(mk, pid, what, **extra):
    if not intent_lib().save_marker(mk, json.dumps(dict(id=pid, key=KEY, at=f'{datetime.now():%F %T}', **extra), ensure_ascii=False), f'{what} {KEY}（{pid or "ID 未知"}）', LOGS):
        raise RuntimeError(f'{what} marker 寫入失敗')
    return True
def threads_reconcile(mk):
    """上次結果不明（有 intent 無 marker）時回查。回 (已發布, 貼文ID, 可沿用的 container)；查不到平台丟例外（呼叫端不得發）。"""
    pi = intent_lib(); it = pi.read_intent(mk)
    if not it: return False, None, None
    for x in tcall('GET', 'me/threads', fields='id,text,timestamp', limit=50)['data']:
        if pi.same(x.get('text'), it['text']) and pi.since(x['timestamp'], it): return True, x['id'], None
    s = tcall('GET', it['cid'], fields='status,error_message').get('status')
    if s == 'PUBLISHED': return True, '', None
    return False, None, None if s in ('ERROR', 'EXPIRED') else it['cid']
def threads_question_publish(text):
    mk = f'{BASE}/state/{KEY}.threads_q.json'
    if os.path.exists(mk): log('Threads 提問文已發過(marker)，跳過'); return True
    posted, pid, cid = threads_reconcile(mk)
    if posted: log(f'Threads 提問文上次已發出（{pid or "ID 未知"}），認領不重發'); return threads_marker(mk, pid, 'Threads 提問文', text=text, is_question=True)
    if not cid: cid = tcall('POST', 'me/threads', media_type='TEXT', text=text)['id']
    for i in range(12):
        time.sleep(5); s = tcall('GET', cid, fields='status,error_message')
        if s.get('status') == 'FINISHED': break
        if s.get('status') == 'PUBLISHED': return threads_marker(mk, '', 'Threads 提問文', text=text, is_question=True)
        if s.get('status') in ('ERROR', 'EXPIRED'): raise RuntimeError(f'提問文 container {s}')
    intent_lib().write_intent(mk, text=text, cid=cid)
    r = tcall('POST', 'me/threads_publish', creation_id=cid)
    log(f'Threads 提問文已發布 {r["id"]}'); return threads_marker(mk, r['id'], 'Threads 提問文', text=text, is_question=True)
def host_put(video, cover=None, ig_video=None):
    ent = []
    for p, name in ((video, f'{KEY}.mp4'), (cover, f'{KEY}.jpg'), (ig_video, f'{KEY}-ig.mp4')):
        if p: ent.append(dict(path=name, mode='100644', type='blob', sha=gh(f'repos/{REPO}/git/blobs', '--input', '-', inp=json.dumps(dict(content=base64.b64encode(open(p, 'rb').read()).decode(), encoding='base64')))['sha']))
    tr = gh(f'repos/{REPO}/git/trees', '--input', '-', inp=json.dumps(dict(tree=ent)))['sha']
    cm = gh(f'repos/{REPO}/git/commits', '--input', '-', inp=json.dumps(dict(message=f'media {KEY}', tree=tr, parents=[])))['sha']
    try: gh(f'repos/{REPO}/git/refs/heads/{BR}', '-X', 'PATCH', '-f', f'sha={cm}', '-F', 'force=true')
    except RuntimeError: gh(f'repos/{REPO}/git/refs', '-f', f'ref=refs/heads/{BR}', '-f', f'sha={cm}')
    url = f'https://raw.githubusercontent.com/{REPO}/{BR}/{KEY}.mp4'
    for i in range(12):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'Range': 'bytes=0-99'}), timeout=20)
            if r.status in (200, 206): log(f'公開網址就緒 content-type={r.headers.get("Content-Type")}'); return url
        except Exception: pass
        time.sleep(5)
    raise RuntimeError('公開網址 60 秒內未就緒')
def host_clear():
    b = gh(f'repos/{REPO}/git/blobs', '--input', '-', inp=json.dumps(dict(content='media cache branch; videos are removed after publishing\n', encoding='utf-8')))['sha']
    tr = gh(f'repos/{REPO}/git/trees', '--input', '-', inp=json.dumps(dict(tree=[dict(path='README.md', mode='100644', type='blob', sha=b)])))['sha']
    cm = gh(f'repos/{REPO}/git/commits', '--input', '-', inp=json.dumps(dict(message='media cleared', tree=tr, parents=[])))['sha']
    gh(f'repos/{REPO}/git/refs/heads/{BR}', '-X', 'PATCH', '-f', f'sha={cm}', '-F', 'force=true')
# ---- Threads ----
def threads_check():
    me = tcall('GET', 'me', fields='id,username'); q = tcall('GET', 'me/threads_publishing_limit', fields='quota_usage,config')['data'][0]
    return f"Threads 帳號 {me['username']} 配額 {q['quota_usage']}/{q['config']['quota_total']}", True
def threads_publish(url, text):
    mk = f'{BASE}/state/{KEY}.threads.json'; pk = f'{BASE}/state/{KEY}.threads.pending.json'
    if os.path.exists(mk): log('Threads 已發過(marker)，跳過'); return True
    def done(pid):
        threads_marker(mk, pid, 'Threads')
        if os.path.exists(pk): os.remove(pk)
        return True
    posted, pid, cid = threads_reconcile(mk)
    if posted: log(f'Threads 上次已發出（{pid or "ID 未知"}），認領不重發'); return done(pid)
    if not cid and os.path.exists(pk) and not intent_lib().read_intent(mk): cid = json.load(open(pk))['id']
    if cid: log(f'Threads 沿用 container {cid}')
    else: cid = tcall('POST', 'me/threads', media_type='VIDEO', video_url=url, text=text)['id']; intent_lib().write_atomic(pk, json.dumps(dict(id=cid)))
    for i in range(40):
        s = tcall('GET', cid, fields='status,error_message')
        if s.get('status') == 'FINISHED': break
        if s.get('status') == 'PUBLISHED': log('Threads container 已是 PUBLISHED，認領不重發'); return done('')
        if s.get('status') in ('ERROR', 'EXPIRED'): os.remove(pk); raise RuntimeError(f'Threads container {s}')
        time.sleep(10)
    else: raise RuntimeError('Threads container 逾時（下次重跑沿用同一 container）')
    intent_lib().write_intent(mk, text=text, cid=cid)
    r = tcall('POST', 'me/threads_publish', creation_id=cid)
    log(f'Threads 已發布 {r["id"]}'); return done(r['id'])
# ---- IG（在 hermes 執行）----
def ig_remote(args, env=''):
    return sh(SSH + [f'{env}python3 {RD}/ig_reel_publish.py {KEY} {args}'], timeout=1500)
def ig_stage(ig_text):
    st = f'{RD}/staging/{KEY}'; sh(SSH + [f'mkdir -p {st}'], timeout=60, check=False)
    p = f'{HERE}/logs/ig_meta_{KEY}.json'; json.dump(dict(caption=ig_text), open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    for s, d in ((p, f'{st}/ig_meta.json'), (f'{HERE}/ig_reel_publish.py', f'{RD}/ig_reel_publish.py')):
        r = sh(['scp', '-q', '-o', 'BatchMode=yes', s, f'{H}:{d}'], timeout=120)
        if r.returncode: raise RuntimeError('scp 失敗 ' + r.stderr[-200:])
def main():
    cfg = json.load(open(f'{BASE}/config.json')); mode = cfg.get('social_mode', 'off')
    if mode == 'off': log('social_mode=off，略過'); return 0
    if not os.path.exists(f'{BASE}/state/{KEY}.video.json'): log('無影片 marker，略過'); return 0
    real = PUB and mode == 'publish' and os.environ.get('SOCIAL_CONFIRM') == 'yes-publish'
    video, secs, meta, yt = load(); th, ig = texts(meta, yt); bad = 0; problems = []
    question = None
    if cfg.get('threads_question') and KEY[:10] == f'{datetime.now():%F}':   # 只發當天的，避免重跑舊 KEY 補發舊題
        try:
            import platform_copy
            question = platform_copy.threads_question(meta, KEY)['text']
        except Exception as e: log(f'提問文產生失敗（不影響影音發布）: {e}')
    igv = None
    if cfg.get('ig_package') and ig.get('card') and not os.path.exists(f'{BASE}/state/{KEY}.ig.json'):
        try: igv = make_ig_video(video, ig['card']); log(f'IG 版字卡影片 → {igv}')
        except Exception as e: log(f'IG 版字卡失敗，改用原片: {e}')
    if not (3 <= (secs or 0) <= 90): problems.append(f'IG Reels 需 3–90 秒，實際 {secs}')
    if os.path.getsize(video) > 100_000_000: problems.append('檔案 >100MB（API blob 上限）')
    log(f"{'REAL' if real else 'DRY-RUN'} 影片 {os.path.getsize(video)}B {secs}s；問題: {problems or '無'}")
    try: msg, ok = threads_check(); log(msg); bad += not ok
    except Exception as e: alert(f'Threads 檢查失敗: {e}'); bad += 1
    try: msg, ok = host_check(); log('公開網址託管: ' + msg); bad += not ok
    except Exception as e: alert(f'託管檢查失敗: {e}'); bad += 1
    try:
        ig_stage(ig['caption']); r = ig_remote('check'); ig_why = (r.stdout + r.stderr).strip()[-300:]; log('IG 檢查: ' + ig_why)
        ig_ok = r.returncode == 0
    except Exception as e: alert(f'IG 檢查失敗: {e}'); ig_ok = False; ig_why = str(e)[:300]
    if not real:
        log(f'DRY-RUN 摘要: Threads={"可發" if not bad else "有問題"}；IG={"可發" if ig_ok else "不可發（缺權限，需補授權）"}')
        log('---- DRY-RUN Threads 文字 ----\n' + th); log('---- DRY-RUN IG 說明 ----\n' + ig['caption'])
        log('---- DRY-RUN Threads 提問文 ----\n' + (question or '（未啟用或非當天）'))
        cover = None
        try:
            if ig.get('cover_text'): cover = make_cover(ig['cover_text'], f'{HERE}/logs/cover_{KEY}.jpg'); log(f'IG 封面字 {ig["cover_text"]} → {cover}')
        except Exception as e: log(f'封面產生失敗（發布時會不帶封面）: {e}')
        if '--probe-container' in sys.argv: log('probe 需公開網址，dry-run 不上傳；略過')
        return 1 if (bad or problems) else 0
    if problems: alert('規格不符，不發布: ' + '；'.join(problems)); return 1
    tdone = os.path.exists(f'{BASE}/state/{KEY}.threads.json'); idone = os.path.exists(f'{BASE}/state/{KEY}.ig.json')
    if question:   # 提問文欄位寫回 meta.json（方案欄位 threads_question）
        try:
            mp = f'{BASE}/out/{KEY}/meta.json'; m = json.load(open(mp, encoding='utf-8')); m['threads_question'] = question; json.dump(m, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception as e: log(f'meta 寫 threads_question 失敗: {e}')
    qdone = not question or os.path.exists(f'{BASE}/state/{KEY}.threads_q.json')
    if tdone and idone:
        if qdone: log('兩平台皆已發(marker)，結束'); return 0
        try: threads_question_publish(question)
        except Exception as e: alert(f'Threads 提問文發布失敗: {e}'); return 1
        return 0
    cover = None
    try:
        if ig.get('cover_text'): cover = make_cover(ig['cover_text'], f'{HERE}/logs/cover_{KEY}.jpg')
    except Exception as e: log(f'封面產生失敗，IG 不帶封面: {e}')
    try: url = host_put(video, cover, igv)
    except Exception as e: alert(f'公開網址上傳失敗，Threads/IG 都不發: {e}'); return 1
    try:
        if not tdone: threads_publish(url, th)
    except Exception as e: alert(f'Threads 發布失敗: {e}'); bad += 1
    if question and os.path.exists(f'{BASE}/state/{KEY}.threads.json'):   # 影音主文發成功才發提問文
        try: threads_question_publish(question)
        except Exception as e: alert(f'Threads 提問文發布失敗: {e}'); bad += 1
    if not idone:
        if not ig_ok: alert(f'IG 檢查未通過，不發 IG: {ig_why[-200:]}'); bad += 1   # 2026-12-27：原訊息一律寫「權限不足」，實為腳本載入失敗也會落到這裡
        else:
            try:
                iurl = f'{url[:-4]}-ig.mp4' if igv else url
                r = ig_remote(f'publish {iurl}' + (f' {url[:-4]}.jpg' if cover else ''), 'IG_CONFIRM=yes-publish ' + ('IG_TRIAL=SS_PERFORMANCE ' if cfg.get('ig_trial') else '')); log('IG: ' + (r.stdout + r.stderr).strip()[-400:])
                if r.returncode: raise RuntimeError((r.stdout + r.stderr).strip()[-200:])
                # hermes 端已有自己的 marker，本機這份寫不進時重跑會由 hermes 跳過後補寫
                if not intent_lib().save_marker(f'{BASE}/state/{KEY}.ig.json', json.dumps(dict(key=KEY, out=r.stdout.strip()[-100:], package='card3s' if igv else 'none', trial='IG 試驗Reel=是' in r.stdout), ensure_ascii=False), f'IG {KEY}', LOGS): bad += 1
            except Exception as e: alert(f'IG 發布失敗: {e}'); bad += 1
    if not bad:
        try: host_clear()
        except Exception as e: log(f'清空 media 分支失敗（不影響發布）: {e}')
    return 1 if bad else 0
sys.exit(main())
