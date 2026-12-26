#!/usr/bin/env python3
"""Threads 半自動回覆草稿佇列（2026-12-26）。紅線：官方 API、**只有人工核准過的草稿才會送出**、不主動找他人互動（只回覆自己貼文下的留言）、每日上限、AI 揭露。
流程：fetch（抓自己近 N 天貼文下他人留言→pending）→ draft（規則草稿，不確定就不擬稿，標 needs_human）→ 人工 list／approve／edit／reject → send（只送 approved，需 THREADS_REPLY_CONFIRM=yes-send）。
佇列檔 reply_queue/queue.jsonl（一列一則，狀態 pending|approved|rejected|sent|failed）；token 讀 ~/.threads_token，不印出。
用法: threads_reply_queue.py fetch [天數=7] | draft | daily | list [狀態] | approve ID | edit ID "新文字" | reject ID | send [--dry]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--dry'}, pos=(1, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, time, urllib.request, urllib.parse, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); Q = f'{H}/reply_queue'; QF = f'{Q}/queue.jsonl'; os.makedirs(Q, exist_ok=True)
DAILY_MAX = 10; SUFFIX = '（AI 協助草稿・人工核准）'
SITE = 'https://impact-radar.mingeliu.workers.dev'
def tok(): return open(os.path.expanduser('~/.threads_token')).read().strip()
def api(path, post=None, **q):
    q['access_token'] = tok()
    u = 'https://graph.threads.net/v1.0/' + path
    try:
        if post is not None: return json.load(urllib.request.urlopen(urllib.request.Request(u, data=urllib.parse.urlencode(dict(post, access_token=q['access_token'])).encode()), timeout=40))
        return json.load(urllib.request.urlopen(u + '?' + urllib.parse.urlencode(q), timeout=40))
    except urllib.error.HTTPError as e: return {'ERR': e.code, 'msg': json.loads(e.read() or b'{}').get('error', {}).get('message', '')[:150]}
def load(): return [json.loads(l) for l in open(QF, encoding='utf-8') if l.strip()] if os.path.exists(QF) else []
def save(rows): open(QF, 'w', encoding='utf-8').write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
def fetch(days=7):
    rows = load(); have = {r['reply_id'] for r in rows}; n = 0; since = time.time() - days * 86400
    me = api('me', fields='id,username'); mine = me.get('username')
    for p in api('me/threads', fields='id,timestamp,permalink', limit=50).get('data', []):
        import datetime; ts = datetime.datetime.strptime(p['timestamp'], '%Y-%m-%dT%H:%M:%S%z').timestamp()
        if ts < since: continue
        for r in api(p['id'] + '/replies', fields='id,text,username,timestamp,permalink').get('data', []):
            if r['id'] in have or r.get('username') == mine: continue
            rows.append(dict(reply_id=r['id'], post_id=p['id'], post_link=p.get('permalink'), user=r.get('username'), text=r.get('text', ''), at=r.get('timestamp'), status='pending', draft='', note='', fetched=time.strftime('%FT%T'))); n += 1
    save(rows); print(f'新增 {n} 則待處理留言，佇列共 {len(rows)}')
def make_draft(t):
    """保守規則：只對「問資料／問連結／道謝」擬稿；其餘（含批評、投資建議詢問、情緒）不擬稿，交人工。"""
    s = t.strip()
    if any(w in s for w in ('該買', '要買', '會漲', '會跌', '推薦', '飆股', '明牌', '賺', '賠', '目標價')): return '', 'needs_human:涉及投資建議，不擬稿'
    if any(w in s for w in ('連結', '哪裡看', '在哪', '報告', '資料', '來源', '試算表', '行事曆')): return f'完整報告與免費 ETF 除息行事曆都在網站：{SITE} ，內容僅供參考，非投資建議。', ''
    if any(w in s for w in ('謝謝', '感謝', '讚', '推')) and len(s) < 30: return '謝謝你的回饋！', ''
    return '', 'needs_human:無法歸類'
def draft():
    rows = load(); n = 0
    for r in rows:
        if r['status'] == 'pending' and not r['draft'] and not r['note']:
            r['draft'], r['note'] = make_draft(r['text']); n += 1
    save(rows); print(f'已處理 {n} 則（有草稿才可 approve；needs_human 請用 edit 自寫）')
def notify(msg):
    """經 hermes 既有 Telegram 通道（同 cred_watch；只通知擁有者，不對外互動）。失敗只印不擋。"""
    import re, subprocess
    try:
        host = re.search(r"host='([^']+)'", open(os.path.expanduser('~/work/impact-radar-video/pipeline.py'), encoding='utf-8').read()).group(1)
        code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
        subprocess.run(['ssh', '-o', 'BatchMode=yes', host, 'python3', '-c', '"' + code + '"'], input=msg, text=True, timeout=60, check=True); return True
    except Exception as e: print('通知失敗（不影響佇列）:', type(e).__name__); return False
def find(rows, i):
    m = [r for r in rows if r['reply_id'].endswith(i)]
    if len(m) != 1: raise SystemExit(f'找不到或不唯一: {i}')
    return m[0]
def send(dry=False):
    rows = load(); today = time.strftime('%F'); sent_today = sum(1 for r in rows if r['status'] == 'sent' and (r.get('sent_at') or '').startswith(today))
    todo = [r for r in rows if r['status'] == 'approved' and r['draft'].strip()]
    if not todo: print('沒有已核准草稿'); return
    if not dry and os.environ.get('THREADS_REPLY_CONFIRM') != 'yes-send': raise SystemExit('未確認（需 THREADS_REPLY_CONFIRM=yes-send），拒絕送出')
    for r in todo:
        if sent_today >= DAILY_MAX: print('達每日上限', DAILY_MAX); break
        text = r['draft'].strip() + SUFFIX
        if dry: print('[dry] 將回覆', r['reply_id'][-6:], '→', text); continue
        c = api('me/threads', post=dict(media_type='TEXT', text=text, reply_to_id=r['reply_id']))
        if 'id' not in c: r['status'] = 'failed'; r['note'] = str(c)[:120]; print('建立失敗', r['reply_id'][-6:], c); continue
        time.sleep(5); p = api('me/threads_publish', post=dict(creation_id=c['id']))
        if 'id' in p: r.update(status='sent', sent_at=time.strftime('%FT%T'), sent_id=p['id']); sent_today += 1; print('已送出', r['reply_id'][-6:])
        else: r['status'] = 'failed'; r['note'] = str(p)[:120]
    save(rows)
def main():
    a = sys.argv[1:]; c = a[0] if a else ''
    if c == 'fetch': fetch(int(a[1]) if len(a) > 1 else 7)
    elif c == 'draft': draft()
    elif c == 'list':
        for r in load():
            if len(a) < 2 or r['status'] == a[1]: print(r['reply_id'][-6:], r['status'], r['user'], '|', r['text'][:60].replace('\n', ' '), '| 草稿:', r['draft'][:50], r['note'])
    elif c in ('approve', 'reject', 'edit'):
        rows = load(); r = find(rows, a[1])
        if c == 'approve':
            if not r['draft'].strip(): raise SystemExit('無草稿，先 edit')
            r['status'] = 'approved'; r['approved_at'] = time.strftime('%FT%T')
        elif c == 'reject': r['status'] = 'rejected'
        else: r['draft'] = a[2]; r['note'] = 'edited_by_human'
        save(rows); print('ok', r['status'])
    elif c == 'daily':   # timer 用：抓留言＋擬稿（絕不送出），並把待人工處理數寫到 reply_queue/PENDING.txt
        fetch(7); draft(); rows = load(); n = sum(1 for r in rows if r['status'] == 'pending'); ok = sum(1 for r in rows if r['status'] == 'pending' and r['draft'])
        new = [r for r in rows if r['status'] == 'pending' and not r.get('notified')]
        if new and os.environ.get('THREADS_QUEUE_NOTIFY', '1') == '1':
            lines = [f"• @{r['user']}：{r['text'][:30].replace(chr(10), ' ')}（{'已擬稿' if r['draft'] else '需人工回覆'}）" for r in new[:5]]
            if notify(f"💬 Threads 有 {len(new)} 則新留言待你審核（只擬稿，不會自動送出）：\n" + '\n'.join(lines) + "\n審核：threads_reply_queue.py list pending → approve ID → send"):
                for r in new: r['notified'] = True
                save(rows)
        open(f'{Q}/PENDING.txt', 'w').write(f"{time.strftime('%F %T')} 待處理 {n} 則（已有草稿 {ok}）；人工審核：threads_reply_queue.py list pending / approve ID / send\n"); print(open(f'{Q}/PENDING.txt').read().strip())
    elif c == 'send': send('--dry' in a)
    else: print(__doc__)
if __name__ == '__main__': main()
