"""三平台文案分版（規則式，不呼叫 LLM；晨報 kind=morning、新趨勢 kind=trend 共用）。
  yt(meta)      → title(搜尋詞前置，≤100，結尾 #Shorts)、description(首句含關鍵字)、tags
  ig(meta)      → caption(前 125 字內放關鍵字；中段內容；5–8 hashtag；AI 揭露)、cover_text(封面字兩行)
  threads(meta) → 短文案(<=500；1–2 hashtag；提問結尾)
輸入 meta = out/KEY/meta.json（含 title/description/link/tags/lines，趨勢另有 topic/source）。"""
import re, hashlib, datetime

def kind_of(key): return 'trend' if str(key).endswith('-trend') else 'morning'
def _stocks(desc):
    g = re.search(r'受益股[：:]\s*([^\n]+)', desc); b = re.search(r'受害股[：:]\s*([^\n]+)', desc)
    sp = lambda m: [x.strip() for x in re.split(r'[、,，\s]+', m.group(1)) if x.strip()] if m else []
    return sp(g), sp(b)
def _chunk1(meta):
    et = (meta.get('event_title') or '').strip(); c = et.split()[0] if et else meta['title'].replace(' #Shorts', '')
    return c[:30]
def _body(meta):  # 去掉 完整報告 之後的樣板
    return meta['description'].split('完整報告')[0].strip()
def _pick(key, pool): return pool[int(hashlib.md5(str(key).encode()).hexdigest(), 16) % len(pool)]
def _clause(s, n):
    s = re.split(r'[，。；？！?!]', s.strip())[0]; return s[:n]
def _wcut(t, n):
    if len(t) <= n: return t
    c = t[:n]; return (c.rsplit(' ', 1)[0] if ' ' in c else c) + '…'
def _sent(s, n):
    s = re.split(r'[。？！?!]', s.strip())[0]; return s if len(s) <= n else s[:n].rstrip('，、；') + '…'
def _follow(meta):
    """影音結尾追蹤理由句（meta.follow，與旁白／字幕同一句）；舊片沒有就空字串。"""
    return (meta.get('follow') or '').strip()

HEDGE = re.compile(r'傳(?!導|輸|統|產|承|真)|擬|預估|推估|估(?!值)')

def _conflict(meta):
    """標題公式的「衝突」段：FB 鉤子的第一個子句（太短就接第二句）。原事件有「傳／擬／估」而子句沒帶到時補標，不把未定案講成定案。"""
    cl = [c.strip() for c in re.split(r'[，。？！?!：:]|(?<!\d),|,(?!\d)', meta.get('title', '').replace(' #Shorts', '')) if c.strip()]
    if not cl: return ''
    c = cl[0] if len(cl[0]) >= 6 or len(cl) < 2 else f'{cl[0]}，{cl[1]}'
    if not 6 <= len(c) <= 22 or '一次看' in c or '受惠' in c or '承壓' in c: return ''
    src = f"{meta.get('event_title') or ''} {_body(meta).split(chr(10))[0].split('。')[0]}"
    return c + ('（未定案）' if HEDGE.search(src) and not HEDGE.search(c) else '')

def _numbers(meta):
    """「台股傳導＋數字」段：個股給檔數（照名單實數）；族群推論只寫「可能受惠」，不寫檔數。"""
    g, b = _stocks(meta.get('description', ''))
    if _group(g + b): return f'{g[0]}可能受惠' if g else ''
    return '、'.join(x for x in (f'{len(g)}檔受惠' if g else '', f'{len(b)}檔承壓' if b else '') if x)

def formula_title(meta, main, tail, limit=60):
    """衝突＋台股傳導＋數字：主鉤子必留，衝突段與數字段放得下才加（衝突優先）；任何錯誤退回原標題。"""
    parts = [main]
    try:
        fits = lambda ps: len('｜'.join(ps + [tail])) <= limit
        c = _conflict(meta)
        if c and c.split('（')[0] not in main and fits([c] + parts): parts = [c] + parts
        n = _numbers(meta)
        if n and n not in main and fits(parts + [n]): parts = parts + [n]
    except Exception as e: print('標題公式略過:', type(e).__name__, e)
    return '｜'.join(parts + [tail])

