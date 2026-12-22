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

def yt(meta, key):
    k = kind_of(key); link = meta['link']
    if k == 'morning':
        g, b = _stocks(meta['description']); c = _chunk1(meta)
        parts = [c]
        if g: parts.append('受益股 ' + ' '.join(g[:3]))
        if b: parts.append('受害股 ' + ' '.join(b[:2]))
        title = _fit(parts, '台股 #Shorts')
        first = f"{meta.get('event_title') or c}：台股受益股、受害股一次看。"
        tags = ['Shorts', '台股', '全球衝擊雷達', '台股分析'] + g[:3] + b[:2] + [c[:20]]
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; c = _wcut(topic, 66)
        title = _fit([c], '新趨勢四維度解析 #Shorts')
        first = f'{topic}——是怎麼回事？新趨勢四維度解析：技術根因、應用場景、現實盲點、未來演進。'
        tags = ['Shorts', '新趨勢', '全球衝擊雷達', '科技趨勢', '趨勢解析'] + (['Hacker News'] if 'Hacker' in meta.get('source', '') else [])
    tags = [t[:30] for t in dict.fromkeys(tags)]
    while len(','.join(tags)) > 450: tags.pop()
    desc = first + '\n\n' + meta['description']
    return dict(title=title, description=desc, tags=tags)

def _cover(meta, key):
    if kind_of(key) == 'morning':
        g, _ = _stocks(meta['description']); l1 = _clause((meta.get('lines') or [meta['title']])[0], 14)
        return [l1, ('受益股 ' + ' '.join(g[:3])) if g else '台股受益 受害一次看']
    t = meta.get('topic_zh') or meta.get('topic') or ''; t = _wcut(t, 26)
    return ['新趨勢', t]

def ig(meta, key):
    k = kind_of(key); link = meta['link']; body = _body(meta)
    ai = '【AI 揭露】文稿與旁白由 AI 生成，僅供資訊參考，非投資建議。'
    if k == 'morning':
        g, b = _stocks(meta['description']); head = f"【台股】{_chunk1(meta)}" + (f"｜受益股 {' '.join(g[:3])}" if g else '')
        tags = ['台股', '台股分析', '受益股'] + g[:2] + ['投資筆記', '全球衝擊雷達']
        tags += ['AI生成']
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; head = f"【新趨勢】{_wcut(topic, 70)}｜四維度解析"
        tags = ['新趨勢', '科技趨勢', '科技新聞', '趨勢解析', '全球衝擊雷達', 'AI生成'] + (['HackerNews'] if 'Hacker' in meta.get('source', '') else [])
    tags = list(dict.fromkeys(tags))[:7]
    assert len(tags) >= 5
    cap = f"{head[:125]}\n\n{body}\n\n完整報告：{link}（連結見粉專／簡介）\n{ai}\n\n" + ' '.join('#' + t for t in tags) + ' #Reels'
    return dict(caption=cap[:2200], cover_text=_cover(meta, key), hashtags=tags)

def threads(meta, key, yt_url=None):
    k = kind_of(key); link = meta['link']
    if k == 'morning':
        g, b = _stocks(meta['description']); hook = _clause((meta.get('lines') or [meta['title']])[0], 40)
        line2 = '｜'.join(x for x in (('受益 ' + '、'.join(g[:2])) if g else '', ('承壓 ' + '、'.join(b[:2])) if b else '') if x)
        q = _pick(key, ['你覺得這題台廠最大的變數是什麼？', '你怎麼看這波供應鏈的變化？', '你認為市場已經反映了嗎？'])
        tag = '#台股'
    else:
        topic = meta.get('topic_zh') or meta.get('topic') or meta['title']; hook = '新趨勢｜' + _wcut(topic, 60)
        line2 = _sent(_body(meta), 60)
        q = _pick(key, ['如果是你，你會在意這件事嗎？', '你覺得這是進步，還是風險？', '你身邊有人遇過類似情況嗎？'])
        tag = '#新趨勢'
    txt = '\n'.join(x for x in (hook, line2, '', q, link, tag + ' #AI生成') if x is not None)
    return dict(text=txt[:500])

if __name__ == '__main__':
    import sys, json, os
    base, key = sys.argv[1], sys.argv[2]; m = json.load(open(f'{base}/out/{key}/meta.json', encoding='utf-8'))
    for n, f in (('YouTube', lambda: yt(m, key)), ('IG Reels', lambda: ig(m, key)), ('Threads', lambda: threads(m, key))):
        r = f(); print(f'===== {n} =====')
        for kk, v in r.items(): print(f'[{kk}]', v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)); 
