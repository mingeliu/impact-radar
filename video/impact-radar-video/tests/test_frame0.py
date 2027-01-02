#!/usr/bin/env python3
"""守門（2026-12-28）：A 版與看板版第 0 格不得空白（首畫面與首段字幕不從透明淡入）；時間軸關鍵詞不得詞中截斷。只組 HTML，不渲染。"""
import json, os, re, shutil, sys, tempfile, wave
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.append(os.path.expanduser('~/work/impact-radar-video/vendor'))   # jieba 不入庫，借產線 vendor
import redesign, redesign_board, narration
fx = {m['key']: m for m in json.load(open(f'{HERE}/sample_yt_title_20261228.json', encoding='utf-8'))}
bad = 0
def ok(cond, name):
    global bad
    bad += not cond; print('PASS' if cond else 'FAIL', name)
tmp = tempfile.mkdtemp()
for n, key, build in (('e2', '2026-12-28-e2', lambda wd, out, l: redesign.build('A', wd, '2026-12-28', out, lines=l)),
                      ('e1', '2026-12-28', lambda wd, out, l: redesign_board.build(wd, '2026-12-28', out, lines=l))):
    wd = f'{tmp}/{n}'; os.makedirs(f'{wd}/wav'); lines = fx[key]['lines']
    shutil.copyfile(f'{HERE}/sample_04_20261228_{n}.txt', f'{wd}/04_final.txt')
    own = narration.listed(narration.first_event(open(f'{wd}/04_final.txt', encoding='utf-8').read())); kept = []   # 舊稿名單含族群泛稱：照現行規則濾掉
    for l in lines:
        if l.startswith(('受益股：', '受害股：')):
            head, names = l.split('：', 1); names = [x for x in names.rstrip('。').split('、') if x in own]
            if names: kept.append(f'{head}：{"、".join(names)}。')
        else: kept.append(l)
    lines = kept
    for k in range(len(lines)):
        with wave.open(f'{wd}/wav/{k:04d}.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * 48000)
    build(wd, f'{wd}/hd', lines)
    html = open(f'{wd}/hd/index.html', encoding='utf-8').read()
    hidden = re.findall(r'tl\.fromTo\("#(?:u\d+|b\d+i)",\{opacity:0[^;]*,0\.00\);', html)
    ok(not hidden and 'tl.fromTo("#b0i",{opacity:1' in html, f'{n} 第 0 格可見 {hidden}')
# 新趨勢 RT 版（14:00）
sys.path.insert(0, os.path.join(HERE, '..', '..', 'trend-video-sched'))
import redesign_trend
L = ['新趨勢：測試題目。', '第一個維度說明。', '第二個維度說明。', '第三個維度說明。', '第四個維度說明。', '完整分析請看新趨勢頁。']
R = dict(chapters=[(k, k) for k in range(1, 5)], names=['技術根因', '應用場景', '現實盲點', '未來演進'], hook=0, disc=5)
wd = f'{tmp}/rt'; os.makedirs(f'{wd}/wav')
for k in range(len(L)):
    with wave.open(f'{wd}/wav/{k:04d}.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b'\0\0' * 48000)
redesign_trend.build(L, R, {}, f'{wd}/wav', f'{wd}/hd', '2026-12-28')
html = open(f'{wd}/hd/index.html', encoding='utf-8').read()
ok('tl.fromTo("#hk .bi",{opacity:1' in html and not re.search(r'tl\.fromTo\("#(?:u\d+|hk \.bi)",\{opacity:0[^;]*,0(?:\.00)?\);', html), 'RT 第 0 格可見')
body = '若資料中心投資放緩或美國貿易政策改變，單一品類集中的風險會浮現。'
kw = redesign_board.keyword(body, body, 0)
if redesign_board.O._jieba(): ok(kw == '若資料中心投資', f'關鍵詞不截詞: {kw}')
else: print('SKIP 關鍵詞不截詞（無 jieba）')
shutil.rmtree(tmp); sys.exit(1 if bad else 0)
