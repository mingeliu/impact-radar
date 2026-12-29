"""影音發布的 intent／marker 共用件（2026-12-29；做法比照主文線 site_push.py）。
發布前寫 <marker>.intent，marker 寫成功才刪。有 intent 無 marker＝結果不明，重跑先回查平台，查到就認領補 marker、不重發；
回查失敗不發。用於 claude-a1 端（YouTube、Threads、IG 本機 marker）；hermes 端發布腳本各自內含同樣邏輯。"""
import json, os, subprocess, time, urllib.request
from datetime import datetime

H = 'HERMES_USER@HERMES_HOST'


def write_atomic(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def write_intent(marker, **info):
    write_atomic(marker + '.intent', json.dumps(dict(info, at=time.time()), ensure_ascii=False))


def read_intent(marker):
    """沒有回 None；讀不到或壞掉丟例外（呼叫端不得發布）。"""
    try:
        with open(marker + '.intent', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def alert(msg, logs=()):
    """告警：印出、寫各 alerts.log、經 hermes 發 Telegram；任何一步失敗都不丟例外（磁碟寫滿時 log 本身會寫不進）。"""
    print(f'[ALERT] {msg}', flush=True)
    for p in logs:
        try:
            with open(p, 'a', encoding='utf-8') as f:
                f.write(f'{datetime.now():%F %T} [ALERT] {msg}\n')
        except Exception:
            pass
    try:
        code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
        subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', H, f'python3 -c "{code}"'], input=f'⚠️ 影音發布告警：{msg}', text=True, capture_output=True, timeout=60)
    except Exception:
        pass


def save_marker(marker, text, what, logs=()):
    """寫 marker；成功回 True 並清 intent。寫不進：告警、回 False、保留 intent。"""
    try:
        write_atomic(marker, text)
    except OSError as e:
        alert(f'{what} 已發布但 marker 寫入失敗（{os.path.basename(marker)}：{e}）；重跑會先回查平台，不會重發', logs)
        return False
    try:
        os.remove(marker + '.intent')
    except OSError:
        pass   # marker 已在，intent 殘留無害
    return True


def same(a, b):
    return ''.join((a or '').split()) == ''.join((b or '').split())


def since(ts, intent):
    """平台時間字串（ISO8601）是否晚於 intent（容 10 分鐘時鐘差）。"""
    return datetime.strptime(ts.replace('Z', '+0000'), '%Y-%m-%dT%H:%M:%S%z').timestamp() >= intent['at'] - 600


def yt_find(token, intent):
    """自己頻道上傳清單（含 private／排程）裡同標題、intent 之後的影片 ID；沒有回 None；查不到丟例外。
    清單新到舊，翻頁翻到比 intent 舊為止（跨週回查時，中間的 Shorts 會超過一頁）；翻不完丟例外，不當作沒發。"""
    def get(path):
        return json.load(urllib.request.urlopen(urllib.request.Request('https://www.googleapis.com/youtube/v3/' + path, headers={'Authorization': f'Bearer {token}'}), timeout=30))
    up = get('channels?part=contentDetails&mine=true')['items'][0]['contentDetails']['relatedPlaylists']['uploads']
    page = ''
    for _ in range(20):
        r = get(f'playlistItems?part=snippet&maxResults=50&playlistId={up}{page}')
        for x in r['items']:
            s = x['snippet']
            if same(s['title'], intent['title']) and since(s['publishedAt'], intent):
                return s['resourceId']['videoId']
        if not r.get('nextPageToken') or not r['items'] or not since(r['items'][-1]['snippet']['publishedAt'], intent):
            return None
        page = '&pageToken=' + r['nextPageToken']
    raise RuntimeError('上傳清單超過 20 頁仍未翻到 intent 時間，無法確認')
