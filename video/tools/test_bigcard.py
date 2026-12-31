#!/usr/bin/env python3
"""大字卡不帶標點、分行不切詞（不連網、不渲染）：cd video/impact-radar-video 同級依賴以產線 venv 跑 python3 -I video/tools/test_bigcard.py"""
import os, re, sys
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'impact-radar-video'); sys.path.insert(0, H)
import redesign as RD, subtext as ST
CASES = [('指數漲301點站回39,000，外資提款164億、淨空單10.45萬口，', ('站回', '淨空單', '39,000', '164億', '10.45萬')),
         ('產能賣光、部分客戶預付半年貨款，矽晶圓全尺寸漲價', ('矽晶圓', '全尺寸', '半年')),
         ('接下來最該盯哪個訊號？', ('訊號',)),
         ('收在39,075.91點', ('39,075.91點',)), ('需求若轉弱則漲價動能會受影響', ('漲價',)), ('三大法人合計仍是賣超', ('合計', '三大法人'))]
for text, words in CASES:
    for n in (8, 9, 10, 11):
        rows = RD.wrap_head(text, (), n)
        assert rows and not any(ST.has_punct(r) for r in rows), (n, rows)
        for w in words:
            assert any(w in r for r in rows), (n, w, rows)
        assert ST.bare(''.join(rows)) == ST.bare(text), ('掉字', rows)
for t in ('產能賣光、', '漲價了嗎？', '指數漲301點站回39,000，外資提款'):
    seen = re.sub(r'<[^>]+>', '', RD.kwbig(t))
    assert not ST.has_punct(seen), seen
print('ALL OK', RD.wrap_head(CASES[0][0], (), 10))
