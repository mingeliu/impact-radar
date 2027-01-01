#!/usr/bin/env python3
"""網站新趨勢頁與 FB 摘要：不報幕、禁用框架字眼守門（2027-01-01；不發佈、不連線）。"""
import os, re, sys, tempfile, shutil, importlib.util
from pathlib import Path
V = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(V / 'impact-radar-video'), str(V / 'trend-video-sched')]
import frame_words, trend_page as tp

fail = 0
def ok(c, name):
    global fail
    fail += not c
    print(('PASS ' if c else 'FAIL ') + name)

def raw(topic='測試題目', extra=''):
    names = ['技術根因與核心痛點', '應用場景與多維延伸', '現實盲點與對立挑戰', '未來演進與終極目標']
    body = ''.join(f'[{r}]. {n}\n第{i}段首句直接講結果。這個專案的競爭維度很多。{extra if i == 2 else ""}\n\n第{i}段補充說明文字。\n\n'
                   for i, (r, n) in enumerate(zip(['I', 'II', 'III', 'IV'], names), 1))
    return f'# 主題：{topic}\n# 來源：T\n# URL：https://example.com\n# 分析時間：x\n\n{body}' + '補字' * 900

def put(root, date, text):
    d = Path(root) / date; d.mkdir(parents=True); (d / '01_raw_a.txt').write_text(text, encoding='utf-8'); return d / '01_raw_a.txt'

tmp = tempfile.mkdtemp()
src, site = Path(tmp) / 'src', Path(tmp) / 'site'
new = put(src, '2027-01-02', raw(extra='可以從三個維度來看。'))
put(src, '2026-12-01', raw(extra='可以從三個維度來看。'))
put(src, '2027-01-03', raw(topic='第一維度：測試'))
dates = tp.build_trend_pages(site, src)
ok(dates == ['2026-12-01', '2027-01-02'], f'主題含框架字眼的那天不出頁 {dates}')
doc = (site / 'trend/2027-01-02.html').read_text(encoding='utf-8')
seen = frame_words.visible(doc)
ok(not frame_words.hits(seen, doc), '新頁沒有框架字眼（命中句已剔除）')
ok(not re.search(r'四維度|四個重點|技術根因|多維延伸|>\s*I{1,3}\.|IV\.', doc), '沒有章節標題／羅馬數字／四維度字樣')
ok('競爭維度' in seen, '一般用詞「競爭維度」保留')
ok(all(q in doc for q in ('實際會用在哪裡？', '那問題出在哪裡？', '接下來會怎麼走？')), '口語問句轉折')
ok('三個維度' in (site / 'trend/2026-12-01.html').read_text(encoding='utf-8'), '舊文內文不動')
ok(not re.search('四維度|四個維度', (site / 'trend/index.html').read_text(encoding='utf-8')), '列表頁不提四維度')
ok(tp.subhead('七年落日條款') == '七年落日條款', '作者自訂章名照用')

sp = importlib.util.spec_from_file_location('pub', V / 'hermes/vault-scripts/new_trend_publisher.py')
pub = importlib.util.module_from_spec(sp); sp.loader.exec_module(pub)
t = tp.parse_trend(new)
cap = pub.build_summary_caption(t, 'https://x/trend/d')
ok(not frame_words.hits(cap) and not re.search('四維度|技術根因|多維延伸', cap), 'FB 摘要不報幕')
sys.modules['fb_token_tool'] = type(sys)('fb_token_tool')
sent = []
sys.modules['fb_token_tool'].tg = lambda env, m: sent.append(m)
sys.modules['fb_token_tool'].load_env = lambda: {}
pub.gate(str(new), '乾淨內文')
ok(not sent, '乾淨稿放行')
try:
    pub.gate(str(src / '2027-01-03/01_raw_a.txt'), '乾淨內文'); ok(False, '主題命中要中止')
except SystemExit as e:
    ok(e.code == 1 and sent and '第一維度' in sent[0], '主題命中：中止並告警')
shutil.rmtree(tmp)
sys.exit(1 if fail else 0)
