"""每週長片的其他數據型模板（2026-12-27）：combo 月月配組合、budget 一筆錢三種放法、versus 二選一、crossover 股息超車年限。
數字全部由程式計算；查證閘門沿用 longform_calc（data.json＝csv＝xlsx＋證交所 TWT49U、STOCK_DAY）。build(params) 回傳格式同 longform_calc.build。"""
import datetime, math
from longform_calc import (load_dividends, twse_check_dividend, twse_close, _get, _roc, speak, wan, money, g, md, NHI_RATE, NHI_MIN)

SPLIT_0050 = datetime.date(2025, 6, 18)   # 0050 1 拆 4（元大投信公告；與本站試算表附註一致）
ZH = {'0056': '元大高股息', '00878': '國泰永續高股息', '00919': '群益台灣精選高息', '0050': '元大台灣50', '00918': '大華優利高填息30'}
SOURCES = ['配息：證交所除權除息計算結果表／FinMind 彙整（與本站試算表同一份）', '股價：證交所個股日成交資訊']

class Script:
    def __init__(self): self.chapters, self.lines = [], []
    def ch(self, title, panel, items):
        start = len(self.lines); rows = []
        for i, it in enumerate(items):
            text, row = it if isinstance(it, tuple) else (it, None)
            self.lines.append(text)
            if row: rows.append([row[0], row[1], i])
        assert len(rows) <= 8, f'{title} 卡片過多 {len(rows)}'
        self.chapters.append(dict(title=title, n=len(self.lines) - start, panel=dict(title=panel, rows=rows)))
    def done(self, **kw):
        return dict(chapters=self.chapters, lines=self.lines, speech=[speak(l) for l in self.lines], **kw)

def data(sid, today, prev=False):
    """查證過的單檔資料：近 12 個月配息、最新收盤；prev=True 另含前一曆年（0050 分割前金額 ÷4）。"""
    name, asof, ttm, rows = load_dividends(sid)
    for r in ttm: twse_check_dividend(sid, r['ex'], r['cash'])
    price, day = twse_close(sid, today)
    d = dict(id=sid, name=ZH.get(sid, name), ttm=ttm, per=round(sum(r['cash'] for r in ttm), 4), price=price, day=day, asof=asof)
    if prev:
        py = asof.year - 1; out = []
        for r in rows:
            if not r['ex'].startswith(str(py)): continue
            twse_check_dividend(sid, r['ex'], r['cash'])
            split = sid == '0050' and datetime.date.fromisoformat(r['ex']) < SPLIT_0050
            out.append(dict(r, adj=round(r['cash'] / 4, 4) if split else r['cash'], split=split))
        if len(out) != (2 if sid == '0050' else 4): raise RuntimeError(f'{sid} {py} 年配息筆數 {len(out)}')
        d.update(prev=out, py=py, low=round(sum(r['adj'] for r in out), 4))
    return d

def months(d): return sorted({datetime.date.fromisoformat(r['pay']).month for r in d['ttm']})
def mm(ms): return '、'.join(f'{m} 月' for m in ms)

def faq_common(s, extra):
    s.ch('常見問題', '觀眾常問', [('接著回答幾個常見問題。', None)] + extra)

def closing(s, sheet_hint):
    s.ch('自己算一次', '免費試算表', [
        ('想換成自己的數字，說明欄有免費的除息行事曆和試算表。', ('下載', '說明欄連結')),
        ('打開試算表，在黃色欄位填入你的單位數。', ('① 填單位數', '黃色欄位')),
        (sheet_hint, ('② 看結果', '自動計算')),
        ('另一張工作表可以看每個月大約何時進帳。', ('③ 看月份', '現金流表')),
        '每一季配息公告之後，建議回來重算一次。',
        '你想看哪一個金額或哪一檔的試算，可以留言告訴我們。',
    ])
    s.ch('聲明', '聲明', ['本片只整理公開資料做試算，不是投資建議。', '過去配息不代表未來，投資有風險，請自行評估。', '旁白為 AI 合成語音，畫面與文稿由程式自動產生。'])

# ---------------- 共用的實算章節 ----------------
def year_stats(d, today):
    yr = d['asof'].year
    if 'first' not in d:
        cl = closes_year(d['id'], yr, today); d['first'], d['last'], d['dd'] = cl[0], cl[-1], drawdown(cl)
        d['hi'] = max(cl, key=lambda x: x[1]); d['lw'] = min(cl, key=lambda x: x[1])
        d['paid'] = round(sum(r['cash'] for r in d['ttm'] if r['ex'].startswith(str(yr))), 4)
        d['chg'] = (cl[-1][1] / cl[0][1] - 1) * 100; d['div'] = d['paid'] / cl[0][1] * 100
    return yr

def price_chapters(s, ds, today):
    for d in ds:
        yr = year_stats(d, today)
        s.ch(f'{d["id"]} 的股價', f'{d["id"]} {yr} 年價格', [
            (f'再看 {d["id"]} 在 {yr} 年的價格，配息之外這一塊一樣重要。', None),
            (f'年初 {md(d["first"][0])}收盤 {g(d["first"][1])} 元。', ('年初收盤', f'{g(d["first"][1])} 元')),
            (f'最新 {md(d["last"][0])}收盤 {g(d["last"][1])} 元，變化 {d["chg"]:+.1f}%。', ('最新收盤', f'{g(d["last"][1])} 元')),
            (f'期間最高收盤價是 {md(d["hi"][0])}的 {g(d["hi"][1])} 元。', ('最高收盤', f'{g(d["hi"][1])} 元')),
            (f'最低收盤價是 {md(d["lw"][0])}的 {g(d["lw"][1])} 元。', ('最低收盤', f'{g(d["lw"][1])} 元')),
            (f'從高點往下算，最大回落 {abs(d["dd"][0]) * 100:.1f}%。', ('最大回落', f'{abs(d["dd"][0]) * 100:.1f}%')),
            (f'同年除息的配息合計 {g(d["paid"])} 元，約為年初價格的 {d["div"]:.1f}%。', ('配息／年初價', f'{d["div"]:.1f}%')),
            (f'價格變化加配息，大約是 {d["chg"] + d["div"]:+.1f}%，未計稅費和再投入。', ('合計', f'{d["chg"] + d["div"]:+.1f}%')),
            '單一年度的結果不代表長期，換一年可能完全不同。',
        ])

