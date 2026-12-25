"""三平台文案分版（規則式，不呼叫 LLM；晨報 kind=morning、新趨勢 kind=trend 共用）。
  yt(meta)      → title(搜尋詞前置，≤100，結尾 #Shorts)、description(首句含關鍵字)、tags
  ig(meta)      → caption(前 125 字內放關鍵字；中段內容；5–8 hashtag；AI 揭露)、cover_text(封面字兩行)
  threads(meta) → 短文案(<=500；1–2 hashtag；提問結尾)
輸入 meta = out/KEY/meta.json（含 title/description/link/tags/lines，趨勢另有 topic/source）。"""
import re, hashlib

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
def landing(ch, campaign):
    """免費名單磁鐵落地頁連結（各通路專屬路徑＋UTM）。落地頁未上線（HTTP≠200）就回空字串，呼叫端不放連結。"""
    if 'ok' not in _LIVE:
        try:
            import urllib.request; _LIVE['ok'] = urllib.request.urlopen(urllib.request.Request(LANDING, headers={'User-Agent': 'Mozilla/5.0'}), timeout=6).status == 200
        except Exception: _LIVE['ok'] = False
    return utm(f'{LANDING}go/{ch}/', ch, 'lead_magnet', campaign) if _LIVE['ok'] else ''

def yt(meta, key):
    """2026-12-26 一稿四包裝：YT＝搜尋型短標題（結論句＋台股受益股關鍵字，≤55 字）；說明首句含關鍵字；舊版長標題退場。"""
    k = kind_of(key); link = meta['link']
    if k == 'morning':
        g, b = _stocks(meta['description']); c = _chunk1(meta); hook = _hook_line(meta)
        et = (meta.get('event_title') or '').strip().split()[0] if (meta.get('event_title') or '').strip() else ''
        parts = []
        if et and 6 <= len(et) <= 14: parts.append(et)
        parts.append(hook if hook and meta.get('hook_type') == 'impact' else (('受益股 ' + ' '.join(g[:3])) if g else c))
        title = _fit(parts, '台股受益股 #Shorts', 60)
        first = f"{meta.get('event_title') or c}：台股受益股、受害股一次看。"
        tags = ['Shorts', '台股', '全球衝擊雷達', '台股分析', '受益股'] + g[:3] + b[:2] + [c[:20]]
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; c = _wcut(topic, 40)
        title = _fit([c], '新趨勢 #Shorts', 60)
        first = f'{topic}——是怎麼回事？新趨勢四維度解析：技術根因、應用場景、現實盲點、未來演進。'
        tags = ['Shorts', '新趨勢', '全球衝擊雷達', '科技趨勢', '趨勢解析'] + (['Hacker News'] if 'Hacker' in meta.get('source', '') else [])
    tags = [t[:30] for t in dict.fromkeys(tags)]
    while len(','.join(tags)) > 450: tags.pop()
    desc = first + '\n\n' + meta['description']
    lm = landing('yt', k)
    if lm: desc += f'\n\n📊 免費下載：台股高股息 ETF 除息行事曆＋配息試算表（0056／00878／00919／0050／00918）\n{lm}\n（歷史資料整理，非投資建議）'
    return dict(title=title, description=desc, tags=tags)

def _cover(meta, key):
    if kind_of(key) == 'morning':
        g, _ = _stocks(meta['description']); l1 = _clause((meta.get('lines') or [meta['title']])[0], 14)
        if meta.get('hook_type') == 'impact' and _hook_line(meta): l1 = _hook_line(meta).replace('，', '，<br>')   # 2026-12-26：封面主標＝完整結論句（逗號後換行，不再只剩前半）
        return [l1, ('受益股 ' + ' '.join(g[:3])) if g else '台股受益 受害一次看']
    t = meta.get('topic_zh') or meta.get('topic') or ''; t = _wcut(t, 26)
    return ['新趨勢', t]

