"""每週長片演練與單元測試（不產片、不上傳、不發 Telegram）。佇列用暫存目錄副本。執行: python3 -I tests/test_longform.py"""
import json, os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
import longform_decode as D, longform_calc as C
REAL = os.path.expanduser('~/work/repos/impact-radar/docs/longform_queue.json')

def stub(mode, q, cmd='run'):
    r = subprocess.run([sys.executable, '-I', f'{H}/longform_weekly.py', cmd], capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, LONGFORM_STUB=mode, LONGFORM_QUEUE=q))
    out = '\n'.join(l for l in r.stdout.splitlines() if ' 取題 ' in l or 'ALERT' in l or '跳過' in l or '完成' in l or '次失敗' in l)
    print(f'--- {mode} {cmd} rc={r.returncode}\n{out}'); return r.returncode, r.stdout

def dated(q): return [(i['rank'], i['status'], i.get('video_id')) for i in json.load(open(q))['items'] if i['publish_date']]

with tempfile.TemporaryDirectory() as td:
    for mode in ('ok', 'fail-produce', 'fail-upload'):
        os.mkdir(f'{td}/{mode}'); q = f'{td}/{mode}/q.json'
        d = json.load(open(REAL))
        for i in d['items']: i.update(status='pending', publish_date=None, video_id=None)   # 演練一律從乾淨佇列開始
        json.dump(d, open(q, 'w'), ensure_ascii=False)
        rc, out = stub(mode, q); print('佇列', dated(q))
        if mode == 'ok':
            assert rc == 0 and dated(q) == [(2, 'uploaded', 'STUBVIDEOID')] and '取題 #2' in out and '[ALERT-STUB]' not in out   # 題目充足不告警
            rc, out = stub(mode, q); assert rc == 0 and '防重複' in out and len(dated(q)) == 1
        else:
            assert rc == 1 and dated(q)[0][1] == 'pending' and '第 2 次失敗' in out and '[ALERT-STUB]' in out

    os.mkdir(f'{td}/low'); q = f'{td}/low/q.json'; d = json.load(open(REAL))
    for i in d['items']:
        i.update(status='pending', publish_date=None, video_id=None)
        if i['rank'] not in (2, 18): i.update(generator=None, facts=[])
    json.dump(d, open(q, 'w'), ensure_ascii=False); rc, out = stub('ok', q); assert rc == 0 and '[ALERT-STUB]' in out and '<4' in out   # 低水位告警
    os.mkdir(f'{td}/skip'); q = f'{td}/skip/q.json'; d = json.load(open(REAL))
    for i in d['items']: i.update(status='pending', publish_date=None, video_id=None)
    json.dump(d, open(q, 'w'), ensure_ascii=False); rc, out = stub('fail-produce', q); assert rc == 1 and '改用 #' in out   # 查證／產製失敗改取下一題

    # 記憶體不足：不換題、不重試，題目留在本場次
    os.mkdir(f'{td}/mem'); q = f'{td}/mem/q.json'; d = json.load(open(REAL))
    for i in d['items']: i.update(status='pending', publish_date=None, video_id=None)
    json.dump(d, open(q, 'w'), ensure_ascii=False); rc, out = stub('fail-memory', q)
    assert rc == 1 and '改用 #' not in out and '第 1 次失敗' not in out and dated(q) == [(2, 'pending', None)] and '[ALERT-STUB]' in out

import longform_weekly as W
W.log = lambda s: None; W.time.sleep = lambda s: None
W.mem_avail = lambda: 6.4; W.mem_wait('配音'); W.mem_wait('渲染')   # 本機常態可用量必須放行
W.mem_avail = lambda: 2.0
try: W.mem_wait('配音', tries=2); raise SystemExit('應失敗')
except W.MemoryShort as e: print('記憶體護欄:', e)

facts = [{'text': f'某公司 2026 年量產 {i} 條產線。', 'source_url': 'u', 'check': [f'量產{i}條', '2026', str(i)]} for i in range(1, 8)]
page = lambda u: ''.join(f'量產{i}條' for i in range(1, 7)) + '2026'
v = D.verify_facts(facts, page); assert len(v) == 6
kept = D.guard(['公司 2026 年量產 3 條產線。', '營收成長 45%。', '訂單約三百億。', '推論：方向值得觀察。'], v)
assert kept == ['公司 2026 年量產 3 條產線。', '推論：方向值得觀察。'], kept
try: D.build({'title': 't', 'facts': facts[:3]}, fetch=page, ask=None); raise SystemExit('應失敗')
except RuntimeError as e: print('decode 事實不足不上片:', e)
assert C.need(40000, 3.34, 27.71)['lots'] == 144 and C.need(40000, 1.77, 27.71)['lots'] == 272
assert C.speak('00878 月領 4 萬，2 張') == '零零八七八月領四萬，兩張', C.speak('00878 月領 4 萬，2 張')
assert C.speak('3,992,240 元') == '三百九十九萬兩千兩百四十元'

import longform_render as R, wave
with tempfile.TemporaryDirectory() as td:
    os.mkdir(f'{td}/wav')
    for k in range(2):
        with wave.open(f'{td}/wav/{k:04d}.wav', 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * 16000)
    json.dump(dict(lines=['台積電受惠，良率穩。', '以上僅供參考。'],
                   chapters=[dict(title='結論', n=2, panel=dict(title='結論', rows=[['項目', '數字', 0]]))]),
              open(f'{td}/script.json', 'w', encoding='utf-8'), ensure_ascii=False)
    tot = R.build(td, '2027-01-03', f'{td}/comp')
    cap = json.load(open(f'{td}/comp/captions.json', encoding='utf-8'))
    assert tot > 2 and cap['rhythm'] == 'long' and len(cap['cues']) == 2
    assert os.path.exists(f'{td}/comp/index.html')

print('ALL PASS')