def _fit(parts, tail, limit=100):
    """parts 依重要性由高到低；超長就由尾端丟棄，tail 一定保留"""
    parts = list(parts)
    while parts and len('｜'.join(parts + [tail])) > limit: parts.pop()
    return '｜'.join(parts + [tail])

def _hook_line(meta):
    """第一句旁白（前 3 秒結論衝擊句）去句號；沒有就空字串。"""
    ls = meta.get('lines') or []
    return ls[0].rstrip('。') if ls else ''
def utm(link, source, medium, campaign):
    sep = '&' if '?' in link else '?'
    return f"{link}{sep}utm_source={source}&utm_medium={medium}&utm_campaign={campaign}"

LANDING = 'https://impact-radar.mingeliu.workers.dev/etf-calendar/'
_LIVE = {}
def topic_param(meta, key):
    """點擊歸因用題材代號：晨報 M<MMDD>-E<事件序>（同 posts.csv topic_code）；新趨勢 T<MMDD>（一天一題，對 topic_code 前綴）。key 不是日期開頭就回空字串。"""
    m = re.match(r'\d{4}-(\d\d)-(\d\d)(?:-e(\d+))?', str(key))
    if not m: return ''
    if kind_of(key) == 'trend': return f'T{m[1]}{m[2]}'
    return f"M{m[1]}{m[2]}-E{meta.get('event_no') or m[3] or 1}"

def landing(ch, campaign, topic=''):
    """免費名單磁鐵落地頁連結（各通路專屬路徑＋UTM＋題材代號）。落地頁未上線（HTTP≠200）就回空字串，呼叫端不放連結。"""
    if 'ok' not in _LIVE:
        try:
            import urllib.request; _LIVE['ok'] = urllib.request.urlopen(urllib.request.Request(LANDING, headers={'User-Agent': 'Mozilla/5.0'}), timeout=6).status == 200
        except Exception: _LIVE['ok'] = False
    return utm(f'{LANDING}go/{ch}/', ch, 'lead_magnet', campaign) + (f'&topic={topic}' if topic else '') if _LIVE['ok'] else ''

def yt(meta, key):
    """2026-12-26 一稿四包裝：YT＝搜尋型短標題（結論句＋台股受益股關鍵字，≤55 字）；說明首句含關鍵字；舊版長標題退場。"""
    k = kind_of(key); link = meta['link']
    if k == 'morning':
        g, b = _stocks(meta['description']); c = _chunk1(meta); hook = _hook_line(meta)
        et = (meta.get('event_title') or '').strip().split()[0] if (meta.get('event_title') or '').strip() else ''
        # 2026-12-28：主鉤子必留。impact 型＝第一句結論；其他（提問／排行型）＝事件標題。超長只丟事件詞前綴或截短鉤子，不以受益股清單取代
        tail = ('台股受益股' if g else '台股受害股' if b else '台股焦點') + ' #Shorts'; impact = meta.get('hook_type') == 'impact'
        main = (hook if impact else '') or meta['title'].replace(' #Shorts', '').strip()
        room = 60 - len(tail) - 1
        if len(main) > room: main = main[:room - 1].rstrip('，、；') + '…'
        title = formula_title(meta, main, tail)
        if title == f'{main}｜{tail}' and impact and 6 <= len(et) <= 14 and len(et) + 1 + len(main) <= room: title = f'{et}｜{title}'
        seen = '、'.join(x for x, names in (('受益股', g), ('受害股', b)) if names)
        first = f"{meta.get('event_title') or c}：" + (f'台股{seen}一次看。' if seen else '台股影響整理。')
        tags = ['Shorts', '台股', '全球衝擊雷達', '台股分析'] + (['受益股'] if g else []) + g[:3] + b[:2] + [c[:20]]
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; c = _wcut(topic, 40)
        n4 = f'{c}｜4個面向拆解'   # 新趨勢稿沒有台股名單，不硬套台股傳導
        title = _fit([n4 if len(n4) + len('｜新趨勢 #Shorts') <= 60 else c], '新趨勢 #Shorts', 60)
        first = f'{topic}——是怎麼回事？新趨勢四維度解析：技術根因、應用場景、現實盲點、未來演進。'
        tags = ['Shorts', '新趨勢', '全球衝擊雷達', '科技趨勢', '趨勢解析'] + (['Hacker News'] if 'Hacker' in meta.get('source', '') else [])
    tags = [t[:30] for t in dict.fromkeys(tags)]
    while len(','.join(tags)) > 450: tags.pop()
    desc = first + '\n\n' + meta['description']
    lm = landing('yt', k, topic_param(meta, key))
    if lm: desc += f'\n\n📊 免費下載：台股高股息 ETF 除息行事曆＋配息試算表（0056／00878／00919／0050／00918）\n{lm}\n（歷史資料整理，非投資建議）'
    return dict(title=title, description=desc, tags=tags)