def ig(meta, key):
    k = kind_of(key); link = meta['link']; body = _body(meta)
    AI = '【AI 揭露】文稿與旁白由 AI 生成，僅供資訊參考，非投資建議。'
    ai = AI
    if k == 'morning':
        g, b = _stocks(meta['description']); head = f"【台股】{_chunk1(meta)}" + (f"｜受益股 {' '.join(g[:3])}" if g else '')
        tags = ['台股', '台股分析', '受益股'] + g[:2] + ['投資筆記', '全球衝擊雷達']
        tags += ['AI生成']
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; head = f"【新趨勢】{_wcut(topic, 70)}｜四維度解析"
        tags = ['新趨勢', '科技趨勢', '科技新聞', '趨勢解析', '全球衝擊雷達', 'AI生成'] + (['HackerNews'] if 'Hacker' in meta.get('source', '') else [])
    tags = list(dict.fromkeys(tags))[:7]
    assert len(tags) >= 5
    hook = _hook_line(meta); cta = _pick(key, ['👉 轉給正在關注這幾檔的朋友', '📌 先存起來，下週回頭對照', '🔁 分享給會用到的人，一起追蹤'])
    head = (hook + '｜' if hook and meta.get('hook_type') == 'impact' else '') + head
    lm = landing('ig', k); lmline = f'\n📊 免費 ETF 除息行事曆＋配息試算表（簡介連結／搜尋「全球衝擊雷達」）：{lm}' if lm else ''
    cap = f"{head[:125]}\n\n{body}\n\n{cta}\n完整報告：{utm(link, 'ig', 'reel_caption', k)}（連結見粉專／簡介）{lmline}\n{ai}\n\n" + ' '.join('#' + t for t in tags) + ' #Reels'
    return dict(caption=cap[:2200], cover_text=_cover(meta, key), hashtags=tags)

def threads(meta, key, yt_url=None):
    k = kind_of(key); link = meta['link']
    if k == 'morning':
        g, b = _stocks(meta['description']); hook = _hook_line(meta) if meta.get('hook_type') == 'impact' else _clause((meta.get('lines') or [meta['title']])[0], 40)
        line2 = _sent(_body(meta).split('\n')[0], 60) if meta.get('hook_type') == 'impact' else '｜'.join(x for x in (('受益 ' + '、'.join(g[:2])) if g else '', ('承壓 ' + '、'.join(b[:2])) if b else '') if x)
        a1 = g[0] if g else '這幾檔'; b1 = b[0] if b else '承壓股'
        q = _pick(key, ['你覺得這題台廠最大的變數是什麼？', f'如果只能追一檔，你會看{a1}還是{b1}？', f'{b1}被點名承壓，你認為市場已經反映了嗎？',
                        f'{a1}受惠的邏輯你買單嗎？為什麼？', '這波變化，你覺得是短期情緒還是結構改變？', f'你手上有{a1}或{b1}嗎？你怎麼看接下來一週？',
                        '如果這則消息是錯的，最大的風險在哪？', '你認為下一個被點名的族群會是誰？'])
        tag = '#台股'
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; hook = '新趨勢｜' + _wcut(topic, 60)
        line2 = _sent(_body(meta), 60)
        q = _pick(key, ['如果是你，你會在意這件事嗎？', '你覺得這是進步，還是風險？', '你身邊有人遇過類似情況嗎？'])
        tag = '#新趨勢'
    lm = landing('threads', k)
    txt = '\n'.join(x for x in (hook, line2, '', q, utm(link, 'threads', 'post', k), ('📊 免費 ETF 除息行事曆＋試算表：' + lm) if lm else None, '※AI 生成，非投資建議', tag + ' #AI生成') if x is not None)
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
    lines += ['', '完整報告與 YouTube 版連結放在首則留言 👇', '【AI 揭露】文稿與旁白由 AI 生成。僅供資訊參考，非投資建議，投資請自行評估風險。',
              '#台股 #全球衝擊雷達 #Reels' if k == 'morning' else '#新趨勢 #全球衝擊雷達 #Reels']
    return '\n'.join(x for i, x in enumerate(lines) if x or (i and lines[i-1] != '' ))[:2200]

def fb_comment(meta, key, yt_url=None):
    """首則留言：完整報告（UTM）＋ YouTube 連結。"""
    k = kind_of(key); L = [f"完整報告：{utm(meta['link'], 'fb', 'first_comment', k)}"]
    if yt_url: L.append(f"▶ YouTube Shorts：{yt_url}")
    lm = landing('fb', k)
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
