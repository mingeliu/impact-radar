"""每週長片「新名詞解碼型」腳本：事實須附來源並通過查證，LLM（產線既有的 hermes_llm_call）只負責串講（2026-12-26）。
佇列項目 facts=[{"text": 事實句, "source_url": 網址, "check": [來源頁面必須出現的字串…]}]，至少 6 條。
查證：逐條抓來源頁，check 字串全部出現才採用；事實句內的每個數字必須列在 check。
LLM 輸出守門：任何未出現在已查證事實中的數字 → 整句丟棄（含中文數字量詞）；剩餘字數不足 → 失敗（不上片）。"""
import base64, difflib, html, json, os, re, subprocess, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
NUM = re.compile(r'\d+(?:[.,]\d+)*')
CN_NUM = re.compile(r'[零一二兩三四五六七八九十百千萬億]{2,}|[二兩三四五六七八九十百千萬億](?=[成倍家檔億萬元年月%％])')
SIMPLIFIED = set('这们为发过应说对时产业链么实现济资电车专东两严举义习书买乱亏云亚亲价众优会传体关养写军农则刚别')
CN_STYLE = re.compile(r'[〇○]|[零一二三四五六七八九十]點[零一二三四五六七八九]|百分之[零一二三四五六七八九十]')   # 中文寫法的數字會繞過查證比對，一律丟棄
MAX_CHARS = 3700   # 約 10.5 分鐘，避免超過 720 秒上限
GEN_CHARS = 4800   # 產稿多備，供逐句查證刪除
ABSOLUTE = ['沒有人', '沒有一家', '沒有任何', '沒有公司', '尚無', '無一', '唯一', '第一家', '首家', '最大', '最強', '最早', '最快', '必然', '一定會', '保證', '確定會', '龍頭', '領先']   # 事實清單沒寫就不准講
MIN_CHARS = 3100   # 約 8.7 分鐘（實測 5.9 字/秒），低於此長片過不了 480 秒
FOREIGN = ['英特爾', '三星', '輝達', 'AMD', 'AWS', '超微', '蘋果', '博通', '康寧', 'SKC', 'Absolics', 'Ibiden', '揖斐電', 'LPKF', 'SCHOTT', 'DNP', 'TOPPAN', 'JNTC', '京東方', 'Google', '谷歌', '微軟', 'Meta', '亞馬遜', '特斯拉', 'SpaceX', '美光', 'SK海力士', '海力士', '高通', '聯發科', '日月光', '安靠']
ALWAYS = {'台積電'}   # 事實清單未提及時仍一併擋下，見 names()

def names():
    """台股上市／上櫃公司簡稱＋常見外商名。抓不到清單就失敗（不在沒有守門的情況下上片）。"""
    out = set(FOREIGN) | ALWAYS
    for url, key in (('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL', 'Name'), ('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes', 'CompanyName')):
        rows = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60))
        got = {r[key].split('-')[0].rstrip('*') for r in rows if len(r.get(key, '')) >= 2 and not re.search(r'\d', r.get(key, ''))}
        if len(got) < 300: raise RuntimeError(f'公司名清單異常 {url}: {len(got)}')
        out |= got
    return out
def norm(s): return s.replace(',', '')

