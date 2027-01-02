#!/usr/bin/env python3
"""完播率三招＋一支一事的行為測試（2026-12-31）。只組旁白與 HTML，不配音、不渲染、不發布、不寫 state。
用法: python3 video/tools/test_retention.py（需本機 ~/work/impact-radar-video 的 vendor／venv）"""
import glob, html, json, os, re, shutil, sys, tempfile, wave
V = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
T = tempfile.mkdtemp(prefix='retention-')
for f in glob.glob(f'{V}/impact-radar-video/*.py') + glob.glob(f'{V}/impact-radar-video/*.json') + glob.glob(f'{V}/trend-video-sched/*.py'):
    shutil.copy(f, T)
sys.path.insert(0, T); sys.path.append(os.path.expanduser('~/work/impact-radar-video/vendor'))
json.dump({}, open(f'{T}/config.json', 'w'))
import retention as RT, narration as N, redesign as RD, redesign_board as BD, hfvideo as HF, subtext as ST, trendnarr, trend_page, follow_hook as FH
import frame_words as FW, redesign_trend as TR   # PROD 路徑的模組已先由上面 import 佔位，不會吃到線上版
bad = 0
def ok(name, cond, extra=''):
    global bad; bad += not cond; print('PASS' if cond else 'FAIL', name, '' if cond else extra)

def wavs(d, lines, sec=None):
    os.makedirs(f'{d}/wav', exist_ok=True)
    for k, l in enumerate(lines):
        with wave.open(f'{d}/wav/{k:04d}.wav', 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * int(16000 * (sec or max(1.5, len(l) * 0.17))))

def max_gap(doc, total):
    """主舞台（字幕以外）兩次變化之間最長秒數；變化＝換卡、節拍 tween。"""
    t = [float(x) for x in re.findall(r'class="beat[^"]*" id="[^"]+" data-start="([\d.]+)"', doc)]
    for line in doc.split('\n'):
        m = re.match(r'tl\.(?:fromTo|set)\("#(b\d+[^"]*|hk[^"]*)".*,([\d.]+)\);$', line)
        if m: t.append(float(m.group(2)))
    t = sorted(set(t + [0, total]))
    g, at = max((b - a, a) for a, b in zip(t, t[1:]))
    if g > 3: print('  gap', g, at, re.findall(rf'data-start="{at:.3f}"[^\n]{{0,200}}', doc)[:3], re.findall(rf'[^\n]*,{at:.2f}\);', doc)[:4])
    return g

def cards(doc):
    return [html.unescape(re.sub(r'<[^>]+>', ' ', x)).strip() for x in re.findall(r'<div class="kwbig[^"]*"[^>]*>(.*?)</div>', doc)]

samples = sorted(glob.glob(f'{V}/impact-radar-video/tests/sample_04*.txt'))
for s in samples:
    name = os.path.basename(s)[7:-4]; text = open(s, encoding='utf-8').read()
    try: p, lines = N.build(text)
    except ValueError: continue
    roles = HF.split_roles(lines); q = [l for l in lines if RT.split_q(l)[1]]; a = RT.split_a(lines[-1])[0]
    ok(f'{name} 中段一個問題', len(q) == 1 and lines.index(q[0]) == min(x for x in (roles['ben'], roles['harm'], roles['hz'][0]) if x is not None) - 1, str(q))
    ok(f'{name} 無禁用框架字眼', not FW.hits(*lines), str(FW.hits(*lines)))
    ok(f'{name} 結尾直接結論且在聲明與追蹤之前', a and lines[-1].index(a) < lines[-1].index(N.DISCLAIMER) < lines[-1].index('追蹤我'), lines[-1])
    body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，', '', a).rstrip('。')
    ok(f'{name} 結論出自報告且不重唸', N.sanitize(body) and sum(body in l for l in lines) == 1 and body in N.sanitize(N.zh(text)), body)
    d = f'{T}/{name}'; wavs(d, lines); shutil.copy(s, f'{d}/04_final.txt')
    for rhythm in ('v2', 'v1'):
        total, _ = RD.build('A', d, '2026-12-31', f'{d}/hd', lines=lines, rhythm=rhythm); doc = open(f'{d}/hd/index.html', encoding='utf-8').read()
        g = max_gap(doc, total); ok(f'{name} A 版 {rhythm} 主舞台 ≤3 秒必有變化', g <= 3.0, f'{g:.2f}')
        c = [x for x in cards(doc) if '追蹤' not in x and '不構成' not in x]
        dup = [x for x, y in zip(c, c[1:]) if x == y]
        ok(f'{name} A 版 {rhythm} 字卡不連續重複、不拿年份當重點', not dup and not any(re.fullmatch(r'20\d\d年?', x) for x in c), str(c))
        ok(f'{name} A 版 {rhythm} 問句卡與結論卡', 'class="ask"' in doc and 'class="ans"' in doc)
        ok(f'{name} A 版 {rhythm} 畫面無禁用字眼', not FW.hits(FW.visible(doc)), str(FW.hits(FW.visible(doc))))
    total = BD.build(d, '2026-12-31', f'{d}/bd', lines=lines, rhythm='v2'); doc = open(f'{d}/bd/index.html', encoding='utf-8').read()
    g = max_gap(doc, total); ok(f'{name} 看板版 ≤3 秒必有變化', g <= 3.0, f'{g:.2f}')
    ok(f'{name} 看板版問句卡、畫面無禁用字眼', 'class="ask"' in doc and not FW.hits(FW.visible(doc)), str(FW.hits(FW.visible(doc))))