def prior_chapters(s, ds):
    for d in ds:
        items = [(f'接著翻 {d["id"]} {d["py"]} 年的配息紀錄。', None)]
        for r in d['prev']:
            tail = f'，分割換算後是 {g(r["adj"])} 元' if r['split'] else ''
            items.append((f'{md(r["ex"])}除息，每單位配 {g(r["cash"])} 元{tail}。', (md(r['ex']) + ' 除息', f'{g(r["adj"])} 元')))
        diff = d['per'] - d['low']
        items += [(f'全年合計 {g(d["low"])} 元，近 12 個月是 {g(d["per"])} 元。', ('全年合計', f'{g(d["low"])} 元')),
                  (f'一張一年的差距大約 {money(abs(diff) * 1000)}。', ('每張差距', money(abs(diff) * 1000))),
                  '同一檔 ETF，兩個期間領到的錢可以差很多。']
        s.ch(f'{d["id"]} {d["py"]} 年配息', f'{d["id"]} {d["py"]} 年', items)

def save_chapter(s, principal, label):
    items = [(f'{label}需要的本金大約 {wan(principal)}元，手上還不夠的話要存多久？', ('目標本金', wan(principal))),
             '這裡只算本金累積，不假設任何投資報酬。']
    for sv in (10000, 20000, 30000, 50000):
        items.append((f'每月存 {sv / 10000:g} 萬，大約需要 {principal / sv / 12:.1f} 年。', (f'每月存 {sv / 10000:g} 萬', f'{principal / sv / 12:.1f} 年')))
    items += ['期間如果有投資收益，時間可能縮短，遇到虧損也可能拉長。',
              '先把每月能固定存下的金額算清楚，目標才有時間表。',
              '另外請先留好緊急預備金，再開始投入。']
    s.ch('本金要存多久', '累積時間', items)

