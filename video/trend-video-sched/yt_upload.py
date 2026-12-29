#!/usr/bin/env python3 -I
"""YouTube Shorts 上傳（Data API v3 resumable upload）。
用法: yt_upload.py DATE [--dry-run]
憑證: ~/.yt_oauth.json = {"client_id","client_secret","refresh_token"}（本體不入庫；不存在則跳過並記錄，rc=0）
標題含 #Shorts、說明含網站連結+AI 揭露+免責、status.containsSyntheticMedia=true（YouTube 合成內容揭露欄位）。
privacy 取 config.json yt_privacy（預設 private，確認後改 public）。防重複: state/DATE.yt.json；上傳前寫 .intent，重跑先查頻道上傳清單（publish_intent.py）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--dry-run'}, pos=(1, 1), pos_re=[_g.DATE])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, json, urllib.request, urllib.parse, urllib.error
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__)); OAUTH = os.path.expanduser('~/.yt_oauth.json')
def log(m):
    l = f"{datetime.now():%F %T} [yt] {m}"; print(l); open(f'{HERE}/logs/pipeline.log', 'a').write(l + '\n')
def main():
    date = sys.argv[1]; dry = '--dry-run' in sys.argv
    cfg = json.load(open(f'{HERE}/config.json')) if os.path.exists(f'{HERE}/config.json') else {}
    mk = f'{HERE}/state/{date}.yt.json'; vm = f'{HERE}/state/{date}.video.json'
    if os.path.exists(mk) and not dry: log(f'{date} 已上傳(marker)，跳過'); return 0
    if not os.path.exists(vm): log(f'{date} 無影片 marker，跳過'); return 0
    meta = json.load(open(f'{HERE}/out/{date}/meta.json', encoding='utf-8')); video = json.load(open(vm))['video']
    try:  # YouTube 分版文案（搜尋詞標題＋#Shorts；2026-12-20）；失敗退回原 meta
        sys.path.insert(0, os.path.expanduser('~/work/social-publish')); import platform_copy
        y = platform_copy.yt(meta, date); assert len(y['title']) <= 100 and '#Shorts' in y['title'] and meta['link'] in y['description']
        meta = dict(meta, **y)
    except Exception as e: print('platform_copy 略過，用原文案:', e)
    body = dict(snippet=dict(title=meta['title'], description=meta['description'], tags=meta['tags'], categoryId='25', defaultLanguage='zh-TW', defaultAudioLanguage='zh-TW'),
                status=dict(privacyStatus=cfg.get('yt_privacy', 'private'), selfDeclaredMadeForKids=False, containsSyntheticMedia=True))
    assert len(meta['title']) <= 100 and '#Shorts' in meta['title'] and meta['link'] in meta['description']
    if dry:
        log(f'dry-run OK 不送出。title={meta["title"]!r} privacy={body["status"]["privacyStatus"]} file={video} oauth={"有" if os.path.exists(OAUTH) else "缺"}'); return 0
    if not os.path.exists(OAUTH): log(f'{OAUTH} 不存在，跳過 YT 上傳（尚未完成 OAuth 設定）'); return 0
    c = json.load(open(OAUTH))
    tok = json.load(urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token', urllib.parse.urlencode(
        dict(client_id=c['client_id'], client_secret=c['client_secret'], refresh_token=c['refresh_token'], grant_type='refresh_token')).encode()), timeout=60))['access_token']
    sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video')); import publish_intent as pi
    logs = (f'{HERE}/logs/alerts.log',)
    def done(vid):
        ok = pi.save_marker(mk, json.dumps(dict(id=vid, at=f'{datetime.now():%F %T}', privacy=body['status']['privacyStatus'])), f'YouTube {date}（{vid}）', logs)
        log(f'上傳完成 https://youtu.be/{vid} privacy={body["status"]["privacyStatus"]}'); return 0 if ok else 1
    try:
        it = pi.read_intent(mk); found = it and pi.yt_find(tok, it)
    except Exception as e:
        pi.alert(f'YouTube {date} 有未完成的上傳紀錄但回查失敗，未上傳：{type(e).__name__}: {e}', logs); return 1
    if found: log(f'{date} 上次上傳已在頻道上（{found}），認領不重傳'); return done(found)
    size = os.path.getsize(video)
    init = urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', json.dumps(body).encode(), method='POST',
        headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)})
    try: up = urllib.request.urlopen(init, timeout=60).headers['Location']
    except urllib.error.HTTPError as e: log(f'初始化失敗 HTTP {e.code} {e.read()[:300]!r}'); return 1
    try: pi.write_intent(mk, title=meta['title'])
    except OSError as e: pi.alert(f'YouTube {date} 上傳紀錄寫入失敗，未上傳：{e}', logs); return 1
    put = urllib.request.Request(up, open(video, 'rb').read(), method='PUT', headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)})
    try: r = json.load(urllib.request.urlopen(put, timeout=600))
    except urllib.error.HTTPError as e: log(f'上傳失敗 HTTP {e.code} {e.read()[:300]!r}'); return 1
    return done(r['id'])
sys.exit(main())