def fetch_text(url):
    raw = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read().decode('utf-8', 'replace')
    return norm(re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', raw))))

def verify_facts(facts, fetch=fetch_text):
    ok = []
    for f in facts:
        chk = [norm(re.sub(r'\s+', '', c)) for c in f.get('check') or []]
        if not f.get('source_url') or not chk: continue
        if any(not any(n in c for c in chk) for n in NUM.findall(norm(f['text']))): continue
        try: page = fetch(f['source_url'])
        except Exception: continue
        if all(c in page for c in chk): ok.append(f)
    return ok

def guard(sentences, facts, companies=()):
    allowed = set(n for f in facts for n in NUM.findall(norm(f['text'])))
    src = ''.join(f['text'] for f in facts)
    banned = [c for c in companies if c not in src]
    return [s for s in sentences if all(n in allowed for n in NUM.findall(norm(s))) and all(m in src for m in CN_NUM.findall(s)) and not any(c in s for c in banned) and not SIMPLIFIED & set(s) and not CN_STYLE.search(s) and not any(w in s and w not in src for w in ABSOLUTE)]

REMOTE = '''
import os,sys,json,base64,time,urllib.request,ssl,contextlib
sys.path.insert(0,os.path.expanduser("~/my_knowledge_vault/scripts"))
import llm_guard
s,u=json.loads(base64.b64decode("@@PAYLOAD@@"))
ctx=ssl.create_default_context()
out=""
with contextlib.redirect_stdout(sys.stderr), llm_guard.serialize("longform_decode"):
    for p in ("HERMES_LLM", "HERMES_LLM_FALLBACK"):
        url,model,key=(os.environ.get(p+x,"") for x in ("_URL","_MODEL","_TOKEN"))
        if not url: continue
        body=json.dumps(dict(model=model,messages=[dict(role="system",content=s),dict(role="user",content=u)],max_tokens=5000,temperature=0.4)).encode()
        for attempt in (1,2):
            try:
                r=urllib.request.urlopen(urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","Authorization":"Bearer "+key}),timeout=240,context=ctx)
                out=(json.load(r)["choices"][0]["message"].get("content") or "").strip()
                if out: break
            except Exception as e:
                print(model,"attempt",attempt,type(e).__name__,getattr(e,"code",""))
                if getattr(e,"code",0) in (400,401,403,404,422): break
                time.sleep(15)
        if out: break
print("@@OUT@@"+out, file=sys.__stdout__)
'''

def llm(system, user):
    """經 ssh 在 hermes 用產線的 LLM 端點（主模型→備援，source ~/.env；金鑰不離開 hermes）。
    不用 hermes_llm_call：它的 strip_reasoning 是為晨報格式寫的，會把一般旁白整段切掉。"""
    host = re.search(r"host='([^']+)'", open(f'{H}/pipeline.py', encoding='utf-8').read()).group(1)
    code = REMOTE.replace('@@PAYLOAD@@', base64.b64encode(json.dumps([system, user]).encode()).decode())
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', host, 'set -a; . ~/.env >/dev/null 2>&1; set +a; python3 -'], input=code, capture_output=True, text=True, timeout=1100)
    out = r.stdout.split('@@OUT@@', 1)[1].strip() if '@@OUT@@' in r.stdout else ''
    if r.returncode or not out: raise RuntimeError('LLM 呼叫失敗 ' + r.stderr[-200:])
    return out

def judge(lines, facts, ask):
    """第二道查證：另一次 LLM 呼叫逐句比對事實，回傳沒有依據的句子序號集合。呼叫失敗或回覆格式不符就丟例外（不上片）。"""
    system = ('你是事實查核員。給你「事實」與編號句子。只挑出會讓觀眾得到錯誤事實的句子：'
              '(1) 陳述了事實清單沒有的具體狀態、事件、比較、時程或排名（例如說某公司已經或尚未做到某件事）；(2) 與事實矛盾；(3) 把「可能、預計、推估」講成確定。'
              '下列一律通過：忠實改寫或歸納事實、名詞解釋與常識比喻、提問與轉場、查證方法的建議、以「推論」開頭且不與事實矛盾的看法。'
              '只輸出有問題的句子編號，用半形逗號分隔；沒有就輸出 NONE。不要任何說明。')
    bad = set(); base = '事實：\n' + '\n'.join('- ' + f['text'] for f in facts) + '\n句子：\n'
    for a in range(0, len(lines), 40):
        out = ask(system, base + '\n'.join(f'{a + i + 1}. {x}' for i, x in enumerate(lines[a:a + 40]))).strip()
        if not re.fullmatch(r'NONE|[\d\s,，、]+', out): raise RuntimeError(f'查核回覆格式不符: {out[:80]}')
        bad |= {int(n) - 1 for n in re.findall(r'\d+', out)}
    return bad

SECTIONS = ['先講結論', '這個名詞是什麼', '為什麼現在重要', '供應鏈怎麼走', '已知事實與推論', '風險與反面看法', '後續觀察']
EXTRA = ['觀眾常見疑問', '白話再整理一次', '怎麼自己查證']   # 字數不足時才追加

def build(item, fetch=fetch_text, ask=llm, companies=None):
    facts = verify_facts(item.get('facts') or [], fetch)
    if len(facts) < 6: raise RuntimeError(f'通過查證的事實只有 {len(facts)} 條（<6），不上片')
    companies = names() if companies is None else companies
    system = ('你是繁體中文財經解說撰稿人。只能使用提供的事實，不得新增任何數字、公司名、訂單或時間。推論必須用「推論」字樣標明。不給投資建議、不喊買賣。'
              '用白話解釋事實的意思與彼此關係，可以打比方、提出觀眾會問的問題再回答，但不要重複已寫過的句子。'
              '只輸出旁白本文，不要標題、不要編號；每句 20 到 38 字、單獨一行；寫 24 到 30 句。數字一律用阿拉伯數字，照事實原樣寫。')
    base = f'題目：{item["title"]}\n事實：\n' + '\n'.join('- ' + f['text'] for f in facts)
    parsed = []; kept = []; chars = 0; quota = GEN_CHARS // len(SECTIONS)
    for head in SECTIONS + EXTRA:
        if head in EXTRA and chars >= GEN_CHARS: break
        try: out = ask(system, base + f'\n本次只寫影片中「{head}」這一段。\n已寫過的句子（不要重複）：\n' + '\n'.join(x for _, ss in parsed for x in ss[:4]))
        except RuntimeError: continue
        ss = guard([re.sub(r'^[-*•\s]*(?:\d+[.、)]\s*)?', '', l).strip() for l in out.split('\n') if l.strip() and not l.strip().startswith('#')], facts, companies)
        sec = []; used = 0
        for x in ss:   # 去掉與前面近似重複的句子，並限制每段字數
            if not 6 <= len(x) <= 60 or used + len(x) > quota or any(difflib.SequenceMatcher(None, x, y).ratio() > 0.55 for y in kept): continue
            sec.append(x); kept.append(x); used += len(x)
        ss = sec
        print(f'段落 {head}: 保留 {len(ss)} 句', flush=True)
        if ss: parsed.append((head[:10], ss)); chars += sum(map(len, ss))
    flat = [x for _, ss in parsed for x in ss]
    drop = {flat[i] for i in judge(flat, facts, ask) if 0 <= i < len(flat)}
    print(f'逐句查核：{len(flat)} 句刪 {len(drop)} 句', flush=True)
    for x in sorted(drop, key=flat.index): print('  刪', x)
    parsed = [(h, [x for x in ss if x not in drop]) for h, ss in parsed]
    total = sum(len(x) for _, ss in parsed for x in ss)
    while total > MAX_CHARS:   # 從句數最多的段落尾端裁到上限
        big = max(parsed, key=lambda p: len(p[1])); total -= len(big[1].pop())
    parsed = [(h, ss) for h, ss in parsed if ss]
    cards = [f.get('card') or ['查證事實', f['check'][0][:10]] for f in facts]
    per = max(1, -(-len(cards) // max(1, len(parsed))))
    chapters, lines = [], []
    for i, (head, ss) in enumerate(parsed):
        mine = [cards[(i * per + j) % len(cards)] for j in range(min(max(per, 3), 6))]
        rows = [[c[0], c[1], j * len(ss) // len(mine)] for j, c in enumerate(mine)]
        chapters.append(dict(title=head, n=len(ss), panel=dict(title=head, rows=rows))); lines += ss
    tail = ['本片只整理公開資料，推論部分不代表公司公告，也不是投資建議。', '旁白為 AI 合成語音，文稿與畫面由程式自動產生。']
    chapters.append(dict(title='聲明', n=2, panel=dict(title='聲明', rows=[]))); lines += tail
    if len(chapters) < 5 or sum(map(len, lines)) < MIN_CHARS: raise RuntimeError(f'守門後腳本不足（{len(chapters)} 章、{sum(map(len, lines))} 字）')
    t = item['title']
    import longform_calc
    return dict(title=t, chapters=chapters, lines=lines, speech=[longform_calc.speak(l) for l in lines], facts=facts, intro=f'{t} 本片依公開報導與公司法說轉述整理，每條事實都比對過來源頁面；推論部分另行標明。', tags=['台股', 'AI 供應鏈', '全球衝擊雷達'],
                sources=list(dict.fromkeys(f['source_url'] for f in facts)), thumb=item.get('thumb') or [t[:8], '一次看懂', '全球衝擊雷達'])