# ---------------- 月月配組合 ----------------
def combo(p, today):
    ds = [data(i, today, prev=True) for i in p['etfs']]; target = p.get('monthly', 10000); each = target * 12 / len(ds)
    cover = sorted(m for d in ds for m in months(d))
    if cover != list(range(1, 13)): raise RuntimeError(f'三檔發放月份沒有剛好涵蓋 12 個月: {cover}')
    for d in ds:
        d['lots'] = math.ceil(each / d['per'] / 1000 - 1e-9); d['cost'] = round(d['lots'] * 1000 * d['price'])
        d['annual'] = round(d['lots'] * 1000 * d['per']); d['annual_low'] = round(d['lots'] * 1000 * d['low'])
    month = {datetime.date.fromisoformat(r['pay']).month: (d, r, round(d['lots'] * 1000 * r['cash'])) for d in ds for r in d['ttm']}
    total = sum(d['cost'] for d in ds); year = sum(d['annual'] for d in ds); low = sum(d['annual_low'] for d in ds)
    hi_m = max(month, key=lambda m: month[m][2]); lo_m = min(month, key=lambda m: month[m][2])
    M = f'{target / 10000:g} 萬'; ids = '、'.join(d['id'] for d in ds); s = Script()
    s.ch('先講答案', f'月均 {M}的組合', [
        (f'想用 {ids} 三檔，做到平均每個月領 {M}，要多少本金？', ('目標月均', M)),
        (f'照近 12 個月的配息和最新收盤價，本金大約 {wan(total)}元。', ('總本金', f'約 {wan(total)}')),
    ] + [(f'{d["id"]} 要 {d["lots"]} 張。', (d['id'], f'{d["lots"]} 張')) for d in ds] + [
        (f'一年合計大約領 {money(year)}。', ('一年合計', money(year))),
        '但是月均不代表每個月一樣多，這支影片會把十二個月攤開給你看。',
        '也會算配息回到前一年水準時，這個組合還剩多少。',
    ])
    s.ch('為什麼能月月領', '發放月份', [('先看為什麼是這三檔。', None)] + [
        (f'{d["id"]} {d["name"]}，近一年在 {mm(months(d))}發放。', (d['id'], '/'.join(map(str, months(d))) + ' 月')) for d in ds] + [
        '三檔的發放月份剛好錯開，合起來十二個月都有進帳。',
        '要注意，我們看的是錢實際入帳的發放日，不是除息日。',
        '除息日通常比發放日早，兩者常常差上好幾個星期。',
        '發放月份是過去一年的紀錄，投信之後可能調整。',
    ])
    for d in ds:
        items = [(f'接著看 {d["id"]}，近 12 個月有四次配息。', None)]
        for r in d['ttm']:
            items.append((f'{md(r["ex"])}除息、{md(r["pay"])}發放，每單位 {g(r["cash"])} 元。', (md(r['pay']) + ' 發放', f'{g(r["cash"])} 元')))
        items += [(f'四次合計 {g(d["per"])} 元，一張一年是 {money(d["per"] * 1000)}。', ('近一年合計', f'{g(d["per"])} 元')),
                  (f'{md(d["day"])}收盤價是 {g(d["price"])} 元，配息率大約 {d["per"] / d["price"] * 100:.1f}%。', ('收盤價', f'{g(d["price"])} 元')),
                  f'這一檔要負擔一年大約 {money(each)}的目標。',
                  (f'進位之後是 {d["lots"]} 張，本金大約 {wan(d["cost"])}元。', (f'{d["lots"]} 張本金', wan(d['cost'])))]
        s.ch(f'{d["id"]} 怎麼算', f'{d["id"]} 近一年', items)
    for a, b, label in ((1, 6, '上半年'), (7, 12, '下半年')):
        items = [(f'{label}實際進帳大約是這樣。', None)]
        for m in range(a, b + 1):
            d, r, amt = month[m]; items.append((f'{m} 月由 {d["id"]} 發放，大約 {money(amt)}。', (f'{m} 月 {d["id"]}', money(amt))))
        hit = sum(month[m][2] >= target for m in range(a, b + 1))
        items += [f'{label}六個月裡，有 {hit} 個月單月達到 {money(target)}。', '沒達到的月份，要靠其他月份多領的錢補上。' if hit < 6 else '這半年每個月都達標，多出來的先留著當緩衝。']
        s.ch(f'{label}入帳', f'{label}每月金額', items)
    s.ch('金額不平均怎麼辦', '高低月份', [
        ('月月有錢，不等於每個月一樣多。', None),
        (f'金額最高的是 {hi_m} 月，大約 {money(month[hi_m][2])}。', (f'最高 {hi_m} 月', money(month[hi_m][2]))),
        (f'最低的是 {lo_m} 月，大約 {money(month[lo_m][2])}。', (f'最低 {lo_m} 月', money(month[lo_m][2]))),
        (f'兩者相差 {money(month[hi_m][2] - month[lo_m][2])}。', ('差距', money(month[hi_m][2] - month[lo_m][2]))),
        '比較穩的做法，是另外開一個戶頭收配息。',
        f'每個月固定從這個戶頭轉 {money(target)}到生活費帳戶。',
        (f'開始之前，建議先放三個月的緩衝，也就是 {money(target * 3)}。', ('起始緩衝', money(target * 3))),
        '這樣即使某個月領得少，生活費也不會跟著變少。',
    ])
    items = [('再做一個壓力測試：配息回到前一年的水準。', None)]
    for d in ds: items.append((f'{d["id"]} {d["py"]} 年合計 {g(d["low"])} 元，近一年是 {g(d["per"])} 元。', (f'{d["id"]} {d["py"]}', f'{g(d["low"])} 元')))
    items += [(f'同樣張數，一年合計會從 {money(year)}變成 {money(low)}。', ('壓力下年領', money(low))),
              (f'平均每月大約 {money(low / 12)}。', ('壓力下月均', money(low / 12))),
              (f'和目標相比，每個月{"少了" if low / 12 < target else "多了"} {money(abs(low / 12 - target))}。', ('與目標差', money(abs(low / 12 - target)))),
              '分成三檔可以分散發放時間，但擋不住大家一起調降。',
              '做規劃時，用保守的那組數字當底線比較安全。']
    s.ch('配息縮水的情境', '壓力測試', items)
    items = [('如果目標更高，本金大約照比例放大。', None)]
    for t in (20000, 30000):
        lots = [math.ceil(t * 12 / len(ds) / d['per'] / 1000 - 1e-9) for d in ds]; c = sum(round(n * 1000 * d['price']) for n, d in zip(lots, ds))
        items += [(f'月均 {t / 10000:g} 萬，三檔分別要 {"、".join(str(n) for n in lots)} 張。', (f'月均 {t / 10000:g} 萬張數', '/'.join(map(str, lots)))),
                  (f'本金大約 {wan(c)}元。', (f'月均 {t / 10000:g} 萬本金', wan(c)))]
    big = [amt for _, _, amt in month.values() if amt >= NHI_MIN]
    items += [(f'以 {M}目標的張數來看，單次發放{"有達到" if big else "都沒有達到"} {money(NHI_MIN)}。', ('補充保費門檻', money(NHI_MIN))),
              f'依現行規定，單次股利達這個門檻要扣 {NHI_RATE * 100:g}% 的補充保費。',
              '目標放大之後就可能超過門檻，實際以配息通知書為準。',
              '配息也要併入綜合所得稅，稅率因人而異。']
    s.ch('放大目標與稅費', '兩萬與三萬', items)
    price_chapters(s, ds, today)
    save_chapter(s, total, '這個組合')
    items = [('本金的市值會上下波動，這是領配息要承受的風險。', None)]
    for pc in (10, 20, 30): items.append((f'假設股價下跌 {pc}%，{wan(total)}元的部位市值剩大約 {wan(total * (1 - pc / 100))}元。', (f'股價 -{pc}%', f'約 {wan(total * (1 - pc / 100))}')))
    items += ['這是假設情境，不是預測。', '除息當天股價會扣掉配息，領到的錢不是憑空多出來的。', '短期內要用到的錢，不適合放在股票型 ETF 裡。',
              '三檔高股息 ETF 的持股可能有重疊，分三檔不等於風險分成三份。']
    s.ch('下跌風險', '市值變化', items)
    faq_common(s, [
        ('可以只買其中兩檔嗎？', ('只買兩檔', '會有空月')),
        '可以，但少一檔就會出現沒有進帳的月份。',
        ('要不要等除息前才買？', ('買進時點', '除息日前')),
        '要在除息日前一個交易日收盤以前持有，才領得到那一次。',
        '只為了領一次息而追價，除息後股價扣掉配息，不一定划算。',
        ('零股可以嗎？', ('零股', '可以分批')),
        '可以用零股分批累積，手續費和成交價可能跟整股不同。',
    ])
    closing(s, '它會用近 12 個月的配息，算出一年大約領多少。')
    return s.done(title=f'月領 {M}的月月配組合：{ids} 要多少本金',
                  thumb=[f'月領{M.replace(" ", "")}', '月月配組合', f'本金約 {wan(total).replace(" ", "")}'],
                  tags=['台股', 'ETF', '高股息', '月月配', '存股', '全球衝擊雷達'] + [d['id'] for d in ds],
                  intro=f'用 {ids} 三檔錯開發放月份，平均月領 {M}約需本金 {wan(total)}元；本片逐月列出實際進帳與配息回到前一年水準時的金額。',
                  sources=SOURCES, calc=dict(etfs=[{k: str(v) if k in ('day', 'asof') else v for k, v in d.items()} for d in ds], total=total, year=year, low=low,
                                            months={m: [v[0]['id'], v[2]] for m, v in month.items()}))

