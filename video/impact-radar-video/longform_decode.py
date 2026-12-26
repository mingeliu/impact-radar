"""每週長片「新名詞解碼型」腳本：事實須附來源並通過查證，LLM（產線既有的 hermes_llm_call）只負責串講（2026-12-26）。
佇列項目 facts=[{"text": 事實句, "source_url": 網址, "check": [來源頁面必須出現的字串…]}]，至少 6 條。
查證：逐條抓來源頁，check 字串全部出現才採用；事實句內的每個數字必須列在 check。
LLM 輸出守門：任何未出現在已查證事實中的數字 → 整句丟棄（含中文數字量詞）；剩餘字數不足 → 失敗（不上片）。"""
import base64, html, json, os, re, subprocess, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
NUM = re.compile(r'\d+(?:[.,]\d+)*')
CN_NUM = re.compile(r'[零一二兩三四五六七八九十百千萬億]{2,}|[二兩三四五六七八九十百千萬億](?=[成倍家檔億萬元年月%％])')
MIN_CHARS = 2400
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

def guard(sentences, facts):
    allowed = set(n for f in facts for n in NUM.findall(norm(f['text'])))
    src = ''.join(f['text'] for f in facts)
    keep = [s for s in sentences if all(n in allowed for n in NUM.findall(norm(s))) and all(m in src for m in CN_NUM.findall(s))]
    return keep

def llm(system, user):
    """經 ssh 在 hermes 呼叫產線既有的 hermes_llm_call（金鑰不離開 hermes）。"""
    host = re.search(r"host='([^']+)'", open(f'{H}/pipeline.py', encoding='utf-8').read()).group(1)
    payload = base64.b64encode(json.dumps([system, user]).encode()).decode()
    code = ('import sys,os,json,base64,io,contextlib\nsys.path.insert(0,os.path.expanduser("~/my_knowledge_vault/scripts"))\n'
            f's,u=json.loads(base64.b64decode("{payload}"))\n'
            'with contextlib.redirect_stdout(sys.stderr):\n    import global_impact_radar_unified as g\n    r=g.hermes_llm_call(s,u,max_tokens=7000,timeout=300,min_length=1500,max_retries=2)\n'
            'print("@@OUT@@"+(r or ""))')
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', host, 'python3 -'], input=code, capture_output=True, text=True, timeout=900)
    if r.returncode or '@@OUT@@' not in r.stdout: raise RuntimeError('LLM 呼叫失敗 ' + r.stderr[-200:])
    return r.stdout.split('@@OUT@@', 1)[1]

SECTIONS = ['先講結論', '這個名詞是什麼', '為什麼現在重要', '供應鏈怎麼走', '已知事實與推論', '風險與反面看法', '後續觀察']

def build(item, fetch=fetch_text, ask=llm):
    facts = verify_facts(item.get('facts') or [], fetch)
    if len(facts) < 6: raise RuntimeError(f'通過查證的事實只有 {len(facts)} 條（<6），不上片')
    system = ('你是繁體中文財經解說撰稿人。只能使用提供的事實，不得新增任何數字、公司名、訂單或時間。推論必須用「推論」字樣標明。不給投資建議。'
              f'輸出 7 段，每段第一行為「## 段名」，段名依序為：{"、".join(SECTIONS)}；每段 10 到 18 句，每句不超過 40 字、單獨一行。')
    out = ask(system, f'題目：{item["title"]}\n事實：\n' + '\n'.join('- ' + f['text'] for f in facts))
    chapters, lines = [], []
    for blk in re.split(r'^##\s*', out, flags=re.M)[1:]:
        head, *body = blk.strip().split('\n')
        ss = guard([re.sub(r'^[-*\d.、\s]{0,4}(?=[^\d])', '', l).strip() for l in body if l.strip()], facts)
        ss = [s for s in ss if 6 <= len(s) <= 60]
        if not ss: continue
        rows = [[f'查證事實 {i + 1}', facts[i]['check'][0][:10], min(i, len(ss) - 1)] for i in range(len(chapters) % len(facts), min(len(facts), len(chapters) % len(facts) + 3))]
        chapters.append(dict(title=head.strip()[:10], n=len(ss), panel=dict(title=head.strip()[:10], rows=rows))); lines += ss
    tail = ['本片只整理公開資料，推論部分不代表公司公告，也不是投資建議。', '旁白為 AI 合成語音，文稿與畫面由程式自動產生。']
    chapters.append(dict(title='聲明', n=2, panel=dict(title='聲明', rows=[]))); lines += tail
    if len(chapters) < 5 or sum(map(len, lines)) < MIN_CHARS: raise RuntimeError(f'守門後腳本不足（{len(chapters)} 章、{sum(map(len, lines))} 字）')
    t = item['title']
    return dict(title=t, chapters=chapters, lines=lines, speech=lines, facts=facts, intro=f'{t} 本片依已查證的公開資料整理。', tags=['台股', 'AI 供應鏈', '全球衝擊雷達'],
                sources=[f['source_url'] for f in facts], thumb=[t[:8], t[8:18] or '一次看懂', '全球衝擊雷達'])
