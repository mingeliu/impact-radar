#!/usr/bin/env python3
"""Threads 半自動回覆草稿佇列（2026-12-26）。紅線：官方 API、**只有人工核准過的草稿才會送出**、不主動找他人互動（只回覆自己貼文下的留言）、每日上限、AI 揭露。
流程：fetch（抓自己近 N 天貼文下他人留言→pending）→ draft（規則草稿，不確定就不擬稿，標 needs_human）→ 人工 list／approve／edit／reject → send（只送 approved，需 THREADS_REPLY_CONFIRM=yes-send）。
佇列檔 reply_queue/queue.jsonl（一列一則，狀態 pending|approved|rejected|sent|failed）；token 讀 ~/.threads_token，不印出。
用法: threads_reply_queue.py fetch [天數=7] | draft | daily | list [狀態] | approve ID [核准人] | edit ID "新文字" | reject ID | send [--dry]
2026-12-28：提問文下的留言優先（list 排序）；草稿 ≤120 字；送出限每日 10、每小時 5、同一人 24h ≤2、23:00–07:00 不送、間隔隨機 3–10 分；
遇限流／封鎖類錯誤熔斷 24h（reply_queue/breaker.json）；連續 3 則草稿被退回就停止自動擬稿（之後有核准即恢復）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--dry'}, pos=(1, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, re, json, time, random, getpass, urllib.request, urllib.parse, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); Q = f'{H}/reply_queue'; QF = f'{Q}/queue.jsonl'; os.makedirs(Q, exist_ok=True)
DAILY_MAX = 10; HOURLY_MAX = 5; USER_MAX_24H = 2; DRAFT_MAX = 120; GAP = (180, 600); BF = f'{Q}/breaker.json'; SUFFIX = '（AI 協助草稿・人工核准）'
SITE = 'https://impact-radar.mingeliu.workers.dev'
def tok(): return open(os.path.expanduser('~/.threads_token')).read().strip()
def api(path, post=None, **q):
    q['access_token'] = tok()
    u = 'https://graph.threads.net/v1.0/' + path
    try:
        if post is not None: return json.load(urllib.request.urlopen(urllib.request.Request(u, data=urllib.parse.urlencode(dict(post, access_token=q['access_token'])).encode()), timeout=40))
        return json.load(urllib.request.urlopen(u + '?' + urllib.parse.urlencode(q), timeout=40))
    except urllib.error.HTTPError as e:
        er = json.loads(e.read() or b'{}').get('error', {}); return {'ERR': e.code, 'code': er.get('code'), 'msg': er.get('message', '')[:150]}
def load(): return [json.loads(l) for l in open(QF, encoding='utf-8') if l.strip()] if os.path.exists(QF) else []
def save(rows): open(QF, 'w', encoding='utf-8').write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
def fetch(days=7):
    rows = load(); have = {r['reply_id'] for r in rows}; n = 0; since = time.time() - days * 86400
    me = api('me', fields='id,username'); mine = me.get('username')
    for p in api('me/threads', fields='id,timestamp,permalink,text', limit=50).get('data', []):
        import datetime; ts = datetime.datetime.strptime(p['timestamp'], '%Y-%m-%dT%H:%M:%S%z').timestamp()
        if ts < since: continue
        for r in api(p['id'] + '/replies', fields='id,text,username,timestamp,permalink').get('data', []):
            if r['id'] in have or r.get('username') == mine: continue
            q_post = bool(re.search(r'[？?]', re.sub(r'https?://\S+', '', p.get('text', ''))))
            rows.append(dict(reply_id=r['id'], post_id=p['id'], post_link=p.get('permalink'), user=r.get('username'), text=r.get('text', ''), at=r.get('timestamp'), status='pending', on_question=q_post, draft='', note='', fetched=time.strftime('%FT%T'))); n += 1
    save(rows); print(f'新增 {n} 則待處理留言，佇列共 {len(rows)}')
def make_draft(t, on_question=False):
    """保守規則：只對「問資料／問連結／道謝」擬稿；其餘（含批評、投資建議詢問、情緒）不擬稿，交人工。"""
    s = t.strip()
    if any(w in s for w in ('該買', '要買', '會漲', '會跌', '推薦', '飆股', '明牌', '賺', '賠', '目標價')): return '', 'needs_human:涉及投資建議，不擬稿'
    if any(w in s for w in ('連結', '哪裡看', '在哪', '報告', '資料', '來源', '試算表', '行事曆')): return f'完整報告與免費 ETF 除息行事曆都在網站：{SITE} ，內容僅供參考，非投資建議。', ''
    if any(w in s for w in ('謝謝', '感謝', '讚', '推')) and len(s) < 30: return '謝謝你的回饋！', ''
    if on_question and len(s) >= 6 and 'http' not in s:   # 提問文下的意見：引述對方一個具體點＋追問（仍須人工核准）
        point = re.split(r'[，。！？!?\n]', s)[0][:20]
        if len(point) >= 4: return f'你提到「{point}」，這點值得追蹤。你會先看哪個訊號來判斷？', ''
    return '', 'needs_human:無法歸類'
def draft():
    rows = load(); n = 0
    last = sorted((r for r in rows if r.get('reviewed_at')), key=lambda r: r['reviewed_at'])[-3:]
    if len(last) == 3 and all(r['status'] == 'rejected' for r in last): print('連續 3 則草稿被退回，停止自動擬稿（人工 edit＋approve 一則即恢復）'); return
    for r in rows:
        if r['status'] == 'pending' and not r['draft'] and not r['note']:
            r['draft'], r['note'] = make_draft(r['text'], r.get('on_question')); n += 1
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
def blocked(rows, r, now):
    """回傳擋下原因（字串），可送回 ''。"""
    sent = [(time.mktime(time.strptime(x['sent_at'], '%Y-%m-%dT%H:%M:%S')), x) for x in rows if x['status'] == 'sent' and x.get('sent_at')]
    if os.path.exists(BF) and now < json.load(open(BF)).get('until', 0): return '熔斷中（24h）'
    h = time.localtime(now).tm_hour
    if h >= 23 or h < 7: return '靜默時段 23:00–07:00'
    if sum(1 for t, _ in sent if time.strftime('%F', time.localtime(t)) == time.strftime('%F', time.localtime(now))) >= DAILY_MAX: return f'達每日上限 {DAILY_MAX}'
    if sum(1 for t, _ in sent if now - t < 3600) >= HOURLY_MAX: return f'達每小時上限 {HOURLY_MAX}'
    if len(r['draft'].strip()) > DRAFT_MAX: return f'skip:草稿超過 {DRAFT_MAX} 字'
    if sum(1 for t, x in sent if x.get('user') == r.get('user') and now - t < 86400) >= USER_MAX_24H: return 'skip:同一人 24h 已達上限'
    return ''
def trip(err):
    if err.get('ERR') in (403, 429) or err.get('code') in (4, 17, 32, 368, 613):
        json.dump(dict(until=time.time() + 86400, at=time.strftime('%FT%T'), why=str(err)[:200]), open(BF, 'w'), ensure_ascii=False)
        notify(f'⛔ Threads 回覆熔斷 24h：{str(err)[:150]}'); return True
    return False
def send(dry=False):
    rows = load(); todo = sorted((r for r in rows if r['status'] == 'approved' and r['draft'].strip()), key=lambda r: not r.get('on_question'))
    if not todo: print('沒有已核准草稿'); return
    if not dry and os.environ.get('THREADS_REPLY_CONFIRM') != 'yes-send': raise SystemExit('未確認（需 THREADS_REPLY_CONFIRM=yes-send），拒絕送出')
    done = 0
    for r in todo:
        why = blocked(rows, r, time.time())
        if why.startswith('skip:'): print('略過', r['reply_id'][-6:], why[5:]); continue
        if why: print('停止送出:', why); break
        text = r['draft'].strip() + SUFFIX
        if dry: print('[dry] 將回覆', r['reply_id'][-6:], '→', text); continue
        last = max((time.mktime(time.strptime(x['sent_at'], '%Y-%m-%dT%H:%M:%S')) for x in rows if x.get('sent_at')), default=0)
        if done or time.time() - last < GAP[0]:
            wait = max(0, last + random.randint(*GAP) - time.time()); print(f'間隔等待 {int(wait)}s'); time.sleep(wait)
            why = blocked(rows, r, time.time())
            if why: print('停止送出:', why); break
        c = api('me/threads', post=dict(media_type='TEXT', text=text, reply_to_id=r['reply_id']))
        if 'id' not in c:
            r['status'] = 'failed'; r['note'] = str(c)[:120]; save(rows); print('建立失敗', r['reply_id'][-6:], c)
            if trip(c): break
            continue
        time.sleep(5); p = api('me/threads_publish', post=dict(creation_id=c['id']))
        if 'id' in p:
            now = time.strftime('%FT%T'); r.update(status='sent', sent_at=now, sent_id=p['id'], published_id=p['id'], published_at=now, reply=text); done += 1; save(rows); print('已送出', r['reply_id'][-6:])
        else:
            r['status'] = 'failed'; r['note'] = str(p)[:120]; save(rows)
            if trip(p): break
    save(rows)
def main():
    a = sys.argv[1:]; c = a[0] if a else ''
    if c == 'fetch': fetch(int(a[1]) if len(a) > 1 else 7)
    elif c == 'draft': draft()
    elif c == 'list':
        for r in sorted(load(), key=lambda r: not r.get('on_question')):
            if len(a) < 2 or r['status'] == a[1]: print(r['reply_id'][-6:], r['status'], '提問文' if r.get('on_question') else '一般', r['user'], '|', r['text'][:60].replace('\n', ' '), '| 草稿:', r['draft'][:50], r['note'])
    elif c in ('approve', 'reject', 'edit'):
        rows = load(); r = find(rows, a[1])
        if c == 'approve':
            if not r['draft'].strip(): raise SystemExit('無草稿，先 edit')
            if len(r['draft'].strip()) > DRAFT_MAX: raise SystemExit(f'草稿超過 {DRAFT_MAX} 字，先 edit')
            r['status'] = 'approved'; r['approved_at'] = r['reviewed_at'] = time.strftime('%FT%T'); r['approver'] = a[2] if len(a) > 2 else getpass.getuser()
        elif c == 'reject': r['status'] = 'rejected'; r['reviewed_at'] = time.strftime('%FT%T')
        else:
            if len(a[2].strip()) > DRAFT_MAX: raise SystemExit(f'草稿超過 {DRAFT_MAX} 字')
            r['draft'] = a[2]; r['note'] = 'edited_by_human'
        save(rows); print('ok', r['status'])
    elif c == 'daily':   # timer 用：抓留言＋擬稿（絕不送出），並把待人工處理數寫到 reply_queue/PENDING.txt
        fetch(7); draft(); rows = load(); n = sum(1 for r in rows if r['status'] == 'pending'); ok = sum(1 for r in rows if r['status'] == 'pending' and r['draft'])
        new = [r for r in rows if r['status'] == 'pending' and not r.get('notified')]
        if new and os.environ.get('THREADS_QUEUE_NOTIFY', '1') == '1':
            lines = [f"• {'[提問文] ' if r.get('on_question') else ''}@{r['user']}：{r['text'][:30].replace(chr(10), ' ')}（{'已擬稿' if r['draft'] else '需人工回覆'}）" for r in sorted(new, key=lambda r: not r.get('on_question'))[:5]]
            if notify(f"💬 Threads 有 {len(new)} 則新留言待你審核（只擬稿，不會自動送出）：\n" + '\n'.join(lines) + "\n審核：threads_reply_queue.py list pending → approve ID → send"):
                for r in new: r['notified'] = True
                save(rows)
        open(f'{Q}/PENDING.txt', 'w').write(f"{time.strftime('%F %T')} 待處理 {n} 則（已有草稿 {ok}）；人工審核：threads_reply_queue.py list pending / approve ID / send\n"); print(open(f'{Q}/PENDING.txt').read().strip())
    elif c == 'send': send('--dry' in a)
    else: print(__doc__)
if __name__ == '__main__': main()