# 一支只講一件事
text = open(f'{V}/impact-radar-video/tests/sample_04_20261231_e1.txt', encoding='utf-8').read()
p, lines = N.build(text)
ok('旁支公司句剔除（台積電代工價）', not any(l.startswith('台積電') for l in lines) and any('矽晶圓廠能否比照' in l for l in lines), str(lines))
long = ['第一句。'] + [f'同一件事的第{i}個面向說明。' for i in range(8)]
got = RT.one_topic(long, '', []); ok('超量裁剪：句數上限、首句保留', len(got) == RT.MAX_SENTS and got[0] == '第一句。')
ok('首句自己提到的公司不算旁支', len(RT.one_topic(['台積電與聯電同步調價。', '聯電下季跟進。'], '', [])) == 2)
# 數字開場
L2 = ['外資提款164億，誰撐盤？'] + N.build(open(samples[0], encoding='utf-8').read())[1][1:]
d = f'{T}/hero'; wavs(d, L2); shutil.copy(samples[0], f'{d}/04_final.txt'); RD.build('A', d, '2026-12-31', f'{d}/hd', lines=L2)
ok('鉤子數字上第 0 格', 'class="hero"' in open(f'{d}/hd/index.html', encoding='utf-8').read())

# 新趨勢
ok('問句式題目只唸結果', RT.lead_with_result('記憶體超級循環結束了嗎：集邦估DRAM漲幅剩個位數') == '集邦估DRAM漲幅剩個位數' and RT.lead_with_result('AI代理開始自己付款') == 'AI代理開始自己付款')
for s in sorted(glob.glob(f'{V}/trend-video-sched/tests/sample_trend_*.txt')):
    name = os.path.basename(s); t = trend_page.parse_trend(s); L, R = trendnarr.build(t)
    ok(f'{name} 首句不先唸欄目名', not L[0].startswith(('新趨勢', '今日新趨勢')), L[0])
    asks = [k for k, v in R['leads'].items() if v.endswith('？')]
    ok(f'{name} 中段自然問句、結尾章不問', asks and set(asks) <= {R['chapters'][1][0], R['chapters'][2][0]} and all(L[k].startswith(R['leads'][k]) for k in asks), str(R['leads']))
    ok(f'{name} 旁白無禁用框架字眼', not FW.hits(*L), str(FW.hits(*L)))
    d = f'{T}/{name}'; wavs(d, L)
    total = TR.build(L, R, {}, f'{d}/wav', f'{d}/hd', '2026-12-31', 'v2'); doc = open(f'{d}/hd/index.html', encoding='utf-8').read()
    g = max_gap(doc, total); ok(f'{name} RT 版 ≤3 秒必有變化', g <= 3.0, f'{g:.2f}')
    ok(f'{name} RT 版畫面無禁用字眼、問句上大字卡', not FW.hits(FW.visible(doc)) and any(R['leads'][k].rstrip('？')[:4] in ''.join(cards(doc)).replace(' ', '') for k in asks), str(FW.hits(FW.visible(doc))))
    c = [x for x in cards(doc) if '追蹤' not in x]; ok(f'{name} 字卡不連續重複', not [x for x, y in zip(c, c[1:]) if x == y], str(c))

# 守門本身
ok('守門擋框架句式', all(FW.hits(x) for x in ('第一維度，改了什麼。', '答案揭曉：觀察法說會。', '答案最後揭曉', '最後答案揭曉', '先留一個問題：', '4 個維度拆解', '維度 1/4', '完整四維度分析')))
ok('守門不誤擋一般用詞', not FW.hits('競爭維度太多。', '財報下週揭曉。', '市場在找答案。', '這是三個面向之一。'))
try: FW.check('第二維度'); ok('check 丟例外', False)
except ValueError: ok('check 丟例外', True)
# 開關
json.dump({'retention': False}, open(f'{T}/config.json', 'w'))
p, lines = N.build(text)
ok('retention=false → 原旁白', not any(RT.split_q(l)[1] for l in lines) and any(l.startswith('台積電') for l in lines))
shutil.rmtree(T); print('FAIL', bad) if bad else print('ALL PASS'); sys.exit(1 if bad else 0)
