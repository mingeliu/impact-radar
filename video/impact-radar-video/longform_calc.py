"""每週長片「試算型」：數字全部由程式計算（不經 LLM）→ 查證 → 旁白模板（2026-12-26）。
來源：配息＝repo etf-calendar/data.json（與網站試算表同一份，另比對 xlsx）＋證交所 TWT49U 逐筆核對；股價＝證交所 STOCK_DAY 最新收盤。
任一核對不符即丟例外（不上片）。build(params) → dict(title, chapters[{title,n,panel}], lines(字幕), speech(配音), calc(重算紀錄), ...)"""
import csv, datetime, json, math, os, re, subprocess, time, urllib.request
REPO = os.path.expanduser('~/work/repos/impact-radar')
ETF = f'{REPO}/etf-calendar'
XLSX_PY = os.path.expanduser('~/work/etf-calendar/venv/bin/python')
NHI_RATE, NHI_MIN = 0.0211, 20000
NHI_SRC = 'https://www.contentplatform.info/articles/562220/'   # 媒體整理（非健保署官方頁）

def _get(url):
    err = None
    for i in range(3):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
            time.sleep(2.5)   # 證交所限流
            if d.get('stat') == 'OK': return d
            err = d.get('stat')
        except Exception as e: err = f'{type(e).__name__}: {e}'
        time.sleep(5 * (i + 1))
    raise RuntimeError(f'證交所查詢失敗 {url.split("?")[0]}: {err}')

def _roc(s):
    y, m, d = map(int, re.findall(r'\d+', s)); return datetime.date(y + 1911, m, d)

def twse_close(sid, today):
    for back in (0, 1):
        first = (today.replace(day=1) - datetime.timedelta(days=1 if back else 0)).replace(day=1)
        try: d = _get(f'https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date={first:%Y%m%d}&stockNo={sid}&response=json')
        except RuntimeError:
            if back: raise
            continue
        rows = [r for r in d['data'] if _roc(r[0]) <= today and r[6] not in ('--', '')]
        if rows:
            r = rows[-1]; day = _roc(r[0])
            if (today - day).days > 14: raise RuntimeError(f'{sid} 收盤價過舊 {day}')
            return float(r[6].replace(',', '')), day
    raise RuntimeError(f'{sid} 查無收盤價')

def twse_check_dividend(sid, ex, cash):
    d8 = ex.replace('-', '')
    d = _get(f'https://www.twse.com.tw/rwd/zh/exRight/TWT49U?startDate={d8}&endDate={d8}&response=json')
    hit = [r for r in d.get('data', []) if r[1] == sid]
    if not hit or abs(float(hit[0][5]) - cash) > 1e-4: raise RuntimeError(f'{sid} {ex} 配息 {cash} 與證交所不符: {hit[0][5] if hit else "查無"}')

def load_dividends(sid):
    """回傳 (name, asof, ttm_rows, all_rows)。TTM＝試算表同一定義；與 data.json／xlsx／csv 三方核對。"""
    j = json.load(open(f'{ETF}/data.json', encoding='utf-8')); x = j['data'][sid]; asof = datetime.date.fromisoformat(j['asof'])
    rows = [dict(ex=r['ex'], pay=r['pay'], cash=r['cash']) for r in x['rows']]
    ttm = [r for r in rows if asof - datetime.timedelta(days=365) < datetime.date.fromisoformat(r['ex']) <= asof]
    s = round(sum(r['cash'] for r in ttm), 4)
    with open(f'{ETF}/etf-dividend-history.csv', encoding='utf-8-sig') as f:
        c = {r['除息日']: float(r['每單位現金配息']) for r in csv.DictReader(f) if r['代號'] == sid}
    sc = round(sum(c[r['ex']] for r in ttm), 4)
    code = 'import sys,openpyxl;ws=openpyxl.load_workbook(sys.argv[1])["試算"];print([r[3] for r in ws.iter_rows(values_only=True) if r[0]==sys.argv[2]][0])'
    sx = float(subprocess.run([XLSX_PY, '-I', '-c', code, f'{ETF}/etf-dividend-calendar.xlsx', sid], capture_output=True, text=True, check=True, timeout=60).stdout)
    if not (abs(s - x['ttm_sum']) < 1e-4 and abs(s - sc) < 1e-4 and abs(s - sx) < 1e-4): raise RuntimeError(f'{sid} TTM 不一致: 重算 {s} json {x["ttm_sum"]} csv {sc} xlsx {sx}')
    return x['name'], asof, ttm, rows

