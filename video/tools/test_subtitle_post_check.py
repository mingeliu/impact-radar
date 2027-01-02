#!/usr/bin/env python3
"""字幕顯示層、節奏、上架後檢視的行為測試（2026-12-30）。用暫存目錄與合成影片，不連外、不發布、不送通知。
用法：python3 test_subtitle_post_check.py（需本機 ~/work/impact-radar-video 的 vendor／venv 與 ffprobe）"""
import json, os, shutil, subprocess, sys, tempfile

H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'impact-radar-video')
LIVE = os.path.expanduser('~/work/impact-radar-video')
T = tempfile.mkdtemp(prefix='postcheck-')
for f in os.listdir(H):
    if f.endswith(('.py', '.json')):
        shutil.copy(f'{H}/{f}', T)
for d in ('vendor', 'venv'):
    os.symlink(f'{LIVE}/{d}', f'{T}/{d}')
os.environ.update(POSTCHECK_PROD=T, POSTCHECK_TREND=f'{T}/trend', POSTCHECK_DIR=f'{T}/post-check')
sys.path.insert(0, T)
import subtext as ST, post_check as PC, loudness

fails = []
def check(name, cond, extra=''):
    print(('OK  ' if cond else 'FAIL') + f' {name}' + (f'｜{extra}' if extra and not cond else ''))
    if not cond: fails.append(name)

# ---- 標點清除 ----
check('中文標點拿掉、子句留空隔', ST.clean('台積電、創意受惠，聯發科承壓。') == '台積電\u2002創意受惠\u2002聯發科承壓')
check('引號與問號拿掉', ST.clean('所謂「實體AI」是什麼？') == '所謂實體AI是什麼')
check('小數、千分位、百分號、連字號保留', ST.clean('營收3.5億、2,933億美元、成長8%，世芯-KY。') == '營收3.5億\u20022,933億美元\u2002成長8%\u2002世芯-KY')
check('詞內原有空格維持一般空格', ST.clean('CES 2027台廠參展清單，') == 'CES 2027台廠參展清單')
check('has_punct 抓得到', ST.has_punct('受益股：') and not ST.has_punct('受益股 3.5'))

# ---- 斷行不拆詞 ----
def rows(t, keep=()): return [ST.clean(r) for r in ST.rows_of(t, keep)]
for text, words in (('等於承認帳號與金鑰資料有外洩風險。', ['金鑰', '帳號']), ('市場對台灣供應鏈的地緣不確定性重新定價。', ['地緣', '供應鏈']),
                    ('開發者仍要自己複製、貼上、執行、除錯。', ['複製']), ('把授權決策從應用程式碼裡抽出來。', ['程式碼']),
                    ('調漲代工報價百分之五至百分之十，反映先進製程供不應求。', ['百分之五至百分之十', '製程']),
                    ('CES 2027於2027年1月6日在拉斯維加斯登場。', ['CES 2027', '2027年1月6日', '拉斯維加斯'])):
    r = rows(text)
    check(f'不拆詞 {words}', all(any(w in x for x in r) for w in words) and all(len(ST.bare(x)) <= 11 for x in r), str(r))
    check(f'斷行不漏字 {words[0]}', ''.join(ST.rows_of(text)) == text, str(ST.rows_of(text)))

# ---- 節奏 ----
L = ['台積電受惠。', '傳出調漲百分之五。', '一般句子。', '受益股：台積電。', '以上僅供資訊參考。']
g = ST.gaps(L, 'v2')
check('v1 停頓不變', ST.gaps(L, 'v1') == [0.3] * 5)
check('數字停留、名單前換段較長', g[1] > g[4] and g[2] == 0.45 and g[0] == 0.45, str(g))
segs = ST.segments('調漲代工報價百分之五至百分之十，反映先進製程供不應求。', (), 'v2')
check('v2 每段一行', all(len(s) == 1 for s in segs), str(segs))
tm = ST.timing(segs, 6.0)
bt = ST.beats(segs, tm)
check('含數字的段落自成一拍', any(b[3] and '百分之' in b[3] for b in bt), str(bt))
check('節拍覆蓋整句', abs(sum(b[1] for b in bt) - 6.0) < 1e-6 and ''.join(b[2] for b in bt) == ''.join(''.join(s) for s in segs))
check('名單句整句一拍（卡片不重播）', len(ST.beats(segs, tm, True)) == 1)
import array
pcm = array.array('h', [8000] * 16000 * 2 + [0] * 4800 + [8000] * 16000 * 2).tobytes()   # 2.0–2.3s 靜音
t2 = ST.timing([['一二三四五'], ['六七八九十']], 4.3, pcm)
check('切點貼齊實際停頓', abs(t2[1][0] - 2.3) < 0.05, str(t2))

calls = []
def boom(r):
    calls.append(r)
    if r == 'v2': raise RuntimeError('渲染失敗')
    return 'ok'
