#!/usr/bin/env python3
"""追蹤理由句＋標題公式行為測試（不連網、不發布、不寫 state）。用法: python3 video/tools/test_follow_hook.py"""
import csv, glob, importlib.util, os, sys, tempfile
V = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for d in ('impact-radar-video', 'social-publish', 'trend-video-sched', 'analytics'): sys.path.insert(0, f'{V}/{d}')
import follow_hook as FH, narration as N, platform_copy as PC, trendnarr, trend_page, redesign as RD, hfvideo as HF, follow_review as FR
PC._LIVE['ok'] = False
bad = 0
def ok(name, cond, extra=''):
    global bad; bad += not cond; print('PASS' if cond else 'FAIL', name, extra)

# 句子本身：每個模板×類別都完整、過 TTS 清理不變、沒有做不到的承諾
for kind, table in (('morning', FH.MORNING), ('trend', FH.TREND)):
    for s in [FH.TEMPLATE[kind][0].format(t=w) for _, w, _ in table] + [FH.TEMPLATE[kind][1]]:
        ok('句子分行不切詞', all(len(''.join(r)) >= 4 for seg in RD.seg_text(s) for r in seg) and len(RD.seg_text(s)) <= 2 and all(len(r) >= 3 for r in RD.wrap_head(s.rstrip('。'), ('追蹤我', '開盤前', '新趨勢'), 9)), s)
        ok('句子', N.sanitize(s) == s and len(s) <= 32 and not any(x in s for x in ('對答案', '認錯', '公布', '必漲', '飆')), s)

# 晨報：旁白尾句、meta、各平台文案同一句
text = open(f'{V}/impact-radar-video/tests/sample_04_20261228_e2.txt', encoding='utf-8').read()
p, lines = N.build(text); m = N.meta(p, '2026-12-31', lines); f = m['follow']
ok('晨報尾句＝聲明＋追蹤句', f and lines[-1].endswith(N.DISCLAIMER + f), lines[-1])
ok('版式角色不變', HF.split_roles(lines)['disc'] == len(lines) - 1)
ok('split 可拆回', FH.split(lines[-1])[1] == f and FH.split(lines[-1])[0].endswith(N.DISCLAIMER))
ok('字幕分段含整句', ''.join(x for s in RD.seg_text(f) for x in s) == f)
for name, t in (('YT', PC.yt(m, '2026-12-31')['description']), ('IG', PC.ig(m, '2026-12-31')['caption']), ('Threads', PC.threads(m, '2026-12-31')['text']), ('FB', PC.fb_caption(m, '2026-12-31'))):
    ok(f'{name} 文案同句且只出現一次', t.count(f) == 1)
ok('Threads 未超 500 被截', '#AI生成' in PC.threads(m, '2026-12-31')['text'])
for pub in ('impact-radar-video/fb_video_publish.py', 'hermes/video_publish/fb_video_publish.py'):
    src = open(f'{V}/{pub}', encoding='utf-8').read(); ns = {}
    exec(src[src.index('def follow_line'):src.index('def feed_post')], ns)
    ok(f'{pub} 動態文案', all(f in ns[fn](dict(m, yt_url='u')) for fn in ('feed_msg', 'feed_msg_nolink')) and '追蹤我' not in ns['feed_msg'](dict(m, follow='')))

# 失敗退路
real = FH.make
FH.make = lambda *a: 1 / 0
p2, l2 = N.build(text); ok('生成丟例外 → 原結尾', l2[-1].endswith(N.DISCLAIMER) and N.meta(p2, '2026-12-31', l2)['follow'] == '')
FH.make = real
FH.TEMPLATE['morning'], keep = ('{x}', '{x}'), FH.TEMPLATE['morning']
ok('模板壞掉 → 原結尾', FH.make('morning', '台積電') == ('', 'none')); FH.TEMPLATE['morning'] = keep
real_enabled = FH.enabled; FH.enabled = lambda: False
ok('config 關閉 → 原結尾', N.build(text)[1][-1].endswith(N.DISCLAIMER)); FH.enabled = real_enabled
old = {k: v for k, v in m.items() if k not in ('follow', 'follow_variant')}; old['description'] = old['description'].replace(f + '\n\n', '')
ok('舊片（無 follow）文案不含追蹤', '追蹤我' not in PC.threads(old, '2026-12-31')['text'] + PC.ig(old, '2026-12-31')['caption'] + PC.fb_caption(old, '2026-12-31'))

