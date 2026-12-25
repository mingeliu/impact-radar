# 在 hermes 上執行（stdin 傳入）：FinMind TaiwanStockDividend → stdout JSON。token 只留在 hermes，不印出。
import os, json, urllib.request, urllib.parse, sys
env = {}
for p in ('~/.env', '~/.hermes/.env'):
    try:
        for l in open(os.path.expanduser(p)):
            if '=' in l and not l.startswith('#'): k, v = l.strip().split('=', 1); env[k] = v
    except Exception: pass
T = env['FINMIND_API_KEY']; out = {}
for sid in ('0056', '00878', '00919', '0050', '00918'):
    u = 'https://api.finmindtrade.com/api/v4/data?' + urllib.parse.urlencode(dict(dataset='TaiwanStockDividend', data_id=sid, start_date='2023-01-01', token=T))
    r = json.load(urllib.request.urlopen(u, timeout=40))
    if r.get('status') != 200: sys.exit(f'FinMind {sid} 失敗 {r.get("msg")}')
    out[sid] = [dict(announce=x['date'], year=x['year'], ex=x['CashExDividendTradingDate'], pay=x['CashDividendPaymentDate'],
                     cash=round(float(x['CashEarningsDistribution'] or 0) + float(x['CashStatutorySurplus'] or 0), 4)) for x in r['data'] if (x.get('CashExDividendTradingDate') or '')]
print(json.dumps(out, ensure_ascii=False))