# ---------------- 一筆錢三種放法 ----------------
def budget(p, today):
    amt = p.get('amount', 1000000); ds = [data(i, today, prev=True) for i in p['etfs']]; A = f'{amt / 10000:g} 萬'
    def plan(name, weights):
        rows = []; pay = {m: 0 for m in range(1, 13)}; year = low = spent = 0
        for d, w in zip(ds, weights):
            u = int(amt * w / d['price']); spent += u * d['price']; year += u * d['per']; low += u * d['low']
            for r in d['ttm']: pay[datetime.date.fromisoformat(r['pay']).month] += u * r['cash']
            rows.append((d, u))
        return dict(name=name, rows=rows, year=round(year), low=round(low), pay={m: round(v) for m, v in pay.items()}, spent=round(spent))
    n = len(ds); plans = [plan(f'全部 {d["id"]}', [1 if j == i else 0 for j in range(n)]) for i, d in enumerate(ds)] + [plan('三檔均分', [1 / n] * n)]
    even = plans[-1]; s = Script(); ids = '、'.join(d['id'] for d in ds)
    paid = lambda pl: sum(1 for v in pl['pay'].values() if v)
    s.ch('先講答案', f'{A}能領多少', [
        (f'手上有 {A}，想要月月領息，要怎麼放？', ('本金', A)),
        f'這支影片用 {ids} 做四種放法的比較。',
        (f'三檔均分，照近一年配息，一年大約領 {money(even["year"])}。', ('均分年領', money(even['year']))),
        (f'換算每個月大約 {money(even["year"] / 12)}。', ('均分月均', money(even['year'] / 12))),
        (f'一年裡有 {paid(even)} 個月會有進帳。', ('進帳月數', f'{paid(even)} 個月')),
        '下面一種一種看，最後再看配息縮水時的差別。',
    ])
    for pl in plans:
        items = [(f'放法：{pl["name"]}。', None)]
        for d, u in pl['rows']:
            if u: items.append((f'{d["id"]} 收盤價 {g(d["price"])} 元，大約可以買 {u:,} 個單位。', (f'{d["id"]} 單位', f'{u:,}')))
        items += [(f'照近一年配息，一年大約領 {money(pl["year"])}。', ('一年領', money(pl['year']))),
                  (f'平均每月 {money(pl["year"] / 12)}，相當於本金的 {pl["year"] / amt * 100:.1f}%。', ('月均', money(pl['year'] / 12))),
                  (f'實際進帳的月份有 {paid(pl)} 個。', ('進帳月數', f'{paid(pl)} 個月'))]
        got = [(m, v) for m, v in pl['pay'].items() if v]
        items.append(f'單次進帳最少 {money(min(v for _, v in got))}，最多 {money(max(v for _, v in got))}。')
        items.append((f'如果配息回到前一年水準，一年剩大約 {money(pl["low"])}。', ('前一年水準', money(pl['low']))))
        items.append(f'跟近一年相比，差了 {money(abs(pl["year"] - pl["low"]))}。')
        s.ch(pl['name'], pl['name'], items)
    for a, b in ((1, 6), (7, 12)):
        items = [(f'把三檔均分的進帳攤到 {a} 到 {b} 月。', None)]
        for m in range(a, b + 1): items.append((f'{m} 月大約 {money(even["pay"][m])}。', (f'{m} 月', money(even['pay'][m]))))
        items += ['這是依近一年的發放日排的，之後的日期以投信公告為準。']
        s.ch(f'均分 {a}–{b} 月', f'{a}–{b} 月進帳', items)
    best = max(plans, key=lambda x: x['year']); bestlow = max(plans, key=lambda x: x['low'])
    s.ch('四種放法比較', '一年領多少', [('四種放法放在一起看。', None)] + [(f'{pl["name"]}，一年大約 {money(pl["year"])}。', (pl['name'], money(pl['year']))) for pl in plans] + [
        f'用近一年的數字，最高的是{best["name"]}。', f'換成前一年的數字，最高的是{bestlow["name"]}。',
        '排名會隨著期間改變，所以不要只看一年的配息做決定。'])
    prior_chapters(s, ds)
    price_chapters(s, ds, today)
    items = [('本金會跟著股價波動，這點比配息高低更重要。', None)]
    for pc in (10, 20, 30): items.append((f'假設下跌 {pc}%，{A}的部位市值剩大約 {wan(amt * (1 - pc / 100))}元。', (f'股價 -{pc}%', f'約 {wan(amt * (1 - pc / 100))}')))
    items += ['這是假設情境，不是預測。', '三檔的持股可能重疊，分散的效果有限。', '緊急預備金要另外留，不要放在這 100 萬裡面。'.replace('100 萬', A),
              '除息當天股價會扣掉配息金額，配息並不是額外多出來的錢。']
    s.ch('下跌風險', '市值變化', items)
    s.ch('稅費與成本', '容易漏算', [
        ('實際拿到手的錢，還要扣掉幾樣東西。', None),
        (f'依現行規定，單次股利達 {money(NHI_MIN)}，要扣 {NHI_RATE * 100:g}% 的補充保費。', ('起扣門檻', money(NHI_MIN))),
        f'以這個本金來看，均分放法單次最多 {money(max(even["pay"].values()))}。',
        ('買賣要付手續費，賣出時另有證券交易稅。', ('交易成本', '手續費＋稅')),
        ('ETF 本身有經理費和保管費，會反映在淨值上。', ('內含費用', '看公開說明書')),
        '配息要併入綜合所得稅，稅率因人而異。',
    ])
    faq_common(s, [
        ('均分一定比較好嗎？', ('均分', '分散發放月')),
        '均分的好處是進帳月份多，不是保證領得比較多。',
        ('可以一次全部買進嗎？', ('進場方式', '可分批')),
        '一次買或分批買各有取捨，分批可以降低買在單一價位的風險。',
        ('配息可以再投入嗎？', ('再投入', '複利但有風險')),
        '暫時用不到的話可以再買單位數，但價格下跌時一樣會虧損。',
    ])
    closing(s, '它會用近 12 個月的配息，算出一年大約領多少。')
    return s.done(title=f'{A}月月領息配置：{ids} 四種放法比一比',
                  thumb=[f'{A.replace(" ", "")}怎麼放', '月月領息配置', f'年領約 {wan(even["year"]).replace(" ", "")}'],
                  tags=['台股', 'ETF', '高股息', '資產配置', '月月配', '全球衝擊雷達'] + [d['id'] for d in ds],
                  intro=f'{A}放在 {ids}：三檔均分照近一年配息一年約 {money(even["year"])}；本片比較四種放法與配息縮水時的金額。',
                  sources=SOURCES, calc=dict(amount=amt, plans=[{k: v for k, v in pl.items() if k != 'rows'} | dict(units={d['id']: u for d, u in pl['rows']}) for pl in plans]))