def need(monthly, per_unit, price):
    lots = math.ceil(monthly * 12 / per_unit / 1000 - 1e-9)
    return dict(monthly=monthly, lots=lots, principal=round(lots * 1000 * price), annual=round(lots * 1000 * per_unit))

def wan(x): return f'{round(x / 10000):,} 萬'
def money(x): return f'{round(x):,} 元'
def g(x): return f'{x:g}'
def md(d): d = datetime.date.fromisoformat(d) if isinstance(d, str) else d; return f'{d.month} 月 {d.day} 日'

# ---- 旁白用：阿拉伯數字 → 中文讀法 ----
D = '零一二三四五六七八九'
def _int(n):
    if n == 0: return '零'
    def four(n):
        s, zero = '', False
        for v, u in ((1000, '千'), (100, '百'), (10, '十'), (1, '')):
            q = n // v % 10
            if q: s += ('零' if zero else '') + ('兩' if q == 2 and v >= 100 else D[q]) + u; zero = False
            elif s: zero = True
        return s
    out, prev_gap = '', False
    for v, u in ((10 ** 8, '億'), (10 ** 4, '萬'), (1, '')):
        q = n // v % 10 ** 4
        if not q: prev_gap = bool(out); continue
        if out and (prev_gap or q < 1000): out += '零'
        out += ('兩' if q == 2 and u else four(q)) + u; prev_gap = False
    return out[1:] if out.startswith('一十') else out
def speak(line):
    dig = lambda s: ''.join(D[int(c)] for c in s)
    def num(s):
        s = s.replace(',', ''); a, _, b = s.partition('.')
        return _int(int(a)) + ('點' + dig(b) if b else '')
    s = re.sub(r'(?<![\d.])(00\d{2,3}|0050)(?![\d.])', lambda m: dig(m[1]), line)
    s = re.sub(r'(\d{4}) ?年', lambda m: dig(m[1]) + '年', s)
    s = re.sub(r'([\d,]+(?:\.\d+)?) ?%', lambda m: '百分之' + num(m[1]), s)
    s = re.sub(r'(?<![\d.])2 ?(?=[張筆檔年次萬])', '兩', s)
    s = re.sub(r'(\d[\d,]*(?:\.\d+)?)', lambda m: num(m[1]), s)
    return re.sub(r'(?<=[一-鿿]) (?=[一-鿿])', '', s).replace('ETF', 'ETF')

