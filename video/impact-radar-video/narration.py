#!/usr/bin/env python3 -I
"""由 04_final.txt 第一則事件組旁白（一行一句）與影片 meta。
用法: narration.py 04_final.txt DATE OUT_DIR   → OUT_DIR/lines.txt、OUT_DIR/meta.json
旁白=鉤子+摘要第1句+核心影響傳導路徑（無則摘要第2句）+受益股名+受害股名+影響時序3句+免責；只唸股名不唸代碼/股價。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(3, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, re, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://impact-radar.mingeliu.workers.dev'
DISCLAIMER = '以上僅供資訊參考，不構成投資建議。'
HORIZON = [(r'^短', '短期一週內，'), (r'^中', '一到三個月，'), (r'^長', '三個月以上，')]

def rules():
    return json.load(open(os.path.join(HERE, 'voice_rules.json'), encoding='utf-8'))

_GLOSS = None
def _gloss():
    global _GLOSS
    if _GLOSS is None:
        g = json.load(open(os.path.join(HERE, 'zh_glossary.json'), encoding='utf-8'))
        items = list({**g.get('names', {}), **g.get('terms', {})}.items())
        items.sort(key=lambda kv: -len(kv[0]))          # 長詞優先（AI Agent 先於 Agent）
        _GLOSS = [(re.compile(r'(?<![A-Za-z0-9])' + re.escape(k).replace(r'\ ', r'\s+') + r'(?![A-Za-z0-9])', re.I), v) for k, v in items]
    return _GLOSS

def zh(text):
    """英文詞中文化（詞表 zh_glossary.json）；網址與 #hashtag 原樣保留，詞表外的專名／型號不動。"""
    if not text: return text
    out = []
    for part in re.split(r'(https?://\S+|#\w+)', text):
        if part.startswith(('http://', 'https://', '#')): out.append(part); continue
        for rx, v in _gloss(): part = rx.sub(v, part)
        out.append(part)
    return re.sub(r'(?<=[一-鿿]) +(?=[一-鿿])', '', ''.join(out))

DANGLE = '的與及在對將把和或是為從向於以被讓使由並而但'
def is_complete(s):
    """完整句檢查（旁白用）：句末標點、不以虛詞／頓號結尾、不停在『由…、…、…』『沿著X』這類沒說完的結構。"""
    s = (s or '').strip()
    if not re.search(r'[。？！]$', s): return False
    body = s[:-1].rstrip()
    if len(body) < 4 or body[-1] in DANGLE + '，、；：（(「『': return False
    last = re.split(r'[，；：]', body)[-1]
    if '、' in last and re.search(r'(由|包括|包含|例如|比如|像是|諸如|分別是|分別為)', last):   # 條列開頭卻停在清單中間（最後一項短、且沒有『組成／的』收尾）
        tail = last.split('、')[-1]
        if len(tail) <= 8 and not re.search(r'(組成|構成|而成|等|之類|為主|組合|的|為|是|有)', tail): return False
    if re.match(r'(當|如果|若|一旦|雖然|即使|儘管|只要|除非)', body) and not re.search(r'[，；]', body): return False   # 只有條件從句、沒有主句
    if re.search(r'(沿著|透過|依照|根據|按照|針對|關於|至於|像是|例如|比如|包括|包含|在於)[^，。；？！]{0,12}$', body): return False
    return True

