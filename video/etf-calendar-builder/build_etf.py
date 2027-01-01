#!/usr/bin/env python3
"""免費名單磁鐵『台股高股息 ETF 除息行事曆＋配息試算表』產生器（2026-12-26）。
資料：FinMind TaiwanStockDividend（經 hermes 取，token 不離開 hermes）→ 歷史配息；輸出到 repo 的 etf-calendar/：index.html、etf-dividend-calendar.xlsx、etf-dividend-history.csv、data.json。
只用歷史與已公告資料，不預測、不給投資建議；未公告的下次除息只標「依歷史月份推估」。用法: build_etf.py [--out DIR]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, value_flags={'--out'}, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, subprocess, re, csv, datetime, html
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.expanduser('~/work/repos/impact-radar/etf-calendar')
if '--out' in sys.argv: OUT = sys.argv[sys.argv.index('--out') + 1]
NAMES = {'0056': '元大高股息', '00878': '國泰永續高股息', '00919': '群益台灣精選高息', '0050': '元大台灣50', '00918': '大華優利高填息30'}
TODAY = datetime.date.today(); SITE = 'https://impact-radar.mingeliu.workers.dev'
def fetch():
    host = re.search(r"host='([^')]+)'", open(os.path.expanduser('~/work/impact-radar-video/pipeline.py')).read()).group(1)
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, 'python3 -'], input=open(f'{H}/div_fetch_remote.py').read(), capture_output=True, text=True, timeout=180)
    if r.returncode: raise SystemExit('取資料失敗: ' + r.stderr[-200:])
    return json.loads(r.stdout)
def d(s): return datetime.date.fromisoformat(s)
ANN = json.load(open(f'{H}/announced.json', encoding='utf-8'))   # 投信已公告的下一期時程（人工維護；預估與實際分欄）
def early(sid, r):   # 第 2 階段（實際金額）公告日之前的同期資料列不當成實際金額
    return any(a['id'] == sid and a.get('ex') == r['ex'] and r['announce'] < a['actual_announce'] for a in ANN['entries'])
def next_rows(D):
    out = []
    for a in ANN['entries']:
        sid = a['id']; x = D[sid]; e = dict(a, name=x['name'], actual=None)
        if a.get('ex'):
            e['actual'] = next((r['cash'] for r in x['rows'] if r['ex'] == a['ex']), None)
        elif x['upcoming']:   # 原本待公告的檔次，資料源已有公告列
            r = x['upcoming'][0]; e.update(ex=r['ex'], pay=r['pay'], actual=r['cash'])
        e['status'] = '實際金額已公告' if e['actual'] is not None else f"預估（實際金額 {a['actual_announce']} 公告）" if 'estimate' in a else '待公告'
        out.append(e)
    return out
def amt(v): return '待公告' if v is None else f'{v:g} 元'
def prep(raw):
    res = {}
    for sid, rows in raw.items():
        rows = [r for r in rows if not early(sid, r)]
        rows = sorted(rows, key=lambda x: x['ex']); past = [x for x in rows if d(x['ex']) <= TODAY]; fut = [x for x in rows if d(x['ex']) > TODAY]
        ttm = [x for x in past if d(x['ex']) > TODAY - datetime.timedelta(days=365)]
        months = sorted({d(x['ex']).month for x in past if d(x['ex']) >= TODAY - datetime.timedelta(days=730)})
        res[sid] = dict(name=NAMES[sid], rows=rows[-10:], upcoming=fut, ttm=ttm, ttm_sum=round(sum(x['cash'] for x in ttm), 4), ttm_n=len(ttm), ex_months=months,
                        freq={1: '年配', 2: '半年配', 4: '季配', 12: '月配'}.get(len(months), f'每年約 {len(months)} 次'),
                        pay_months={m: round(sum(x['cash'] for x in ttm if d(x['pay']).month == m), 4) for m in range(1, 13)})
    return res
def xlsx(D, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook(); ws = wb.active; ws.title = '試算'; b = Font(bold=True); fill = PatternFill('solid', fgColor='FFF2CC')
    ws.append(['台股高股息 ETF 配息試算表（非投資建議；歷史資料，不代表未來）']); ws['A1'].font = Font(bold=True, size=13)
    ws.append([f'資料日期 {TODAY}｜來源 FinMind／公開資訊觀測站彙整，以投信公告為準｜黃底格為可填欄位']); ws.append([])
    ws.append(['代號', '名稱', '持有單位數（可改）', '近12個月每單位配息', '近12個月試算現金配息', '配息頻率（歷史）', '近12個月次數']); [setattr(c, 'font', b) for c in ws[4]]
    for i, sid in enumerate(D, start=5):
        x = D[sid]; ws.append([sid, x['name'], 1000, x['ttm_sum'], f'=C{i}*D{i}', x['freq'], x['ttm_n']]); ws[f'C{i}'].fill = fill
    n = 4 + len(D); ws.append(['合計', '', f'=SUM(C5:C{n})', '', f'=SUM(E5:E{n})']); ws[f'A{n+1}'].font = b; ws[f'E{n+1}'].font = b
    ws.append([]); ws.append(['說明：試算＝持有單位數 × 近12個月已除息的每單位現金配息加總；未計稅費（二代健保補充保費、手續費等）、未含價格與殖利率，亦非未來配息預測。'])
    for col, w in zip('ABCDEFG', (8, 22, 18, 20, 22, 16, 12)): ws.column_dimensions[col].width = w
    w2 = wb.create_sheet('月現金流試算'); w2.append(['以近12個月「發放月」彙總的每單位配息 × 持有單位數（持有單位數取自「試算」表）；僅歷史規律，非預測']); w2.append(['代號', '名稱'] + [f'{m}月' for m in range(1, 13)] + ['合計'])
    for c in w2[2]: c.font = b
    for i, sid in enumerate(D, start=3):
        r = 5 + list(D).index(sid); w2.append([sid, D[sid]['name']] + [f'=試算!$C${r}*{D[sid]["pay_months"][m]}' for m in range(1, 13)] + [f'=SUM(C{i}:N{i})'])
    w2.append(['合計', ''] + [f'=SUM({chr(66+m)}3:{chr(66+m)}{2+len(D)})' for m in range(1, 13)] + [f'=SUM(O3:O{2+len(D)})'])
    w2.column_dimensions['B'].width = 22
    w3 = wb.create_sheet('歷史配息'); w3.append(['代號', '名稱', '除息日', '發放日', '每單位現金配息', '公告日']); [setattr(c, 'font', b) for c in w3[1]]
    for sid, x in D.items():
        for r in x['rows']: w3.append([sid, x['name'], r['ex'], r['pay'], r['cash'], r['announce']])
    w5 = wb.create_sheet('下一期公告', 1); w5.append([f"下一期除息時程（查證日期 {ANN['checked']}；預估與實際分欄，未公告寫待公告；非投資建議）"]); w5['A1'].font = Font(bold=True, size=13)
    w5.append(['代號', '名稱', '期別', '最後買進日', '除息日', '發放日', '預估每單位(元)', '實際每單位(元)', '狀態', '公告來源']); [setattr(c, 'font', b) for c in w5[2]]
    for e in next_rows(D):
        w5.append([e['id'], e['name'], e['period'], e.get('last_buy', '待公告'), e.get('ex', '待公告'), e.get('pay', '待公告'), e.get('estimate', '—'), '待公告' if e['actual'] is None else e['actual'], e['status'], e.get('source', e.get('note', ''))])
        if e.get('url'): w5.cell(w5.max_row, 10).hyperlink = e['url']
    for col, w in zip('ABCDEFGHIJ', (8, 22, 16, 14, 14, 14, 17, 17, 34, 44)): w5.column_dimensions[col].width = w
    w4 = wb.create_sheet('說明與聲明')
    for t in ['【非投資建議】本表僅整理公開歷史配息資料供個人試算，不構成任何投資建議或邀約，投資請自行評估風險。', '【資料限制】資料可能延遲或有誤，除息日、配息金額以各投信公告與證交所資料為準。', '【0050】0050 已於 2025 年 6 月 18 日完成 1 拆 4 受益權單位分割（元大投信公告，非除權），分割前後每單位金額不可直接比較。',
              '【歷史不代表未來】配息來自 ETF 收益與費用後的可分配收益，金額每次不同，亦可能含本金；高配息不等於高報酬。', f'【更新】資料日期 {TODAY}；更新與下載：{SITE}/etf-calendar/', '【AI 揭露】本站內容與工具由 AI 輔助製作，資料以程式整理。']: w4.append([t])
    w4.column_dimensions['A'].width = 120; wb.save(path)
def page(D):
    def tbl(sid):
        x = D[sid]; _all = [f"<tr><td>{r['ex']}</td><td>{r['pay']}</td><td class='n'>{r['cash']:g}</td></tr>" for r in reversed(x['rows'][-6:])]; rows = ''.join(_all[:4]); more = (f"<details><summary>展開更早 {len(_all) - 4} 筆</summary><table>{''.join(_all[4:])}</table></details>" if len(_all) > 4 else '')
        up = ''.join(f"<li>已公告：{r['ex']} 除息，{r['pay']} 發放，每單位 {r['cash']:g} 元</li>" for r in x['upcoming']) or ''
        nxt = f"<p class='muted'>下一次除息尚未公告；依歷史除息月份（{'、'.join(str(m)+'月' for m in x['ex_months'])}）推估，<b>非公告</b>。</p>"
        if x['upcoming'] or any(a['id'] == sid and a.get('ex') for a in ANN['entries']): nxt = "<p class='muted'>下一期時程見上方「下一期除息公告」。</p>"
        return f"<section class='card'><h3>{sid} {x['name']} <small>{x['freq']}</small></h3><ul>{up}</ul>{nxt}<table><tr><th>除息日</th><th>發放日</th><th>每單位現金配息(元)</th></tr>{rows}</table>{more}<p class='muted'>近12個月 {x['ttm_n']} 次，合計每單位 <b>{x['ttm_sum']:g}</b> 元</p></section>"
    cal = ''.join(tbl(s) for s in D)
    def card(e):
        head = f"<h3>{e['id']} {e['name']} <small>{e['period']}</small></h3>"
        if not e.get('ex'): return f"<div class='card'>{head}<p class='muted'>{e['note']}</p></div>"
        buy = f"最後買進日 <b>{e['last_buy']}</b>｜" if e.get('last_buy') else ''
        src = f"<p class='muted'>來源：<a href='{e['url']}' rel='noopener' target='_blank'>{e['source']}</a></p>" if e.get('url') else ''
        return f"<div class='card'>{head}<p>{buy}除息日 <b>{e['ex']}</b>｜發放日 <b>{e['pay']}</b></p><table><tr><th>預估每單位</th><th>實際每單位</th></tr><tr><td>{amt(e.get('estimate')) if 'estimate' in e else '—'}</td><td>{amt(e['actual'])}</td></tr></table><p class='muted'>{e['status']}</p>{src}</div>"
    nexts = ''.join(card(e) for e in next_rows(D))
    inputs = ''.join(f"<label>{s} {D[s]['name']}<input type='number' min='0' step='1' value='1000' data-id='{s}' data-sum='{D[s]['ttm_sum']}'></label>" for s in D)
    pm = json.dumps({s: D[s]['pay_months'] for s in D})
    return f"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>台股高股息 ETF 除息行事曆＋配息試算表（免費下載）｜全球衝擊雷達</title>
<meta name="description" content="0056、00878、00919、0050、00918 的除息日、發放日、每單位配息歷史，附可下載 Excel 配息試算表與月現金流試算。歷史資料整理，非投資建議。">
<link rel="canonical" href="{SITE}/etf-calendar/">
<style>body{{font:16px/1.6 -apple-system,'Noto Sans TC',sans-serif;max-width:860px;margin:0 auto;padding:16px;background:#0f1218;color:#e8eaee}}a{{color:#ffd23f}}h1{{font-size:1.5rem}}.card{{background:#171c26;border:1px solid #2a3140;border-radius:10px;padding:12px 16px;margin:12px 0}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #2a3140;padding:4px 8px;text-align:left}}.n{{text-align:right}}.muted{{color:#9aa3b2;font-size:.9rem}}.btn{{display:inline-block;background:#ffd23f;color:#111;padding:10px 18px;border-radius:8px;font-weight:700;text-decoration:none;margin:4px 8px 4px 0}}label{{display:block;margin:6px 0}}input{{margin-left:8px;width:110px}}small{{color:#9aa3b2;font-weight:400}}.warn{{border-left:4px solid #ffd23f;padding-left:10px}}td,th{{white-space:nowrap}}th{{white-space:normal}}label{{display:flex;justify-content:space-between;align-items:center;gap:10px;margin:8px 0;font-size:16px}}input[type=number]{{font-size:16px;height:44px;width:8.5em;padding:0 10px;border-radius:8px;border:1px solid #2a3140;background:#0f1218;color:#e8eaee;text-align:right}}nav a{{display:inline-block;padding:12px 6px}}summary{{cursor:pointer;padding:10px 0;color:#ffd23f}}@media(max-width:480px){{body{{padding:12px}}h1{{font-size:1.6rem}}td,th{{padding:8px 6px}}}}</style></head><body>
<nav><a href="/">全球衝擊雷達</a> · <a href="/trend/">新趨勢</a> · <a href="/about">關於</a></nav>
<h1>台股高股息 ETF 除息行事曆＋配息試算表</h1>
<p>整理 0056、00878、00919、0050、00918 的歷史除息日、發放日與每單位現金配息，附可下載的 Excel 試算表（輸入持有單位數，自動算近 12 個月配息與月現金流）。<b>免費下載，無需註冊。</b></p>
<p><a class="btn" href="/etf-calendar/etf-dividend-calendar.xlsx" download data-dl="xlsx">下載 Excel 試算表</a><a class="btn" href="/etf-calendar/etf-dividend-history.csv" download data-dl="csv">下載歷史配息 CSV</a></p>
<p class="warn"><b>非投資建議。</b>本頁僅整理公開歷史資料供個人試算，不構成任何投資建議；歷史配息不代表未來，金額與日期以投信公告為準。資料日期 {TODAY}。</p>
<h2>下一期除息公告</h2><p class='muted'>查證日期 {ANN['checked']}。預估為期前公告金額，實際以期後公告為準；未公告不填市場預估。</p>{nexts}
<h2>線上試算（近 12 個月已除息配息）</h2><div class="card">{inputs}<p>近 12 個月試算現金配息合計：<b id="tot">0</b> 元（未計稅費）</p><p class="muted">試算＝持有單位數 × 近 12 個月每單位現金配息加總；非預測。</p></div>
<h2>各檔除息行事曆</h2>{cal}
<h2>常見問題</h2><p><b>資料哪來？</b>FinMind 彙整公開資料，更新時間見上。<b>0050？</b>0050 已於 2025 年 6 月 18 日完成 1 拆 4 受益權單位分割（元大投信公告，非除權），分割前的每單位配息金額不可與分割後直接比較。<b>會員／付費？</b>目前免費；之後可能推出進階工具，不影響本表。</p>
<p class="muted">【AI 揭露】本頁與試算表由 AI 輔助製作，資料以程式整理。來源與方法：<a href="/about">關於本站</a>。</p>
<script>
const inputs=[...document.querySelectorAll('input[data-id]')];function calc(){{let t=0;inputs.forEach(i=>t+=(+i.value||0)*(+i.dataset.sum));document.getElementById('tot').textContent=Math.round(t).toLocaleString()}}inputs.forEach(i=>i.addEventListener('input',calc));calc();
</script></body></html>"""
def main():
    os.makedirs(OUT, exist_ok=True); raw = fetch(); D = prep(raw)
    json.dump(dict(asof=str(TODAY), checked=ANN['checked'], next=next_rows(D), data=D), open(f'{OUT}/data.json', 'w'), ensure_ascii=False, indent=1)
    with open(f'{OUT}/etf-dividend-history.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['代號', '名稱', '除息日', '發放日', '每單位現金配息', '公告日'])
        for sid, x in D.items():
            for r in x['rows']: w.writerow([sid, x['name'], r['ex'], r['pay'], r['cash'], r['announce']])
    xlsx(D, f'{OUT}/etf-dividend-calendar.xlsx'); main_html = page(D)
    tok = ''
    try: tok = open(f'{H}/wa_token.txt').read().strip()   # Cloudflare Web Analytics beacon token（使用者在 CF 後台建立站台後填入；空＝不注入）
    except Exception: pass
    beacon = f'<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{{"token": "{tok}"}}\'></script>' if tok else ''
    open(f'{OUT}/index.html', 'w', encoding='utf-8').write(main_html.replace('</body>', beacon + '</body>'))
    for ch in ('yt', 'fb', 'ig', 'threads'):   # 各通路專屬入口（同頁、noindex、canonical 指主頁）：靜態站無伺服器端計數，以「路徑」區分來源，供 CF Web Analytics 逐路徑統計點擊
        os.makedirs(f'{OUT}/go/{ch}', exist_ok=True)
        open(f'{OUT}/go/{ch}/index.html', 'w', encoding='utf-8').write(main_html.replace('<link rel="canonical"', '<meta name="robots" content="noindex"><link rel="canonical"').replace('</body>', beacon + '</body>'))
    print('OK', OUT, {s: (x['ttm_sum'], x['freq']) for s, x in D.items()})
if __name__ == '__main__': main()
