#!/usr/bin/env python3
"""【部署在 hermes：/home/HERMES_USER/video_publish/】FB Reels 發布（Page token 只留在 hermes ~/.env，不外流）。
用法: fb_video_publish.py DATE            → dry-run（預設）：驗 token 有效、頁面可讀、檔案規格，不發文
      FB_VIDEO_CONFIRM=yes-publish fb_video_publish.py DATE --publish   → 真發（需使用者核准後才可執行）
讀取: ~/video_publish/staging/DATE/{video.mp4,meta.json}。marker: staging/DATE/fb_reel_posted.txt 防重複。
流程(Graph API v20 Reels): POST {page}/video_reels upload_phase=start → POST upload_url 二進位 → POST video_reels upload_phase=finish video_state=PUBLISHED。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, flags={"--publish"}, pos=(1, 1), pos_re=[_g.DATE])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, re, ssl, urllib.request, urllib.error, urllib.parse
CTX = ssl.create_default_context()
ENV = {}
for line in open(os.path.expanduser('~/.env')):
    line = line.strip()
    if '=' in line and not line.startswith('#'):
        k, v = line.split('=', 1); ENV[k] = v.strip()
PAGE = ENV.get('FB_PAGE_ID'); TOKEN = ENV.get('FB_PAGE_TOKEN') or ENV.get('FB_ACCESS_TOKEN')
G = 'https://graph.facebook.com/v20.0'
def red(s): return str(s).replace(TOKEN or '\0', '***')
SECRET = ENV.get('FB_APP_SECRET')
def proof_add(method, url, data):
    """appsecret_proof=HMAC-SHA256(token, app secret)；只加在 graph.facebook.com 且帶 access_token 的呼叫。"""
    if not (SECRET and TOKEN) or 'graph.facebook.com' not in url: return url, data
    import hmac, hashlib
    pf = hmac.new(SECRET.encode(), TOKEN.encode(), hashlib.sha256).hexdigest()
    if method == 'GET' and 'access_token=' in url: return url + '&appsecret_proof=' + pf, data
    if method == 'POST' and data and b'access_token=' in data: return url, data + b'&appsecret_proof=' + pf.encode()
    return url, data
def call(method, url, data=None, headers=None):
    url, data = proof_add(method, url, data)
    req = urllib.request.Request(url, data, method=method, headers=headers or {})
    try: return json.load(urllib.request.urlopen(req, timeout=300, context=CTX))
    except urllib.error.HTTPError as e: raise SystemExit(f'HTTP {e.code} {red(e.read()[:400])}')
def comment_once(oid, text, marker):
    """首則留言（連結放這裡）：marker 防重複；失敗只印不擋（2026-12-26；Page token 需 pages_manage_engagement，已實測 reel／feed 皆可留言）。"""
    if not text: return True
    if os.path.exists(marker): print('首則留言已發過(marker)，跳過', os.path.basename(marker)); return True
    try: r = call('POST', f'{G}/{oid}/comments', urllib.parse.urlencode(dict(message=text, access_token=TOKEN)).encode())
    except SystemExit as e: print('首則留言失敗:', e); return False
    open(marker, 'w').write(f"{r.get('id')}\n"); print('首則留言已發布', r.get('id')); return True

FEED_POST_ENABLED = True  # 2026-12-21 使用者定案：保留（Reels 在一般動態看不到）；07:30 影音發布後發，與 06:30 主文分版
def feed_msg(meta):
    """影音版動態貼文文案：秒數取成片實際長度（meta.spec.duration），無則不寫秒數；文內明列 YouTube 連結（link 附件另顯示影片卡）。"""
    dur = (meta.get('spec') or {}).get('duration')
    watch = f"▶ {round(dur)} 秒看重點" if dur else "▶ 看重點"
    return (f"🎬【影音版】{meta['title'].replace(' #Shorts', '')}\n\n{watch}（YouTube Shorts）：{meta.get('yt_url', '')}\n"
            f"完整報告：{meta['link']}\n【AI 揭露】文稿與旁白由 AI 生成。僅供資訊參考，非投資建議。\n#台股 #全球衝擊雷達 #影音版")
def feed_msg_nolink(meta):
    dur = (meta.get('spec') or {}).get('duration'); watch = f"▶ {round(dur)} 秒看重點" if dur else "▶ 看重點"
    hook = (meta.get('lines') or [''])[0].rstrip('。') if meta.get('hook_type') == 'impact' else meta['title'].replace(' #Shorts', '')
    return (f"🎬【影音版】{hook}\n\n{watch}（YouTube Shorts）— 影片與完整報告連結在首則留言 👇\n【AI 揭露】文稿與旁白由 AI 生成。僅供資訊參考，非投資建議。\n#台股 #全球衝擊雷達 #影音版")
def feed_post(d, meta, vid):
    """另發粉專動態貼文連結 YouTube Shorts（標題+網站連結；link=meta.yt_url → 動態牆顯示影片卡；無 yt_url 則不發並回報失敗）。marker: fb_feed_posted.txt 防重複。失敗不影響 Reels（回傳 False）。"""
    if not FEED_POST_ENABLED: print('動態貼文（連 YouTube）已停用（2026-12-21 定案：06:30 發主文、07:30 只發影音，避免重複）'); return True
    fm = f'{d}/fb_feed_posted.txt'
    if os.path.exists(fm): print('動態貼文已發過(marker)，跳過', open(fm).read().strip()); return True
    if not meta.get('yt_url'): print('動態貼文跳過：無 YouTube 連結'); return False
    cmt = meta.get('fb_comment'); msg = feed_msg_nolink(meta) if cmt else feed_msg(meta)   # 2026-12-26：有 fb_comment＝連結改放首則留言、主文不帶連結
    try:
        r = call('POST', f'{G}/{PAGE}/feed', urllib.parse.urlencode(dict(message=msg, access_token=TOKEN) if cmt else dict(message=msg, link=meta['yt_url'], access_token=TOKEN)).encode())
    except SystemExit as e: print('動態貼文失敗:', e); return False
    open(fm, 'w').write(f"{r.get('id')}|{vid}\n"); print('動態貼文已發布', r.get('id'), f"https://www.facebook.com/{r.get('id')}")
    if cmt: comment_once(r.get('id'), cmt, f'{d}/fb_feed_comment.txt')
    return True
def main():
    date = sys.argv[1]; publish = '--publish' in sys.argv
    d = os.path.expanduser(f'~/video_publish/staging/{date}'); mk = f'{d}/fb_reel_posted.txt'
    if not (PAGE and TOKEN): raise SystemExit('缺 FB_PAGE_ID / token（~/.env）')
    video = f'{d}/video.mp4'; meta = json.load(open(f'{d}/meta.json', encoding='utf-8'))
    size = os.path.getsize(video); spec = meta.get('spec', {})
    caption = meta.get('fb_caption') or f"{meta['title'].replace(' #Shorts', '')}\n\n{meta['description'].split('完整報告')[0].strip()}\n\n完整報告：{meta['link']}\n【AI 揭露】文稿與旁白由 AI 生成。僅供資訊參考，非投資建議。\n#台股 #全球衝擊雷達 #Reels"
    # 唯讀驗證：token 對該 Page 有效
    page = call('GET', f'{G}/{PAGE}?' + urllib.parse.urlencode(dict(fields='id,name', access_token=TOKEN)))
    problems = []
    if size > 1_000_000_000: problems.append('檔案 >1GB')
    if spec and not (3 <= spec.get('duration', 0) <= 90): problems.append(f"Reels 長度需 3–90 秒，實際 {spec.get('duration')}")
    if spec and (spec.get('w'), spec.get('h')) != (1080, 1920): problems.append(f"解析度非 1080x1920: {spec.get('w')}x{spec.get('h')}")
    print(f"頁面可讀: {page.get('name')} (id={page.get('id')}) token 有效；檔案 {size}B；規格 {spec}；問題: {problems or '無'}")
    if not publish:
        print('---- DRY RUN（未發文）說明文字 ----'); print(caption); return 1 if problems else 0
    if os.environ.get('FB_VIDEO_CONFIRM') != 'yes-publish' or problems: raise SystemExit('未確認或規格有問題，拒絕發布')
    if os.path.exists(mk):
        print('Reels 已發過(marker)，跳過'); _v = open(mk).read().split('|')[0]; comment_once(_v, meta.get('fb_comment'), f'{d}/fb_reel_comment.txt'); return 0 if feed_post(d, meta, _v) else 3
    s = call('POST', f'{G}/{PAGE}/video_reels', urllib.parse.urlencode(dict(upload_phase='start', access_token=TOKEN)).encode())
    vid, up = s['video_id'], s['upload_url']
    call('POST', up, open(video, 'rb').read(), {'Authorization': f'OAuth {TOKEN}', 'offset': '0', 'file_size': str(size)})
    _fin = dict(upload_phase='finish', video_id=vid, video_state='PUBLISHED', description=caption, access_token=TOKEN)
    try: f = call('POST', f'{G}/{PAGE}/video_reels', urllib.parse.urlencode(dict(_fin, is_ai_generated='true')).encode()); print('FB Reels 已帶 is_ai_generated=true（未於官方文件確認，被接受）')   # 2026-12-26 嘗試 AI 標籤；被拒就退回
    except SystemExit as e:
        print('FB Reels is_ai_generated 被拒，退回不帶旗標:', str(e)[:160]); f = call('POST', f'{G}/{PAGE}/video_reels', urllib.parse.urlencode(_fin).encode())
    open(mk, 'w').write(f'{vid}|{date}\n'); print('已發布', vid, red(f)); comment_once(vid, meta.get('fb_comment'), f'{d}/fb_reel_comment.txt'); return 0 if feed_post(d, meta, vid) else 3
sys.exit(main())
