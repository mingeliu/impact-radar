#!/usr/bin/env python3
"""YT 長片上傳（16:9，非 Shorts；2026-12-26）。用法: yt_upload_long.py WD [--dry-run]
讀 WD/{long.json,lines.txt,wav/,video_long.mp4}；說明含章節時間碼、完整報告連結(UTM)、ETF 導流連結、AI 揭露、非投資建議；containsSyntheticMedia=true、語言 zh-TW。
防重複：WD/yt_long.json；上傳前寫 .intent，重跑先查自己頻道上傳清單（含 private；publish_intent.py）。token 走 yt_desc.tok()（不印）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--dry-run'}, pos=(1, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, json, wave, urllib.request, urllib.parse, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.expanduser('~/work/social-publish'))
import yt_desc, platform_copy, voice_engine, publish_intent as pi
GAP = 0.35
def main():
    wd = os.path.abspath(sys.argv[1]); dry = '--dry-run' in sys.argv; mk = f'{wd}/' + os.environ.get('LONG_MARK', 'yt_long.json')
    if os.path.exists(mk) and not dry: print('已上傳(marker)', open(mk).read()); return 0
    cfg = json.load(open(f'{wd}/long.json', encoding='utf-8')); lines = [l for l in open(f'{wd}/lines.txt', encoding='utf-8').read().split('\n') if l.strip()]
    durs = []
    for k in range(len(lines)):
        w = wave.open(f'{wd}/wav/{k:04d}.wav'); durs.append(w.getnframes() / 16000 + GAP)
    t = 0; idx = 0; chap = []
    for c in cfg['chapters']: chap.append((t, c['title'])); t += sum(durs[idx:idx + c['n']]); idx += c['n']
    ts = lambda s: f'{int(s) // 60:02d}:{int(s) % 60:02d}'
    chapters = '\n'.join(f'{ts(s)} {n}' for s, n in chap)
    link = 'https://impact-radar.mingeliu.workers.dev/2026-12-26'
    rep = platform_copy.utm(link, 'yt', 'longform_desc', 'deepdive-20261226'); lp = platform_copy.landing('yt', 'longform')
    title = '谷歌 AI 供應鏈平台上線：廣達、緯創承壓？精誠、安碁受惠？深度拆解'
    desc = (f"谷歌用 ADK 代理開發框架搭配 MCP 協定，建構資料中心供應鏈 AI 平台。這支影片拆解：採購決策權轉移、台灣代工廠哪裡承壓、系統整合與資安服務商哪裡受惠、時間軸與後續三個觀察重點，並說明哪些是已知事實、哪些只是推論。\n\n"
            f"章節\n{chapters}\n\n完整報告：{rep}\n" + (f"📊 免費下載｜台股高股息 ETF 除息行事曆＋配息試算表：{lp}\n" if lp else '') +
            f"\n【AI 揭露】本影片文稿由 AI 彙整公開新聞後生成，{voice_engine.disclosure('bv2')}，畫面為程式自動合成。\n【免責聲明】內容為依公開資訊所做的情境分析，僅供資訊參考，不構成投資建議，投資請自行評估風險。\n\n#台股 #AI伺服器 #供應鏈 #全球衝擊雷達")
    assert len(title) <= 100 and len(desc) < 5000 and chap[0][0] == 0
    body = dict(snippet=dict(title=title, description=desc, tags=['台股', 'AI伺服器', '供應鏈', '谷歌', 'ADK', 'MCP', '全球衝擊雷達', '深度拆解'], categoryId='25', defaultLanguage='zh-TW', defaultAudioLanguage='zh-TW'),
                status=dict(privacyStatus='public', selfDeclaredMadeForKids=False, containsSyntheticMedia=True))
    video = f'{wd}/video_long.mp4'
    if dry: print(title, '\n', desc, '\n', video, os.path.getsize(video)); return 0
    tok = yt_desc.tok(); size = os.path.getsize(video); logs = (f'{H}/logs/alerts.log',)
    def done(vid):
        ok = pi.save_marker(mk, json.dumps(dict(id=vid, title=title)), f'長片 {vid}', logs)
        print('UPLOADED', f'https://youtu.be/{vid}'); return 0 if ok else 1
    try:
        it = pi.read_intent(mk); found = it and pi.yt_find(tok, it)
    except Exception as e:
        pi.alert(f'長片 {title} 有未完成的上傳紀錄但回查失敗，未上傳：{type(e).__name__}: {e}', logs); return 1
    if found: print('上次上傳已在頻道上，認領不重傳', found); return done(found)
    init = urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', json.dumps(body).encode(), method='POST',
        headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)})
    up = urllib.request.urlopen(init, timeout=60).headers['Location']
    try: pi.write_intent(mk, title=title)
    except OSError as e: pi.alert(f'長片 {title} 上傳紀錄寫入失敗，未上傳：{e}', logs); return 1
    r = json.load(urllib.request.urlopen(urllib.request.Request(up, open(video, 'rb').read(), method='PUT', headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)}), timeout=900))
    return done(r['id'])
sys.exit(main())