def build(params, today=None):
    today = today or datetime.date.today()
    sid = params['etf']; targets = params.get('targets', [40000, 60000, 80000]); others = [o for o in params.get('compare', ['00878', '0056', '00919', '00918']) if o != sid][:3]
    name, asof, ttm, rows = load_dividends(sid)
    if len(ttm) != 4: raise RuntimeError(f'{sid} 近 12 個月配息 {len(ttm)} 筆，本模板只處理季配 4 筆')
    for r in ttm: twse_check_dividend(sid, r['ex'], r['cash'])
    price, pday = twse_close(sid, today)
    per = round(sum(r['cash'] for r in ttm), 4)
    py = asof.year - 1; prev = [r for r in rows if r['ex'].startswith(str(py))]
    if len(prev) != 4: raise RuntimeError(f'{py} 年配息筆數 {len(prev)}')
    for r in prev: twse_check_dividend(sid, r['ex'], r['cash'])
    low = round(sum(r['cash'] for r in prev), 4)
    if low > per * 0.95: raise RuntimeError(f'本模板敘事以「前一年配息較低」為前提，{sid} {py} 年 {low} vs 近12月 {per} 不成立')
    mid = round((per + low) / 2, 4)
    sc = [need(m, per, price) for m in targets]; base = sc[0]; m0 = targets[0]
    lo = need(m0, low, price); md_ = need(m0, mid, price)
    keep = round(base['lots'] * 1000 * low / 12)   # 原本張數遇到前一年配息水準的月均
    pays = [dict(r, amt=round(base['lots'] * 1000 * r['cash'])) for r in ttm]
    nhi = [round(p['amt'] * NHI_RATE) if p['amt'] >= NHI_MIN else 0 for p in pays]
    saves = [(s, base['principal'] / (s * 12)) for s in (10000, 20000, 30000)]
    drops = [(p, round(base['principal'] * (1 - p / 100))) for p in (10, 20, 30)]
    cmp = []
    for o in others:
        n2, _, t2, _ = load_dividends(o)
        for r in t2: twse_check_dividend(o, r['ex'], r['cash'])
        p2, d2 = twse_close(o, today); s2 = round(sum(r['cash'] for r in t2), 4)
        cmp.append(dict(id=o, name=n2, price=p2, price_day=str(d2), ttm=s2, n=len(t2), **need(m0, s2, p2)))
    M = lambda m: f'{m / 10000:g} 萬'
    y = per / price * 100
    chapters = []; lines = []
    def ch(title, panel_title, items):
        """items: [(字幕句, None | (左欄, 右欄大字))]"""
        start = len(lines); rows_ = []
        for i, it in enumerate(items):
            text, row = it if isinstance(it, tuple) else (it, None)
            lines.append(text)
            if row: rows_.append([row[0], row[1], i])
        chapters.append(dict(title=title, n=len(lines) - start, panel=dict(title=panel_title, rows=rows_)))

    ch('先講答案', f'月領 {M(m0)}的答案', [
        (f'想靠 {sid} 平均每個月領 {M(m0)}，要存幾張？', ('目標月均', f'{M(m0)}')),
        (f'照近 12 個月的配息來算，答案是 {base["lots"]} 張。', ('需要張數', f'{base["lots"]} 張')),
        (f'用 {md(pday)}收盤價 {g(price)} 元換算，本金大約 {wan(base["principal"])}元。', ('需要本金', f'約 {wan(base["principal"])}')),
        (f'但是，如果配息回到 {py} 年的水準，張數會變成 {lo["lots"]} 張。', (f'{py} 年配息水準', f'{lo["lots"]} 張')),
        '同一檔 ETF、同一個目標，需要的本金差非常多。',
        '這支影片把算法一步一步攤開，數字你可以自己驗算。',
        f'也會算月花 {M(targets[1])}和 {M(targets[2])}的情境，還有最容易被忽略的風險。',
    ])
    div_items = [(f'先看資料。{sid} 是{name}，目前每季配息一次。', ('配息頻率', '季配'))]
    for i, r in enumerate(ttm):
        div_items.append((f'{datetime.date.fromisoformat(r["ex"]).year} 年 {md(r["ex"])}除息，每單位配 {g(r["cash"])} 元。', (md(r['ex']) + ' 除息', f'{g(r["cash"])} 元')))
    div_items += [
        (f'四次加起來，近 12 個月每單位一共配了 {g(per)} 元。', ('近 12 個月合計', f'{g(per)} 元')),
        f'一張是 1,000 個單位，所以一張一年領到 {money(per * 1000)}。',
        '這四筆金額，都跟證交所的除權息公告逐筆核對過。',
        '配息資料和本站 ETF 試算表用的是同一份。',
        f'股價採用 {md(pday)}的收盤價 {g(price)} 元，你看片時的價格會不一樣。',
        f'用這個價格算，近 12 個月配息率大約 {y:.1f}%。',
        '請注意，這是用過去的配息除以現在的價格，不是未來的報酬率。',
    ]
    ch('配息資料', f'{sid} 近 12 個月', div_items)
    ch('計算公式', '三步算出本金', [
        ('算法只有三步。', None),
        (f'第一步，把目標換成一年。每月 {M(m0)}，一年就是 {wan(m0 * 12)}元。', ('① 年目標', f'{wan(m0 * 12)}元')),
        (f'第二步，一年目標除以每張的年配息 {money(per * 1000)}。', ('② 每張年配息', money(per * 1000))),
        (f'結果無條件進位，得到 {base["lots"]} 張。', ('張數（進位）', f'{base["lots"]} 張')),
        (f'第三步，{base["lots"]} 張乘上 1,000 單位，再乘上股價 {g(price)} 元。', ('③ 股價', f'{g(price)} 元')),
        (f'本金是 {money(base["principal"])}，也就是大約 {wan(base["principal"])}元。', ('本金', wan(base['principal']))),
        f'反過來驗算，{base["lots"]} 張一年配 {money(base["annual"])}。',
        f'除以 12 個月，平均每月 {money(base["annual"] / 12)}，有達到目標。',
        '這裡沒有算手續費，實際買進成本會略高一點。',
        '想換成自己的目標，只要改第一步的數字就好。',
    ])
    it = [('接下來看三種生活開銷。', None)]
    for s in sc:
        it += [(f'情境：每月要花 {M(s["monthly"])}，一年就是 {wan(s["monthly"] * 12)}元。', None),
               (f'需要 {s["lots"]} 張，本金大約 {wan(s["principal"])}元。', (f'月花 {M(s["monthly"])}', f'{s["lots"]} 張')),
               (f'一年配息合計大約 {money(s["annual"])}。', (f'月花 {M(s["monthly"])}本金', wan(s['principal'])))]
    it += [f'從 {M(targets[0])}加到 {M(targets[2])}，本金多了大約 {wan(sc[2]["principal"] - sc[0]["principal"])}元。',
           '每多花一萬元生活費，背後要多準備的本金，比多數人想的大很多。',
           '所以先把每月的固定支出算清楚，比急著挑標的更重要。']
    ch('三種情境試算', '月花多少 要幾張', it)
    it = [(f'再看 {py} 年的紀錄，同樣是每季一次。', None)]
    for r in prev:
        it.append((f'{md(r["ex"])}除息，每單位配 {g(r["cash"])} 元。', (md(r['ex']) + ' 除息', f'{g(r["cash"])} 元')))
    it += [(f'四次合計是 {g(low)} 元，一張一年只領到 {money(low * 1000)}。', (f'{py} 年合計', f'{g(low)} 元')),
           f'跟近 12 個月的 {money(per * 1000)}相比，一張一年差了 {money((per - low) * 1000)}。',
           '所以只看最近一次或最近一年，很容易高估以後能領的錢。']
    ch(f'{py} 年配多少', f'{py} 年逐季配息', it)
    ch('配息縮水的情境', f'同樣月領 {M(m0)}', [
        ('這一段最重要：配息不是固定薪水。', None),
        (f'{sid} 在 {py} 年四次配息合計，只有 {g(low)} 元。', (f'{py} 年每單位', f'{g(low)} 元')),
        (f'近 12 個月是 {g(per)} 元，兩者差距很大。', ('近 12 個月', f'{g(per)} 元')),
        (f'如果用 {py} 年的水準算，月領 {M(m0)}要 {lo["lots"]} 張。', (f'{py} 年水準', f'{lo["lots"]} 張')),
        (f'本金大約 {wan(lo["principal"])}元。', ('本金', wan(lo['principal']))),
        (f'取兩個期間的平均 {g(mid)} 元，大約要 {md_["lots"]} 張。', ('兩期平均', f'{md_["lots"]} 張')),
        (f'本金大約 {wan(md_["principal"])}元。', ('平均本金', wan(md_['principal']))),
        f'換個角度想：你照最樂觀的算法存了 {base["lots"]} 張。',
        (f'結果配息回到 {py} 年水準，平均每月只剩 {money(keep)}。', (f'{base["lots"]} 張的月均剩', money(keep))),
        f'跟原本的目標 {M(m0)}相比，每個月少了 {money(m0 - keep)}。',
        '這裡假設股價不變，只是讓你看配息變動的影響。',
        '做退休規劃，建議用保守那一組數字當底線。',
    ])
    it = [('再來是現金流。季配的意思是，一年只進帳四次，不是每個月。', None),
          f'以 {base["lots"]} 張為例，依近 12 個月的發放紀錄。']
    for p in pays:
        it.append((f'{md(p["pay"])}發放，大約 {money(p["amt"])}。', (md(p['pay']) + ' 發放', money(p['amt']))))
    it += [(f'最少和最多的一次，相差 {money(max(p["amt"] for p in pays) - min(p["amt"] for p in pays))}。', None),
           '兩次發放中間大約隔三個月，生活費要先留好。',
           f'比較穩的做法，是先準備至少三個月的開銷，也就是 {wan(m0 * 3)}元。',
           '每次配息進帳後，再按月撥到生活帳戶。',
           '另外，除息當天股價會扣掉配息金額，領到的錢不是憑空多出來的。']
    ch('錢什麼時候進帳', f'{base["lots"]} 張的入帳表', it)
    ch('稅費要扣多少', '二代健保補充保費', [
        ('接著是常被漏算的扣款。', None),
        (f'依現行規定，單次股利給付達 {money(NHI_MIN)}，要扣 {NHI_RATE * 100:g}% 的補充保費。', ('費率', f'{NHI_RATE * 100:g}%')),
        (f'以 {base["lots"]} 張來看，四次發放都超過這個門檻。' if all(nhi) else f'以 {base["lots"]} 張來看，部分發放超過這個門檻。', ('起扣門檻', money(NHI_MIN))),
        (f'如果全部都屬於股利所得，一年最多大約扣 {money(sum(nhi))}。', ('一年最多約', money(sum(nhi)))),
        'ETF 的配息可能有一部分不是股利所得，實際扣款以配息通知書為準。',
        '配息還要併入綜合所得稅，稅率因人而異，這裡不代算。',
        '所以實際能花的錢，會比帳面配息少一些。',
        '目標抓得剛剛好的人，建議多存幾張當緩衝。',
    ])
    it = [(f'{wan(base["principal"])}元要存多久？這裡只算本金累積。', None), '不假設任何報酬，也不假設配息再投入。']
    for s, yrs in saves:
        it.append((f'每月存 {M(s)}，大約需要 {yrs:.1f} 年。', (f'每月存 {M(s)}', f'{yrs:.1f} 年')))
    it += ['如果期間有投資收益，時間可能縮短；遇到下跌，也可能拉長。',
           '另外要看的是股價風險。以下是假設情境，不是預測。']
    for p, v in drops:
        it.append((f'如果股價下跌 {p}%，{wan(base["principal"])}元的部位，市值剩大約 {wan(v)}元。', (f'股價 -{p}%', f'約 {wan(v)}')))
    it += ['領配息的同時，本金的市值是會上下波動的。', '短期內要用到的錢，不適合放在這裡。']
    ch('要存多久與下跌風險', '累積時間與市值', it)
    last = ttm[-1]['cash']; quick = need(m0, last * 4, price); units = math.ceil(m0 * 12 / per - 1e-9)
    ch('三個常見算錯', '別這樣算', [
        ('接著講三個很常見的算錯方式。', None),
        (f'第一個錯，拿最近一次的 {g(last)} 元直接乘以 4。', ('最近一次 ×4', f'{g(last * 4)} 元')),
        (f'這樣算出來只要 {quick["lots"]} 張，比用近 12 個月算的 {base["lots"]} 張少很多。', ('錯誤算法張數', f'{quick["lots"]} 張')),
        '一次比較高的配息，不代表每一季都會一樣高。',
        ('第二個錯，把配息率當成報酬率。', ('配息率 ≠ 報酬率', f'{y:.1f}%')),
        '除息的時候股價會先扣掉配息，之後有沒有漲回來並不保證。',
        '所以看一檔 ETF，要把配息加上價格變化一起看。',
        ('第三個錯，以為一定要整張買。', ('改用零股算', f'{units:,} 股')),
        f'照同樣的目標，實際需要的是大約 {units:,} 個單位。',
        '用零股可以分批慢慢買，不用一次湊滿一整張。',
        '零股的成交價和手續費跟整股可能不同，下單前要看清楚。',
    ])
    it = [('那如果現在手上沒有一大筆錢，分批買會怎樣？', None),
          f'假設股價固定在 {g(price)} 元，配息固定 {g(per)} 元，而且配息不再投入。',
          '這是為了讓算式簡單，實際上兩個都會變。']
    plan = []
    for save in (10000, 20000, 30000):
        u5 = int(save * 60 / price); u10 = int(save * 120 / price); plan.append(dict(save=save, u5=u5, u10=u10, m5=round(u5 * per / 12), m10=round(u10 * per / 12)))
    for q in plan:
        it += [(f'每月投入 {M(q["save"])}，五年大約累積 {q["u5"]:,} 個單位。', (f'月投 {M(q["save"])}・5 年', f'月均 {q["m5"]:,}')),
               f'照這個配息水準，平均每月大約 {money(q["m5"])}。',
               (f'持續十年大約 {q["u10"]:,} 個單位，平均每月約 {money(q["m10"])}。', (f'月投 {M(q["save"])}・10 年', f'月均 {q["m10"]:,}'))]
    it += [f'如果配息換成 {py} 年的水準，上面的月均金額大約要打 {low / per * 10:.1f} 折。',
           '重點是先把投入的節奏固定下來，再看配息怎麼變。']
    ch('分批存能領多少', '五年與十年', it)
    it = [(f'最後用同一套算法，看其他三檔高股息 ETF 月領 {M(m0)}的結果。', None), '順序依代號排列，不是推薦排名。']
    for c in cmp:
        it += [(f'{c["id"]}，近 12 個月配 {g(c["ttm"])} 元，收盤價 {g(c["price"])} 元。', (f'{c["id"]} 近 12 月', f'{g(c["ttm"])} 元')),
               (f'需要 {c["lots"]} 張，本金大約 {wan(c["principal"])}元。', (f'{c["id"]} 本金', wan(c['principal'])))]
    it += ['近 12 個月配得多，不代表以後配得多。',
           '每一檔的選股規則、費用和配息政策都不同。',
           '不要只看本金最低的那一檔，先看清楚它持有什麼。',
           '挑之前，請先讀公開說明書和最近的配息組成。']
    ch('同樣月領比一比', f'月領 {M(m0)} 對照', it)
    ch('常見問題', '四個常見問題', [
        ('最後回答四個常見問題。', None),
        ('第一，什麼時候買才領得到這一次配息？', ('領息資格', '除息日前買進')),
        '要在除息日的前一個交易日收盤以前持有，除息當天才買就領不到。',
        ('第二，要不要等配息公告再決定？', ('配息金額', '看公告')),
        '每一次的金額以投信公告為準，公告之前都只是猜測。',
        ('第三，季配是不是比月配差？', ('配息頻率', '影響現金流')),
        '頻率只影響進帳的時間分布，不代表整年領得比較多或比較少。',
        ('第四，可以全部放在同一檔嗎？', ('集中風險', '要評估')),
        '放在一檔算起來簡單，但配息政策一改，影響就是全部。',
        '要不要分散，看你能不能接受收入突然變少。',
    ])
    ch('自己算一次', '免費試算表', [
        ('想換成自己的數字，說明欄有免費的除息行事曆和試算表。', ('下載', '說明欄連結')),
        ('打開試算表，填入你持有或打算持有的單位數。', ('① 填單位數', '黃色欄位')),
        ('它會用近 12 個月的配息，算出一年的現金流。', ('② 看年配息', '自動計算')),
        ('另一張工作表，可以看每個月大約何時進帳。', ('③ 看月份', '現金流表')),
        '建議每一季配息公告後，回來重算一次。',
        '總結三件事。第一，本金取決於你的開銷。',
        '第二，配息會變，請用保守數字做底線。',
        '第三，現金流、稅費和股價波動，都要先算進去。',
        f'你的目標是每月多少？可以留言，之後挑常見的金額來算。',
    ])
    ch('聲明', '聲明', [
        ('本片只整理公開資料做試算，不是投資建議。', None),
        '過去配息不代表未來，投資有風險，請自行評估。',
        '旁白為 AI 合成語音，畫面與文稿由程式自動產生。',
    ])
    title = f'月領 {M(m0)}要存幾張 {sid}？配息縮水本金要多近一倍' if 1.7 <= lo['principal'] / base['principal'] <= 2.1 else f'月領 {M(m0)}要存幾張 {sid}？配息縮水本金要多存多少'
    calc = dict(asof_dividend=str(asof), price=price, price_day=str(pday), price_source='TWSE STOCK_DAY', dividend_source='etf-calendar/data.json（=xlsx=csv）＋TWSE TWT49U 逐筆核對',
                ttm_rows=ttm, ttm=per, prev_year=py, prev_rows=prev, prev_total=low, mean=mid, scenarios=sc, low=lo, mid=md_, keep_monthly=keep, payments=pays, nhi=nhi, nhi_source=NHI_SRC,
                save_years=saves, quick_x4=quick, odd_lot_units=units, accumulate=plan, drops=drops, compare=cmp, formula='lots=ceil(monthly*12/per_unit/1000); principal=lots*1000*price')
    return dict(title=title, chapters=chapters, lines=lines, speech=[speak(l) for l in lines], calc=calc,
                thumb=[f'月領{M(m0).replace(" ", "")}', f'要存幾張 {sid}？', f'{base["lots"]} 張 vs {lo["lots"]} 張'],
                tags=['台股', 'ETF', '高股息', sid, name, '存股', '月配息試算', '退休規劃', '全球衝擊雷達'],
                intro=f'想靠 {sid}（{name}）平均每月領 {M(m0)}，要幾張、多少本金？照近 12 個月配息 {g(per)} 元、{md(pday)}收盤價 {g(price)} 元計算約 {base["lots"]} 張（約 {wan(base["principal"])}元）；若配息回到 {py} 年的 {g(low)} 元，要 {lo["lots"]} 張。',
                sources=['配息：證交所除權除息計算結果表／FinMind 彙整（與本站試算表同一份）', '股價：證交所個股日成交資訊', f'補充保費規定（媒體整理）：{NHI_SRC}'])