# ---------------- 二選一 ----------------
def closes_year(sid, year, today):
    out = []
    for m in range(1, 13):
        if datetime.date(year, m, 1) > today: break
        d = _get(f'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date={year}{m:02d}01&stockNo={sid}&response=json')
        out += [(_roc(r[0]), float(r[6].replace(',', ''))) for r in d['data'] if r[6] not in ('--', '')]
    if len(out) < 100: raise RuntimeError(f'{sid} {year} 年收盤資料不足 {len(out)}')
    return out

def drawdown(cl):
    peak = cl[0]; worst = (0, cl[0], cl[0])
    for d, p in cl:
        if p > peak[1]: peak = (d, p)
        dd = p / peak[1] - 1
        if dd < worst[0]: worst = (dd, peak, (d, p))
    return worst

def versus(p, today):
    a, b = [data(i, today, prev=True) for i in p['etfs']]; m0 = p['monthly']; M = f'{m0 / 10000:g} 萬'
    yr = a['asof'].year
    for d in (a, b):
        d['lots'] = math.ceil(m0 * 12 / d['per'] / 1000 - 1e-9); d['cost'] = round(d['lots'] * 1000 * d['price'])
        d['lots_low'] = math.ceil(m0 * 12 / d['low'] / 1000 - 1e-9); d['cost_low'] = round(d['lots_low'] * 1000 * d['price'])
        cl = closes_year(d['id'], yr, today); d['first'] = cl[0]; d['last'] = cl[-1]; d['dd'] = drawdown(cl)
        paid = sum(r['cash'] for r in d['ttm'] if r['ex'].startswith(str(yr)))
        d['chg'] = (cl[-1][1] / cl[0][1] - 1) * 100; d['div'] = paid / cl[0][1] * 100; d['paid'] = round(paid, 4)
    cheap, dear = (a, b) if a['cost'] <= b['cost'] else (b, a); ratio = dear['cost'] / cheap['cost']
    s = Script(); A, B = a['id'], b['id']
    s.ch('先講答案', f'月領 {M}誰省本金', [
        (f'想平均每月領 {M}，{A} 和 {B}，誰需要的本金比較少？', ('目標月均', M)),
        (f'照近一年配息，{A} 要 {a["lots"]} 張，本金大約 {wan(a["cost"])}元。', (A, wan(a['cost']))),
        (f'{B} 要 {b["lots"]} 張，本金大約 {wan(b["cost"])}元。', (B, wan(b['cost']))),
        (f'只看配息，{cheap["id"]} 比較省，另一檔需要的本金是它的 {ratio:.1f} 倍。', ('本金倍數', f'{ratio:.1f} 倍')),
        '但是只看配息會漏掉價格，這支影片兩個一起算。',
        f'下面用 {yr} 年的股價和配息，把兩檔攤開比。',
    ])
    for d in (a, b):
        items = [(f'先看 {d["id"]} {d["name"]}，近一年配息 {len(d["ttm"])} 次。', ('配息次數', f'{len(d["ttm"])} 次'))]
        for r in d['ttm']: items.append((f'{md(r["ex"])}除息、{md(r["pay"])}發放，每單位 {g(r["cash"])} 元。', (md(r['pay']) + ' 發放', f'{g(r["cash"])} 元')))
        items += [(f'合計每單位 {g(d["per"])} 元。', ('近一年合計', f'{g(d["per"])} 元')),
                  (f'{md(d["day"])}收盤價 {g(d["price"])} 元，配息率大約 {d["per"] / d["price"] * 100:.1f}%。', ('配息率', f'{d["per"] / d["price"] * 100:.1f}%')),
                  (f'月領 {M}需要 {d["lots"]} 張。', ('需要張數', f'{d["lots"]} 張')),
                  f'換成錢是 {money(d["cost"])}。',
                  f'這些張數一年領到大約 {money(d["lots"] * 1000 * d["per"])}。']
        s.ch(f'{d["id"]} 的配息', f'{d["id"]} 近一年', items)
    items = [(f'配息不是固定的，所以再用 {a["py"]} 年算一次。', None)]
    if '0050' in (A, B):
        items += [('0050 在 2025 年 6 月做過 1 拆 4 的分割。', ('0050 分割', '1 拆 4')),
                  '分割前的每單位金額要除以 4，才能和現在的單位比較。',
                  '很多試算直接把分割前後的數字相加，會算出錯的結果。']
    for d in (a, b):
        items += [(f'{d["id"]} {d["py"]} 年換算後每單位配 {g(d["low"])} 元。', (f'{d["id"]} {d["py"]}', f'{g(d["low"])} 元')),
                  (f'用這個水準算，要 {d["lots_low"]} 張，本金大約 {wan(d["cost_low"])}元。', (f'{d["id"]} 本金', wan(d['cost_low'])))]
    items += ['兩個年度的答案不一樣，差距就是配息的不確定性。', '做規劃時，請用比較高的那個本金當底線。']
    s.ch(f'換成 {a["py"]} 年', '前一年水準', items)
    s.ch(f'{yr} 年價格表現', f'{yr} 年股價', [('接著看價格，這是很多試算沒放進去的部分。', None)] + [x for d in (a, b) for x in (
        (f'{d["id"]} {md(d["first"][0])}收盤 {g(d["first"][1])} 元，{md(d["last"][0])}收盤 {g(d["last"][1])} 元。', (f'{d["id"]} 現價', f'{g(d["last"][1])} 元')),
        (f'價格變化是 {d["chg"]:+.1f}%。', (f'{d["id"]} 價格', f'{d["chg"]:+.1f}%')),
        (f'同一年除息的配息合計 {g(d["paid"])} 元，相當於年初價格的 {d["div"]:.1f}%。', (f'{d["id"]} 配息', f'{d["div"]:.1f}%')),
        (f'兩者相加大約 {d["chg"] + d["div"]:+.1f}%，這沒有計入配息再投入和稅費。', (f'{d["id"]} 合計', f'{d["chg"] + d["div"]:+.1f}%')),
    )] + ['把價格和配息合起來看，才是實際的結果。', '單一年度的表現不代表長期，換一年排名可能就反過來。'])
    s.ch('跌最深的時候', '最大回落', [(f'再看 {yr} 年中途跌最深有多少。', None)] + [x for d in (a, b) for x in (
        (f'{d["id"]} 最大回落 {abs(d["dd"][0]) * 100:.1f}%。', (f'{d["id"]} 最大回落', f'{abs(d["dd"][0]) * 100:.1f}%')),
        (f'從 {md(d["dd"][1][0])}的 {g(d["dd"][1][1])} 元，跌到 {md(d["dd"][2][0])}的 {g(d["dd"][2][1])} 元。', None),
        (f'以月領 {M}的部位換算，帳面大約少 {wan(d["cost"] * abs(d["dd"][0]))}元。', (f'{d["id"]} 帳面', f'-{wan(d["cost"] * abs(d["dd"][0]))}')),
    )] + ['回落是用每日收盤價計算，盤中的低點可能更低。', '能不能撐過這段帳面虧損，是選擇前要先想清楚的事。'])
    s.ch('現金流差在哪', '發放月份', [('兩檔的進帳時間也不一樣。', None),
        (f'{A} 近一年在 {mm(months(a))}發放。', (A, '/'.join(map(str, months(a))) + ' 月')),
        (f'{B} 近一年在 {mm(months(b))}發放。', (B, '/'.join(map(str, months(b))) + ' 月')),
        (f'{A} 每年 {len(a["ttm"])} 次，{B} 每年 {len(b["ttm"])} 次。', ('次數', f'{len(a["ttm"])} 比 {len(b["ttm"])}')),
        '次數少的，每一筆金額大，空窗期也比較長。',
        f'以月領 {M}來說，建議至少先留 {money(m0 * 6)}當緩衝。',
        '每次領到配息後，再按月撥到生活帳戶。',
        (f'單次股利達 {money(NHI_MIN)}，依現行規定要扣 {NHI_RATE * 100:g}% 補充保費。', ('起扣門檻', money(NHI_MIN))),
        '單筆金額越大，越容易超過這個門檻。'])
    prior_chapters(s, [a, b])
    items = [('目標不是這個金額的人，可以直接看下面的對照。', None)]
    for t in [x for x in (10000, 20000, 30000, 50000, 80000) if x != m0][:4]:
        na, nb = (math.ceil(t * 12 / d['per'] / 1000 - 1e-9) for d in (a, b))
        items += [(f'月領 {t / 10000:g} 萬，{A} 要 {na} 張，{B} 要 {nb} 張。', (f'月領 {t / 10000:g} 萬張數', f'{na} / {nb}')),
                  (f'本金分別大約 {wan(na * 1000 * a["price"])}元和 {wan(nb * 1000 * b["price"])}元。', (f'月領 {t / 10000:g} 萬本金', f'{wan(na * 1000 * a["price"]).replace(" 萬", "")}/{wan(nb * 1000 * b["price"])}'))]
    s.ch('其他目標金額', f'{A} / {B}', items)
    for d in (a, b):
        items = [(f'以月領 {M}的張數，看 {d["id"]} 實際哪幾個月進帳。', None)]
        for r in d['ttm']:
            amt = d['lots'] * 1000 * r['cash']
            items.append((f'{md(r["pay"])}入帳大約 {money(amt)}。', (md(r['pay']) + ' 入帳', money(amt))))
        items += [f'其他月份沒有進帳，要靠前面領到的錢支應。']
        s.ch(f'{d["id"]} 入帳表', f'{d["id"]} {d["lots"]} 張', items)
    save_chapter(s, cheap['cost'], f'用 {cheap["id"]} 達成目標')
    items = [('接著講一個很常見的算錯方式：拿最近一次配息直接乘上次數。', None)]
    for d in (a, b):
        last = d['ttm'][-1]['cash']; yearly = last * len(d['ttm']); wrong = math.ceil(m0 * 12 / yearly / 1000 - 1e-9)
        items += [(f'{d["id"]} 最近一次配 {g(last)} 元，乘上 {len(d["ttm"])} 次是 {g(round(yearly, 4))} 元。', (f'{d["id"]} 最近一次×次數', f'{g(round(yearly, 4))} 元')),
                  (f'照這樣算是 {wrong} 張，用實際近一年合計算則是 {d["lots"]} 張。', (f'{d["id"]} 張數對照', f'{wrong} / {d["lots"]}'))]
    items += ['單一次的金額偏高或偏低，都會讓結果失真。', '至少要用完整一年的配息，最好再看前一年。']
    s.ch('常見算錯', '最近一次 × 次數', items)
    items = [('再把本金的波動放進來看。', None)]
    for d in (a, b):
        for pc in (10, 20, 30):
            items.append((f'{d["id"]} 部位若下跌 {pc}%，{wan(d["cost"])}元大約剩 {wan(d["cost"] * (1 - pc / 100))}元。', (f'{d["id"]} -{pc}%', f'約 {wan(d["cost"] * (1 - pc / 100))}')))
    items += ['這是假設情境，不是預測。', '本金需求越大的方案，同樣跌幅帶來的金額也越大。']
    s.ch('下跌情境', '市值變化', items)
    s.ch('怎麼選', '先問自己', [('選哪一檔，可以先回答幾個問題。', None),
        ('第一，你現在需要現金流，還是還在累積期？', ('問題一', '領息或累積')),
        '還在累積的人，看配息加價格的合計結果比較有意義。',
        ('第二，帳面下跌多少你會想賣掉？', ('問題二', '承受度')),
        '對照剛剛的回落金額，看自己能不能接受。',
        ('第三，配息減少時，生活費有沒有其他來源？', ('問題三', '備援收入')),
        '沒有的話，本金要抓得更寬。',
        '兩檔也不是只能選一個，可以依需要搭配。'])
    faq_common(s, [
        ('配息率高的一定比較好嗎？', ('配息率', '不等於報酬')),
        '不一定，配息率高可能是因為股價下跌，也可能含本金。',
        ('要不要看追蹤的指數？', ('指數', '選股規則不同')),
        '要看，兩檔的選股規則不同，持股和波動特性也不同。',
        ('費用有差嗎？', ('費用', '看公開說明書')),
        '有，經理費和保管費會長期影響結果，請查公開說明書。',
    ])
    closing(s, '它會用近 12 個月的配息，算出一年大約領多少。')
    return s.done(title=f'月領 {M}，{A} 和 {B} 誰需要的本金少？',
                  thumb=[f'月領{M.replace(" ", "")}', f'{A} vs {B}', f'{wan(a["cost"]).replace(" ", "")} vs {wan(b["cost"]).replace(" ", "")}'],
                  tags=['台股', 'ETF', A, B, '存股', '全球衝擊雷達'],
                  intro=f'月領 {M}：{A} 約需 {wan(a["cost"])}元、{B} 約需 {wan(b["cost"])}元；本片同時比較 {yr} 年價格表現與最大回落。',
                  sources=SOURCES + (['0050 分割：元大投信公告（2025-06-18，1 拆 4）'] if '0050' in (A, B) else []),
                  calc=dict(year=yr, etfs=[dict(id=d['id'], per=d['per'], low=d['low'], price=d['price'], lots=d['lots'], cost=d['cost'], lots_low=d['lots_low'], cost_low=d['cost_low'],
                                                chg=round(d['chg'], 2), div=round(d['div'], 2), drawdown=round(d['dd'][0] * 100, 2)) for d in (a, b)]))