json.dump({}, open(f'{T}/config.json', 'w'))
check('v2 失敗退 v1', ST.attempt(boom, f'{T}/config.json') == 'ok' and calls == ['v2', 'v1'], str(calls))
json.dump({'rhythm': 'v1'}, open(f'{T}/config.json', 'w')); calls.clear(); ST.attempt(boom, f'{T}/config.json')
check('config rhythm=v1 不跑 v2', calls == ['v1'])
json.dump({}, open(f'{T}/config.json', 'w'))
try: ST.write_captions(T, ['完整的一句話。'], [(0, 1, ['完整的一句'], 0)], 'v2', 1); check('字幕漏字要丟例外', False)
except ValueError: check('字幕漏字要丟例外', True)

# ---- 上架後檢視（合成影片）----
FF = loudness.ffmpeg()
def make(key, rows_, lines, gain_lufs=-14, video_src='testsrc=size=1080x1920:rate=10:duration=3'):
    wd = f'{T}/out/{key}'; os.makedirs(f'{wd}/rd_A', exist_ok=True); os.makedirs(f'{T}/state', exist_ok=True)
    open(f'{wd}/lines.txt', 'w').write('\n'.join(lines) + '\n')
    json.dump(dict(rhythm='v2', total=3, lines=lines, cues=[dict(t=0, d=3, rows=rows_, line=0)]), open(f'{wd}/rd_A/captions.json', 'w'), ensure_ascii=False)
    v = f'{wd}/video.mp4'
    subprocess.run([FF, '-y', '-v', 'error', '-f', 'lavfi', '-i', video_src, '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3', '-af', f'loudnorm=I={gain_lufs}:TP=-3', '-ar', '48000', '-shortest', '-pix_fmt', 'yuv420p', v], check=True)
    json.dump(dict(video=v, renderer='redesign', style='RA'), open(f'{T}/state/{key}.video.json', 'w'))

sent = []
PC.notify = lambda text: sent.append(text)
def run(key, *flags):
    sys.argv = ['post_check.py', key, *flags]
    rc = PC.main(); return rc, json.load(open(f'{T}/post-check/{key[:10]}/{key}.json'))
def bad_items(rec): return {c['item'] for c in rec['checks'] if c['status'] == 'FAIL'}

make('2027-01-01', ['台積電受惠'], ['台積電受惠。'])
rc, rec = run('2027-01-01', '--notify')
check('正常片 PASS、不通知', rc == 0 and rec['result'] == 'PASS' and not sent, str(rec['checks']))
check('三張抽幀與 md 紀錄存在', all(os.path.getsize(p) > 1000 for p in rec['frames'].values()) and len(rec['frames']) == 3 and os.path.exists(f'{T}/post-check/2027-01-01/2027-01-01.md'))

make('2027-01-02', ['台積電受惠，', '分級A:6與D:3'], ['台積電受惠，聯發科承壓。'], gain_lufs=-30, video_src='color=black:size=1080x1920:rate=10:duration=3')
rc, rec = run('2027-01-02', '--notify')
want = {'字幕標點', '字幕殘碼', '字幕截斷', '響度', '畫面 第 0 格', '畫面 中段', '畫面 結尾'}
check('異常片各項都抓到', rc == 1 and want <= bad_items(rec), str(bad_items(rec)))
check('異常發一則通知', len(sent) == 1 and '2027-01-02' in sent[0])
run('2027-01-02', '--notify')
check('同樣異常不重複通知', len(sent) == 1)

rc, rec = run('2027-01-03')
check('沒有 marker 記 FAIL 不崩潰', rc == 1 and rec['result'] == 'FAIL')

# 長片（16:9，旁白在 script.json，無 lines.txt）
lwd = f'{T}/out/long-weekly-2027-01-03'; os.makedirs(f'{lwd}/comp', exist_ok=True)
json.dump(dict(lines=['台積電受惠。']), open(f'{lwd}/script.json', 'w'), ensure_ascii=False)
json.dump(dict(rhythm='long', total=3, lines=['台積電受惠。'], cues=[dict(t=0, d=3, rows=['台積電受惠'], line=0)]), open(f'{lwd}/comp/captions.json', 'w'), ensure_ascii=False)
json.dump(dict(total=3, lufs=-14.0, true_peak=-1.5, target=-14.0), open(f'{lwd}/render.json', 'w'))
subprocess.run([FF, '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=1920x1080:rate=10:duration=3', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3', '-af', 'loudnorm=I=-14:TP=-3', '-ar', '48000', '-shortest', '-pix_fmt', 'yuv420p', f'{lwd}/video.mp4'], check=True)
sys.argv = ['post_check.py', 'long-weekly-2027-01-03']
rc = PC.main(); rec = json.load(open(f'{T}/post-check/2027-01-03/long-weekly-2027-01-03.json'))
check('長片讀 script.json 且 16:9 PASS', rc == 0 and rec['result'] == 'PASS', str(rec['checks']))

check('summary 供每日分析引用', set(PC.summary('2027-01-02')) == {'2027-01-02'})
logs, alerts = [], []
PC.HERE, keep = '/nonexistent', PC.HERE
PC.after_publish('2027-01-01', logs.append, alerts.append); PC.HERE = keep
check('檢視程式壞掉只告警、不丟例外', len(alerts) == 1)

print(f'暫存目錄保留：{T}')
print('失敗 %d 項' % len(fails) if fails else '全部通過')
sys.exit(1 if fails else 0)
