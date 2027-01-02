#!/usr/bin/env python3
"""影片標題／說明的個股守門＋大字卡裝飾問號（2027-01-01）。用法：python3 -I video/tools/test_stock_gate.py"""
import os, sys, tempfile
V = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [f'{V}/impact-radar-video', f'{V}/social-publish']
import narration, platform_copy, post_check
platform_copy._LIVE['ok'] = False   # 不連網

def meta_of(ben, harm):
    ev = ('I. 測試事件\nFB鉤子：台股收盤創高。\n摘要：大盤收高。\n\n受益股：\n' + ben + '\n\n受害股：\n' + harm +
          '\n\n核心影響：無。\n\n影響時序：\n短（1週內）：甲。\n')
    p = narration.parse(ev)
    return narration.meta(p, '2027-01-01', ['x']), p

def texts(m):
    y = platform_copy.yt(m, '2027-01-01'); i = platform_copy.ig(m, '2027-01-01')
    return [y['title'], y['description'], ' '.join(y['tags']), i['caption'], ' '.join(i['cover_text']),
            platform_copy.threads(m, '2027-01-01')['text'], platform_copy.threads_question(m, '2027-01-01')['text'],
            platform_copy.fb_caption(m, '2027-01-01')]

fails = []
def check(name, ok):
    print('PASS' if ok else 'FAIL', name)
    if not ok: fails.append(name)

m, p = meta_of('• 年初持股人（族群推論）：甲。', '• 短線搶進者（族群推論）：10月6日高點49968點。')
all_ = '\n'.join(texts(m))
check('兩側皆泛稱：不寫泛稱名與檔數', not any(w in all_ for w in ('年初持股人', '短線搶進者', '檔受惠', '檔承壓', '受益股', '受害股', '台股角度')))
check('兩側皆泛稱：前 3 秒鉤子不拿泛稱', narration.impact_hook(p) is None)
m, p = meta_of('• 台積電 2330 (現價 NT 2150)：甲。', '• 追高部位（族群推論）：乙。')
all_ = '\n'.join(texts(m))
check('只有受益個股：保留個股、不寫承壓', '1檔受惠' in texts(m)[0] and '追高部位' not in all_ and '檔承壓' not in all_ and '受害股' not in all_)
m, _ = meta_of('• 聯發科 (2454)：甲。', '• 廣達 2382：乙。')
check('兩側皆個股：照舊寫檔數', '1檔受惠、1檔承壓' in texts(m)[0])

# 2026-01-02：旁白與畫面名單（回顧卡同源）也只准個股；沒有個股的晨報 IG 字卡只蓋結論、不寫檔數
import hfvideo, opusvideo
def full(ben, harm):
    ev = ('I. 測試事件\nFB鉤子：封關38,835，上檔多少？\n摘要：大盤收高。各家看法不同。\n\n受益股：\n' + ben + '\n\n受害股：\n' + harm +
          '\n\n核心影響：下檔用中位數算。各家時間點不同。\n\n影響時序：\n短（1週內）：觀察量價。\n中（1-3月）：觀察獲利。\n長（3個月以上）：逐季對照。\n')
    p, lines = narration.build(ev)
    return ev, narration.meta(p, '2027-01-01', lines), lines
generic = ('• 長線持股人（族群推論）：甲。', '• 追高重押者（族群推論）：乙。')
coded = ('• 台積電 2330：甲。', '• 廣達 2382：乙。')
for name, ben, harm, want in (('皆泛稱', *generic, ()), ('只有受益', coded[0], generic[1], ('台積電',)), ('只有受害', generic[0], coded[1], ('廣達',)), ('皆個股', *coded, ('台積電', '廣達'))):
    ev, m, lines = full(ben, harm)
    joined = ''.join(lines); lists = [l for l in lines if l.startswith(('受益股：', '受害股：'))]
    check(f'{name}：旁白不唸泛稱', '長線持股人' not in joined and '追高重押者' not in joined and len(lists) == len(want) and all(w in ''.join(lists) for w in want))
    for mod in (hfvideo, opusvideo):
        r = mod.split_roles(lines)
        check(f'{name}：{mod.__name__} 版面角色', r['disc'] == len(lines) - 1 and len(r['hz']) >= 2 and all(lines[k].startswith(('短期', '一到三個月', '三個月以上')) for k in r['hz']) and (r['ben'] is None) == (not any(l.startswith('受益股') for l in lists)))
    narration.check_stocks(lines, ev)
    card = platform_copy.ig(m, '2027-01-01')['card']
    check(f'{name}：IG 字卡' + ('有檔數' if want else '只有結論'), bool(card and card[0]) and bool(card[1]) == bool(want))
try: narration.check_stocks(['受益股：台積電、長線持股人。'], full(*coded)[0]); check('守門擋下泛稱', False)
except ValueError as e: check('守門擋下泛稱', '長線持股人' in str(e))

with tempfile.NamedTemporaryFile('w', suffix='.html', encoding='utf-8', delete=False) as f:
    f.write('<div class="ask"><b>？</b><span>接下來最該<br>盯哪個訊號</span><em>答案最後揭曉</em></div>'); page = f.name
got = []
post_check.check_cards(lambda s, n, d: got.append(s), page)
check('提問卡裝飾問號不算標點', got == ['PASS'])
open(page, 'w', encoding='utf-8').write('<div class="kwbig">訂單，增加</div>'); got.clear()
post_check.check_cards(lambda s, n, d: got.append(s), page)
check('真的帶標點仍 WARN', got == ['WARN'])
os.unlink(page)
print(f'FAIL {len(fails)}' if fails else '全部通過'); sys.exit(1 if fails else 0)