def sanitize(t, level=1):
    """level1=查表+通則；level2=再剔除 BlueMagpie 可能不支援的字元。"""
    r = rules(); t = zh(t)
    for a, b in r['table']: t = re.sub(a, b, t)
    if level >= 1:
        for a, b in r['generic']: t = re.sub(a, b, t)
    if level >= 2:
        for a, b in r.get('strict_generic', []): t = re.sub(a, b, t)
        t = re.sub(r['strict_keep'], '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return re.sub(r'(?<=[一-鿿，。、？！：；]) | (?=[一-鿿，。、？！：；])', '', t)

def first_event(text):
    m = re.search(r'^I\.\s.*?(?=^II\.\s|\Z)', text, re.S | re.M)
    if not m: raise ValueError('找不到第一則事件 (I.)')
    return m.group(0)

def events(text):
    """依 I./II./III. 切事件；與 hermes global_impact_radar_fb_publisher 同規則去重（中文 bigram 相似度 >0.15 視為同事件，留第一則）。回傳事件區塊清單。"""
    parts = re.split(r"\n(?=[IVX]+\.\s)", text.strip())
    evs = [p.strip() for p in parts if re.match(r"[IVX]+\.\s", p.strip())]
    def grams(t):
        z = "".join(re.findall(r"[\u4e00-\u9fff]", t)); return set(z[i:i+2] for i in range(len(z)-1))
    out = []
    for e in evs:
        g = grams(e)
        if g and any(grams(k) and len(g & grams(k)) / max(1, len(g | grams(k))) > 0.15 for k in out): continue
        out.append(e)
    clean = [e for e in out if not garbled_event(e)]   # 2026-12-27 選題階段丟棄整篇亂碼事件（標題或鉤子含上游亂碼代碼）；全被丟光時退回原清單不擋產線
    if len(clean) < len(out): print(f'[narration] 丟棄亂碼事件 {len(out) - len(clean)} 則', file=sys.stderr)
    return clean or out

def garbled_event(ev):
    head = ev.splitlines()[0] if ev.strip() else ''
    hk = re.search(r'FB鉤子：(.+)', ev)
    return has_code_noise(head) or has_code_noise(hk.group(1) if hk else '')

def relabel_single(block):
    """把第 n 則事件改標成 I.，讓既有 parse/opusvideo/hfvideo（只讀 I. 區塊）不用改。"""
    return re.sub(r'^[IVX]+\.\s', 'I. ', block.strip(), count=1) + '\n'

def names(block):
    out = []
    for l in block.splitlines():
        m = re.match(r'[•·\-\*]\s*([^\s\d（(]+)', l.strip())
        if m: out.append(m.group(1))
    return out

def listed(ev):
    """名稱後直接帶 4 碼代號的才是個股（頁面個股表同一標準）；「追高部位」「年初持股人」這類泛稱不算。"""
    return set(re.findall(r'^[•·\-\*]\s*([^\s\d（(：:]+)\s*[（(]?\s*\d{4}(?!\d)', ev, re.M))

def real(p, side):
    return [x for x in p.get(side, []) if x and ('listed' not in p or x in p['listed'])]

STOCK_SIDES = (('受益股', 'benefit'), ('受害股', 'harm'))

def check_stocks(lines, final_text):
    """守門：受益股／受害股句（畫面名單與回顧卡同源）只准列個股；混入泛稱就丟例外（呼叫端告警、不出片）。"""
    ok = listed(first_event(final_text))
    bad = [n for l in lines if l.startswith(('受益股：', '受害股：')) for n in re.split(r'[、，,]', l.split('：', 1)[1].rstrip('。')) if n.strip() not in ok]
    if bad: raise ValueError(f'名單含非個股泛稱: {"、".join(bad)}')

def parse(text):
    ev = first_event(text)
    title = ev.splitlines()[0].split('. ', 1)[1].strip()
    def grab(pat):
        m = re.search(pat, ev, re.S | re.M); return m.group(1).strip() if m else ''
    hook = grab(r'^FB鉤子：(.+?)$'); summ = grab(r'^摘要：(.+?)$')
    ben = names(grab(r'^受益股：\s*\n(.*?)(?:\n\s*\n|^受害股)'))
    harm = names(grab(r'^受害股：\s*\n(.*?)(?:\n\s*\n|^核心影響)'))
    seq = re.search(r'^影響時序：\s*\n(.*?)(?:\n\s*\n|\Z)', ev, re.S | re.M)
    hz = []
    for l in (seq.group(1).splitlines() if seq else []):
        m = re.match(r'\s*(短|中|長)[（(][^）)]*[）)]\s*[：:]\s*(.+)', l)
        if m:
            pre = next(p for rx, p in HORIZON if re.match(rx, m.group(1)))
            hz.append(pre + m.group(2).strip().rstrip('。') + '。')
    impact = grab(r'^核心影響：(.+?)$')
    if _retention(): impact = re.sub(r'(?<=[一-鿿])[ \u3000]{2,}(?=[一-鿿])', '，', impact)   # 上游偶以連續空格代替標點，清理後會整句黏成一串
    impact = zh(impact)   # 傳導路徑（事件→產業→台廠訂單/營收/毛利）
    path, acc = [], ''
    for x in [s + '。' for s in re.split(r'。', impact) if s.strip()]:
        if not is_complete(x) or len(acc) + len(x) > 120: break
        path.append(x); acc += x
    if not path:   # 單句過長：退回以分號切出的完整前段
        first = re.split(r'[；;]', impact)[0].strip().rstrip('。，、')
        if first and len(first) <= 120 and is_complete(first + '。'): path = [first + '。']
    title, hook, summ = zh(title), zh(hook), zh(summ)
    sents = [s + '。' for s in re.split(r'。', summ) if s.strip()]
    good = [x for x in sents if is_complete(x)] or sents[:1]
    sents = good[:1] + path if path else good[:2]   # 有傳導路徑就取代第二句摘要（長度不變）
    return dict(title=title, hook=hook, summary=summ, summary_sents=sents, benefit=ben, harm=harm, horizons=hz, listed=listed(ev))

def scrub_noise(p):
    """旁白／說明內文清碼（2026-12-26）：含上游亂碼代碼（如「A:6與D:3」）的摘要句整句剔除；全部句子都含亂碼時保留原樣並標 p['code_noise_kept']。標題另由 meta() 處理。"""
    sents = p['summary_sents']; keep = [x for x in sents if not has_code_noise(x)]
    p['code_noise_dropped'] = len(sents) - len(keep)
    if keep and len(keep) < len(sents):
        if keep[0].startswith('分級審查'): keep[0] = '更嚴格的審查' + keep[0][4:]   # 剔除含代碼句後，首句不留無前文的「分級」
        p['summary_sents'] = keep; p['summary'] = ''.join(x if x.endswith(('。', '！', '？')) else x + '。' for x in keep)
    elif not keep: p['code_noise_kept'] = True
    # 摘要尾端若殘留含亂碼的個股理由等，說明欄再保險剔除
    if has_code_noise(p.get('summary', '')) and keep:
        p['summary'] = ''.join(x for x in re.findall(r'[^。！？]+[。！？]?', p['summary']) if not has_code_noise(x))
    return p

def build(text):
    p = scrub_noise(parse(text))
    R = _retention()
    if R: p['summary_sents'] = R.one_topic(p['summary_sents'], text, p['benefit'] + p['harm'])
    if not p['hook'] or not p['summary_sents'] or not p['benefit'] or not p['harm'] or len(p['horizons']) < 3:
        raise ValueError(f"事件欄位不完整: hook={bool(p['hook'])} sum={len(p['summary_sents'])} ben={len(p['benefit'])} harm={len(p['harm'])} hz={len(p['horizons'])}")
    lines = [p['hook'].rstrip('。') + '？' if not p['hook'].endswith(('？', '。')) else p['hook']] + p['summary_sents'] \
        + [f'{label}：' + '、'.join(real(p, side)) + '。' for label, side in STOCK_SIDES if real(p, side)]   # 2026-01-02：泛稱不唸、不上畫面；沒有個股的那一側整句不寫
    q, a, hz = R.morning_loop(p['horizons']) if R else ('', '', p['horizons'])
    if q: lines[len(p['summary_sents'])] += q   # 中段問句併在最後一句摘要尾：句數與版式角色不變
    lines += hz + [a + DISCLAIMER]
    h = None if '（族群推論）' in first_event(text) or re.search(r'未證實|尚未定案|提議', p['title'] + p['hook']) else impact_hook(p)   # 2026-12-27 人工定稿事件（族群推論）：保留原鉤子，不把推論講成結論；2026-12-26：前 3 秒結論衝擊句（受益／承壓名單直接來自報告；字幕與旁白同一行）
    if h: p['hook_q'] = lines[0]; lines[0] = h
    p['hook_type'] = 'impact' if h else 'question'
    p['follow'], p['follow_variant'] = follow_reason('morning', f"{p['title']} {p['hook']}")
    lines[-1] += p['follow']   # 併在聲明句尾：句數與版式角色不變
    return p, [sanitize(l) for l in lines]

def _retention():
    """完播率規則（retention.py）；關閉或任何錯誤回 None＝沿用原旁白。"""
    try:
        if HERE not in sys.path: sys.path.append(HERE)
        import retention
        return retention if retention.enabled() else None
    except Exception as e:
        print(f'[narration] 完播率規則略過: {type(e).__name__}: {e}', file=sys.stderr); return None

def follow_reason(kind, text):
    """結尾追蹤理由句（follow_hook.py）；模組缺失或任何錯誤都沿用原結尾。"""
    try:
        if HERE not in sys.path: sys.path.append(HERE)
        import follow_hook
        return follow_hook.make(kind, text)
    except Exception as e:
        print(f'[narration] 追蹤句略過: {type(e).__name__}: {e}', file=sys.stderr); return '', 'none'

def impact_hook(p, maxc=20):
    """『{受益1}、{受益2}受惠，{承壓1}承壓。』≤maxc 字（約 3 秒內念完）；任一側缺則只寫另一側；兩側都缺回 None（沿用原鉤子）。"""
    ben = real(p, 'benefit')[:2]; har = real(p, 'harm')[:2]
    def mk(b, h):
        parts = []
        if b: parts.append('、'.join(b) + '受惠')
        if h: parts.append('、'.join(h) + '承壓')
        return '，'.join(parts) + '。' if parts else None
    for b, h in ((ben, har), (ben[:2], har[:1]), (ben[:1], har[:1]), (ben[:1], []), ([], har[:1])):
        t = mk(b, h)
        if t and len(t) <= maxc: return t
    return None

CODE_NOISE = re.compile(r'(?<![A-Za-z0-9])[A-Za-z]\s?[:：]\s?\d{1,2}(?![A-Za-z0-9])|(?<![A-Za-z0-9])\d{1,2}\s?[與及和、]\s?[A-Za-z]\d{1,2}(?![A-Za-z0-9])')   # 2026-12-26：上游亂碼式代碼（如「A:6與D:3分級」）觀眾看不懂
def has_code_noise(t): return bool(CODE_NOISE.search(t or ''))

def meta(p, date, lines):
    hook = p['hook'].rstrip('。')
    if has_code_noise(hook) and lines and not has_code_noise(lines[0]): hook = lines[0].rstrip('。')   # 標題含亂碼代碼 → 改用結論句（受惠／承壓）
    title = f"{hook} #Shorts"
    if len(title) > 100: title = f"{hook[:100-len(' #Shorts')-1]}… #Shorts"
    link = f'{SITE}/{date}'
    follow = p.get('follow', '')
    stocks = '\n'.join(f"{label}：{'、'.join(real(p, side))}" for label, side in (('受益股', 'benefit'), ('受害股', 'harm')) if real(p, side))   # 沒有個股的那一側整行不寫
    desc = (f"{p['summary']}\n\n" + (f"{stocks}\n\n" if stocks else '') + f"完整報告：{link}\n\n"
            + (f"{follow}\n\n" if follow else '') +
            "【AI 揭露】本影片文稿由 AI 彙整新聞後生成，旁白為 AI 合成語音（BlueMagpie TTS），畫面為程式自動合成。\n"
            "【免責聲明】內容僅供資訊參考，不構成投資建議，投資請自行評估風險。\n\n#Shorts #台股 #全球衝擊雷達")
    return dict(date=date, event_title=p['title'], title=title, description=desc, link=link, tags=['Shorts', '台股', '全球衝擊雷達'], lines=lines, hook_type=p.get('hook_type', 'question'), hook_q=p.get('hook_q', ''), follow=follow, follow_variant=p.get('follow_variant', 'none'))

if __name__ == '__main__':
    src, date, out = sys.argv[1:4]
    p, lines = build(open(src, encoding='utf-8').read())
    os.makedirs(out, exist_ok=True)
    open(f'{out}/lines.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(meta(p, date, lines), open(f'{out}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n'.join(lines))