def _cover(meta, key):
    if kind_of(key) == 'morning':
        g, b = _stocks(meta['description']); l1 = _clause((meta.get('lines') or [meta['title']])[0], 14)
        if meta.get('hook_type') == 'impact' and _hook_line(meta): l1 = _hook_line(meta).replace('，', '，<br>')   # 2026-12-26：封面主標＝完整結論句（逗號後換行，不再只剩前半）
        return [l1, ('受益股 ' + ' '.join(g[:3])) if g else ('受害股 ' + ' '.join(b[:3])) if b else '台股影響整理']
    t = meta.get('topic_zh') or meta.get('topic') or ''; t = _wcut(t, 26)
    return ['新趨勢', t]

def _tag(t):
    return re.sub(r'[^\w]', '', t)

def _group(names):
    """人工定稿的族群推論事件：名單是族群不是個股。"""
    return any(n.endswith(('供應鏈', '風險', '族群')) for n in names)

def _statement(meta):
    """平述版結論句：鉤子不是問句就用鉤子，否則取摘要第一句。"""
    hook = _hook_line(meta)
    if hook and '？' not in hook and '?' not in hook:
        return hook
    head = re.sub(r'(?:，|(?<!\d),|,(?!\d))(?:[^，,]|(?<=\d),(?=\d))*[？?]$', '', hook)   # 「…超過中國，台股誰受惠？」→ 取前面的陳述子句
    if head != hook and len(head) >= 8:
        return head
    return _sent(_body(meta).split('\n')[0], 60)

def ig_cover_title(meta, key):
    """IG 封面標題 ≤8 字：受惠／承壓短句，放不下就用標題裡的短子句；不在詞中間截斷。"""
    if kind_of(key) == 'trend':
        base = (meta.get('topic') or '').split('/')[-1]
        return base if 0 < len(base) <= 8 else '今天新趨勢'
    g, b = _stocks(meta['description'])
    cands = [f'{x}受惠' for x in g[:2]] + [f'{x}承壓' for x in b[:2]]
    cands += [c for c in re.split(r'[，。？！?!、：: ]', meta.get('event_title') or '') if 3 <= len(c) <= 8]
    return next((c for c in cands if len(c) <= 8), '今日台股焦點')

def ig_card(meta, key):
    """IG 版前 3 秒字卡：(結論大字, 數字, 單位)。"""
    if kind_of(key) == 'trend':
        return (meta.get('topic') or '').split('/')[-1][:24] or '今天的新趨勢', '4', '個維度拆解'
    g, b = _stocks(meta['description'])
    if not (g or b): return None   # 沒有個股／族群就不蓋字卡（避免「0 檔」）
    head = _statement(meta)
    unit = '類' if _group(g + b) else '檔'
    return (head, str(len(g)), f'{unit}受惠') if g else (head, str(len(b)), f'{unit}承壓')