# ---------------- 股息超車年限 ----------------
def simulate(price, per, save, reinvest, years=40):
    """價格、配息固定；每月投入 save；回傳 (年股息首次>=年投入的年, 累積股息首次>=自己投入的年, 逐年列表)。"""
    units = cum = own = 0.0; rows = []; cross = cumx = None
    for y in range(1, years + 1):
        yd = 0.0
        for m in range(12):
            units += save / price; own += save
            d = units * per / 12; yd += d
            if reinvest: units += d / price
        cum += yd
        rows.append(dict(year=y, units=round(units), annual=round(yd), cum=round(cum), own=round(own)))
        if cross is None and yd >= save * 12: cross = y
        if cumx is None and cum >= own: cumx = y
    return cross, cumx, rows

def crossover(p, today):
    ds = [data(i, today, prev=True) for i in p['etfs']]; save = p.get('save', 10000); S = f'{save / 10000:g} 萬'; s = Script()
    for d in ds:
        d['no'] = simulate(d['price'], d['per'], save, False); d['re'] = simulate(d['price'], d['per'], save, True); d['lo'] = simulate(d['price'], d['low'], save, False)
        if None in (d['no'][0], d['re'][0], d['lo'][0]): raise RuntimeError(f'{d["id"]} 40 年內未超車')
    a = ds[0]; ids = '、'.join(d['id'] for d in ds)
    s.ch('先講答案', '股息何時超車', [
        ('存股存到第幾年，一年領的股息會超過你一年存進去的錢？', ('問題', '第幾年超車')),
        (f'以 {a["id"]} 每月投入 {S}、配息不再投入來算，是第 {a["no"][0]} 年。', ('不再投入', f'第 {a["no"][0]} 年')),
        (f'如果配息全部再投入，提早到第 {a["re"][0]} 年。', ('再投入', f'第 {a["re"][0]} 年')),
        (f'配息回到前一年水準，則要到第 {a["lo"][0]} 年。', ('配息較低', f'第 {a["lo"][0]} 年')),
        f'這支影片用 {ids} 逐年算給你看。',
        '股價和配息都先假設固定，這是算式的前提，不是預測。',
    ])
    s.ch('怎麼算', '超車的條件', [
        ('超車的意思是，一年股息大於等於一年投入的錢。', ('條件', '股息 ≥ 投入')),
        (f'每月投入 {money(save)}，一年就是 {money(save * 12)}。', ('一年投入', money(save * 12))),
        ('手上的單位數乘上每單位年配息，就是一年股息。', ('一年股息', '單位×配息')),
        '每個月用固定金額買進，單位數會一年一年累積。',
        '不再投入時，超車年數大約等於股價除以年配息。',
        '也就是說，投入金額大小不會改變超車的年數。',
        '投入得多，超車時領到的金額比較大，但時間差不多。',
        '真正影響年數的，是你買的價格和它配多少。',
    ])
    for d in ds:
        cross, cumx, rows = d['no']
        items = [(f'看 {d["id"]} {d["name"]}。', None),
                 (f'近一年每單位配息 {g(d["per"])} 元，收盤價 {g(d["price"])} 元。', ('年配息', f'{g(d["per"])} 元')),
                 (f'每月投入 {S}，一年大約買進 {round(save * 12 / d["price"]):,} 個單位。', ('一年買進', f'{round(save * 12 / d["price"]):,}'))]
        for y in (1, 3, 5):
            r = rows[y - 1]; items.append((f'第 {y} 年結束時，當年股息大約 {money(r["annual"])}。', (f'第 {y} 年股息', money(r['annual']))))
        r = rows[cross - 1]
        items += [(f'到第 {cross} 年，當年股息大約 {money(r["annual"])}，超過一年投入的錢。', (f'超車第 {cross} 年', money(r['annual']))),
                  (f'這時你自己投入的本金累計是 {wan(r["own"])}元。', ('自己投入', wan(r['own']))),
                  (f'手上大約有 {r["units"]:,} 個單位。', ('單位數', f'{r["units"]:,}')),
                  '注意，這裡算的是一年的股息超過一年的投入。']
        s.ch(f'{d["id"]} 逐年看', f'{d["id"]} 不再投入', items)
        cross, cumx, rows = d['re']
        items = [(f'{d["id"]} 如果把配息拿去再買，會怎樣？', None)]
        for y in (3, 5):
            r = rows[y - 1]; items.append((f'第 {y} 年當年股息大約 {money(r["annual"])}。', (f'第 {y} 年股息', money(r['annual']))))
        items += [(f'超車時間提早到第 {cross} 年。', ('超車', f'第 {cross} 年')),
                  (f'累積領到的股息超過自己投入的本金，大約在第 {cumx} 年。', ('累積超過本金', f'第 {cumx} 年')),
                  (f'不再投入的情況，累積超過本金要到第 {d["no"][1]} 年。' if d['no'][1] else '不再投入的情況，四十年內累積股息不一定超過本金。', ('不再投入', f'第 {d["no"][1]} 年' if d['no'][1] else '未超過')),
                  '再投入的效果，前幾年不明顯，時間拉長才會放大。', '但再買進的單位，價格下跌時一樣會跟著虧損。']
        s.ch(f'{d["id"]} 再投入', f'{d["id"]} 配息再投入', items)
    items = [('接下來看配息比較少的情境。', None)]
    for d in ds:
        items += [(f'{d["id"]} {d["py"]} 年每單位合計 {g(d["low"])} 元。', (f'{d["id"]} {d["py"]}', f'{g(d["low"])} 元')),
                  (f'用這個數字算，超車要到第 {d["lo"][0]} 年，原本是第 {d["no"][0]} 年。', (f'{d["id"]} 超車', f'第 {d["lo"][0]} 年'))]
    items += ['配息高低差一截，時間就差好幾年。', '所以不要拿最好的一年當作一輩子的假設。', '保守一點估，達成時才不會失望。']
    s.ch('配息較低的情境', '晚幾年', items)
    items = [('如果投入金額不同，年數不變，金額會不同。', None)]
    for sv in (5000, 20000, 30000):
        c = simulate(a['price'], a['per'], sv, False); r = c[2][c[0] - 1]
        items += [(f'以 {a["id"]} 每月投入 {money(sv)}來算，同樣是第 {c[0]} 年超車。', (f'月投 {sv:,}', f'第 {c[0]} 年')),
                  (f'超車那年的股息大約 {money(r["annual"])}。', (f'{sv:,} 超車股息', money(r['annual'])))]
    items += ['想要超車時領得多，就要提高每月投入。', '想要早一點超車，靠的是再投入，不是投入金額。']
    s.ch('改變投入金額', '金額與年數', items)
    prior_chapters(s, ds)
    price_chapters(s, ds, today)
    for d in ds:
        row = d['no'][2][d['no'][0] - 1]
        items = [(f'到了超車那一年，{d["id"]} 的錢實際上什麼時候進來？', None)]
        for r in d['ttm']:
            amt = row['units'] * r['cash']
            items.append((f'以 {row["units"]:,} 個單位估，{md(r["pay"])}那一次大約 {money(amt)}。', (md(r['pay']) + ' 入帳', money(amt))))
        val = row['units'] * d['price']
        items += [(f'這些單位用現在的價格算，市值大約 {wan(val)}元。', ('部位市值', wan(val))),
                  (f'如果下跌 20%，市值大約剩 {wan(val * 0.8)}元。', ('下跌 20%', wan(val * 0.8))),
                  '領到股息的同時，仍然要面對價格波動。']
        s.ch(f'{d["id"]} 超車那年', f'{d["id"]} 第 {d["no"][0]} 年', items)
    s.ch('算式沒放進去的事', '四個限制', [
        ('這個算式很乾淨，現實比較複雜。', None),
        ('第一，股價會漲跌，買到的單位數每個月都不同。', ('股價', '會變動')),
        ('第二，配息每一季都可能調整，也可能含本金。', ('配息', '會調整')),
        (f'第三，單次股利達 {money(NHI_MIN)}，要扣 {NHI_RATE * 100:g}% 補充保費，還有所得稅。', ('稅費', '未計入')),
        ('第四，買進要手續費，零股成交價可能不同。', ('交易成本', '未計入')),
        '這些多半會讓實際年數比算式更長。',
        '另外通膨會讓同樣的金額，以後買到的東西變少。',
        '所以超車只是里程碑，不代表可以停止工作。',
    ])
    faq_common(s, [
        ('超車之後就可以停止投入嗎？', ('停止投入', '看生活需求')),
        '超車只代表股息大於每月存的錢，不代表夠付生活費。',
        ('先還債還是先存股？', ('債務', '先看利率')),
        '高利率的負債通常要先處理，利息是確定的支出。',
        ('要不要單壓一檔？', ('集中風險', '要評估')),
        '單一檔的配息政策改變，整個時間表都會跟著改。',
    ])
    closing(s, '改動單位數，就能看到一年股息大約多少。')
    return s.done(title=f'存到第幾年，股息會超過你每年存的錢？{ids} 試算',
                  thumb=['股息超車', f'第幾年追上？', f'{a["id"]} 第 {a["no"][0]} 年'],
                  tags=['台股', 'ETF', '存股', '高股息', '財務規劃', '全球衝擊雷達'] + [d['id'] for d in ds],
                  intro=f'每月定額存 {ids}，第幾年一年股息會超過一年投入？本片以固定股價與配息為前提逐年試算，並列出再投入與配息較低情境。',
                  sources=SOURCES, calc=dict(save=save, etfs=[dict(id=d['id'], price=d['price'], per=d['per'], low=d['low'], no=d['no'][:2], re=d['re'][:2], lo=d['lo'][:2]) for d in ds]))

KINDS = dict(combo=combo, budget=budget, versus=versus, crossover=crossover)
def build(kind, params, today=None): return KINDS[kind](params, today or datetime.date.today())