# 新趨勢
for sample in sorted(glob.glob(f'{V}/trend-video-sched/tests/sample_trend_*.txt')):
    t = trend_page.parse_trend(sample); L, R = trendnarr.build(t)
    ok('新趨勢尾句', R['follow'] and L[R['disc']] == trendnarr.DISC + R['follow'], R['follow'])

for pub in ('trend-video-sched/fb_trend_publish.py', 'hermes/video_publish/fb_trend_publish.py'):
    src = open(f'{V}/{pub}', encoding='utf-8').read(); i = src.index('    follow = f'); j = src.index('\n', src.index('    msg = (f', i))
    for cmt, meta in ((None, dict(title='t', link='u', follow=R['follow'])), ('c', dict(title='t', link='u', follow=R['follow']))):
        ns = dict(meta=meta, cmt=cmt); exec(__import__('textwrap').dedent(src[i:j]), ns); ok(f'{pub} 動態文案 cmt={cmt}', ns['msg'].count(R['follow']) == 1)

# 標題公式
base = dict(description='摘要一句。\n\n受益股：安碁資訊、中華資安\n受害股：訊連\n\n完整報告：x', link='x', event_title='Mistral AI 遭駭要求用戶輪換憑證', hook_type='impact',
            title='AI 新創被駭客攻破，台股資安股反而撿到槍，受益受害名單一次看 #Shorts', lines=['安碁資訊、中華資安受惠，訊連承壓。'])
t = PC.yt(base, '2026-12-31')['title']; ok('衝突＋傳導', t.startswith('AI 新創被駭客攻破｜安碁資訊、中華資安受惠，訊連承壓') and t.endswith('台股受益股 #Shorts') and len(t) <= 60, t)
q = dict(base, hook_type='question', title='記憶體報價大漲，台股誰受惠？ #Shorts', lines=['記憶體報價大漲，台股誰受惠？'], event_title='記憶體漲價')
t = PC.yt(q, '2026-12-31')['title']; ok('衝突＋傳導＋數字', '2檔受惠、1檔承壓' in t and '記憶體報價大漲' in t and len(t) <= 60, t)
t = PC.yt(dict(base, event_title='台積電傳明年調漲代工價', title='台積電股價因漲價題材沸騰，名單一次看 #Shorts'), '2026-12-31')['title']; ok('傳聞標未定案', '（未定案）' in t, t)
g = dict(q, description='摘要。\n\n受益股：資安服務供應鏈\n受害股：公告事件公司\n\n完整報告：x')
t = PC.yt(g, '2026-12-31')['title']; ok('族群推論不寫檔數', '檔' not in t and '可能受惠' in t, t)
long = dict(q, title='超長提問標題' * 12 + ' #Shorts'); t = PC.yt(long, '2026-12-31')['title']; ok('超長不超限', len(t) <= 60 and t.startswith('超長提問標題'), str(len(t)))
tr = dict(q, topic_zh='車牌辨識攝影機的新趨勢', title='新趨勢：x #Shorts'); t = PC.yt(tr, '2026-12-31-trend')['title']; ok('新趨勢標題', t == '車牌辨識攝影機的新趨勢｜4個面向拆解｜新趨勢 #Shorts', t)

# 追蹤增量報告
d = tempfile.mkdtemp(); os.makedirs(f'{d}/data'); FR.A = d
with open(f'{d}/metrics_long.csv', 'w', newline='') as fo:
    w = csv.writer(fo); w.writerow(['date', 'key', 'platform', 'metric', 'value'])
    for day, n in (('2026-12-23', 5), ('2026-12-30', 8), ('2027-01-06', 40)): w.writerow([day, '_account', 'yt', 'subscribers', n])
r = FR.report(); ok('前後增量', '| yt | 3／7 天（12-23→12-30） | 32／7 天（12-30→01-06） | 後期較多 |' in r and '| fb | 未量測 | 未量測 |' in r)
print('失敗', bad); sys.exit(1 if bad else 0)