def ig(meta, key):
    k = kind_of(key); link = meta['link']; body = _body(meta)
    AI = '【AI 揭露】文稿與旁白由 AI 生成，僅供資訊參考，非投資建議。'
    if k == 'morning':
        g, b = _stocks(meta['description'])
        first = _statement(meta)
        who = (f'在追{g[0]}的' if g else '在看台股的')
        send = f'📤 傳給{who}朋友'
        tags = ['台股'] + [_tag(x) for x in g[:2]] + ['台股分析', 'AI生成']
        unit = '類' if _group(g + b) else '檔'
        count = ' · '.join(f'{len(names)} {unit}{word}' for names, word in ((g, '受惠'), (b, '承壓')) if names) or '台股影響整理'
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']
        first = f'新趨勢｜{_wcut(topic, 70)}'
        send = '📤 傳給正在選工具的同事'
        tags = ['新趨勢', '科技趨勢', '趨勢解析', 'AI生成']
        count = '4 個維度拆解'
    tags = [t for t in dict.fromkeys(tags) if t][:5]
    if len(tags) < 3:
        tags += ['全球衝擊雷達', '投資筆記'][:3 - len(tags)]
    lm = landing('ig', k, topic_param(meta, key)); lmline = f'\n📊 免費 ETF 除息行事曆＋配息試算表（簡介連結／搜尋「全球衝擊雷達」）：{lm}' if lm else ''
    fw = _follow(meta)
    cap = f"{first[:125]}\n{send}\n\n{body}\n\n{fw + chr(10) * 2 if fw else ''}完整報告：{utm(link, 'ig', 'reel_caption', k)}（連結見粉專／簡介）{lmline}\n{AI}\n\n" + ' '.join('#' + t for t in tags)
    return dict(caption=cap[:2200], cover_text=[ig_cover_title(meta, key), count], hashtags=tags, card=ig_card(meta, key))

def threads(meta, key, yt_url=None):
    """主貼文（影音）：平述。提問另發一則（threads_question），彙整才比得出提問文倍率。"""
    k = kind_of(key); link = meta['link']
    if k == 'morning':
        g, b = _stocks(meta['description']); hook = _statement(meta)
        stocks = '｜'.join(x for x in (('受益 ' + '、'.join(g[:2])) if g else '', ('承壓 ' + '、'.join(b[:2])) if b else '') if x)
        line2 = stocks or None
        tag = '#台股'
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; hook = '新趨勢｜' + _wcut(topic, 60)
        line2 = _sent(_body(meta), 60)
        tag = '#新趨勢'
    hook = hook.replace('？', '。').replace('?', '.'); line2 = line2 and line2.replace('？', '。').replace('?', '.')
    lm = landing('threads', k, topic_param(meta, key))
    txt = '\n'.join(x for x in (hook, line2, _follow(meta) or None, '', utm(link, 'threads', 'post', k), ('📊 免費 ETF 除息行事曆＋試算表：' + lm) if lm else None, '※AI 生成，非投資建議', tag + ' #AI生成') if x is not None)
    return dict(text=txt[:500])

def threads_question(meta, key):
    """Threads 專用提問文：結論一句＋二選一問題＋台股角度（新趨勢不硬套台股）。不放連結。同一天各則用不同題型。"""
    m = re.match(r'(\d{4}-\d{2}-\d{2})(?:-e(\d))?', str(key))
    seq = (datetime.date.fromisoformat(m.group(1)).toordinal() + int(m.group(2) or 1)) if m else 0
    if kind_of(key) == 'morning':
        g, b = _stocks(meta['description'])
        pool = []
        if len(g) >= 2: pool.append(f'{g[0]}和{g[1]}，你比較看好哪一個？')
        if g and b: pool.append(f'{g[0]}受惠、{b[0]}承壓，你覺得哪一邊的影響比較大？')
        if b: pool.append(f'{b[0]}的壓力，你覺得市場反映完了，還是還沒？')
        pool.append('這波影響，你覺得是短期情緒，還是結構改變？')
        angle = '台股角度：' + '｜'.join(x for x in (('受惠 ' + '、'.join(g[:2])) if g else '', ('承壓 ' + '、'.join(b[:2])) if b else '') if x)
        angle = angle if g or b else None
        head, tag = _statement(meta), '#台股'
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']
        pool = ['這個東西，你會馬上試用，還是先觀望？', '你覺得它帶來的機會多，還是風險多？', '這類工具，你放心讓它自己做事，還是一定要有人盯著？']
        angle, head, tag = None, '新趨勢｜' + _wcut(topic, 60), '#新趨勢'
    head = head.replace('？', '。').replace('?', '.')
    txt = '\n'.join(x for x in (head, '', pool[seq % len(pool)], angle, '※AI 生成，非投資建議', tag + ' #AI生成') if x is not None)
    return dict(text=txt[:500])

def fb_caption(meta, key):
    """FB Reels 長說明（不放連結；連結放首則留言）。"""
    k = kind_of(key); body = _body(meta); hook = _hook_line(meta)
    head = (hook if hook and meta.get('hook_type') == 'impact' else meta['title'].replace(' #Shorts', ''))
    lines = [head, '', body]
    if k == 'morning':
        g, b = _stocks(meta['description'])
        lines += ['', '你怎麼看？歡迎留言分享你的觀點。']
    else:
        lines += ['', '四個維度：技術根因、應用場景、現實盲點、未來演進。完整拆解見首則留言。']
    if _follow(meta): lines += ['', _follow(meta)]
    lines += ['', '完整報告與 YouTube 版連結放在首則留言 👇', '【AI 揭露】文稿與旁白由 AI 生成。僅供資訊參考，非投資建議，投資請自行評估風險。',
              '#台股 #全球衝擊雷達 #Reels' if k == 'morning' else '#新趨勢 #全球衝擊雷達 #Reels']
    return '\n'.join(x for i, x in enumerate(lines) if x or (i and lines[i-1] != '' ))[:2200]

def fb_comment(meta, key, yt_url=None):
    """首則留言：完整報告（UTM）＋ YouTube 連結。"""
    k = kind_of(key); L = [f"完整報告：{utm(meta['link'], 'fb', 'first_comment', k)}"]
    if yt_url: L.append(f"▶ YouTube Shorts：{yt_url}")
    lm = landing('fb', k, topic_param(meta, key))
    if lm: L.append(f'📊 免費下載｜台股高股息 ETF 除息行事曆＋配息試算表：{lm}')
    L.append('※AI 生成，非投資建議。')
    return '\n'.join(L)

def exp(meta, key, slot=''):
    """實驗紀錄欄位（供週檢討）：標題型／鉤子型／風格／時段。"""
    k = kind_of(key); t = (meta.get('title') or '')
    return dict(key=str(key), kind=k, hook_type=meta.get('hook_type', 'question'), title_type=('impact+stocks' if meta.get('hook_type') == 'impact' else ('topic_cn' if k == 'trend' else 'event+stocks')),
                title_len=len(t), duration=(meta.get('spec') or {}).get('duration'), style=meta.get('style'), slot=slot)

if __name__ == '__main__':
    import sys, json, os
    base, key = sys.argv[1], sys.argv[2]; m = json.load(open(f'{base}/out/{key}/meta.json', encoding='utf-8'))
    for n, f in (('YouTube', lambda: yt(m, key)), ('IG Reels', lambda: ig(m, key)), ('Threads', lambda: threads(m, key))):
        r = f(); print(f'===== {n} =====')
        for kk, v in r.items(): print(f'[{kk}]', v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)); 
