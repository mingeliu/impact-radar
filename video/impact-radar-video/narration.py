#!/usr/bin/env python3 -I
"""由 04_final.txt 第一則事件組旁白（一行一句）與影片 meta。
用法: narration.py 04_final.txt DATE OUT_DIR   → OUT_DIR/lines.txt、OUT_DIR/meta.json
旁白=鉤子+摘要前2句+受益股名+受害股名+影響時序3句+免責；只唸股名不唸代碼/股價。"""
import sys, re, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://impact-radar.mingeliu.workers.dev'
DISCLAIMER = '以上僅供資訊參考，不構成投資建議。'
HORIZON = [(r'^短', '短期一週內，'), (r'^中', '一到三個月，'), (r'^長', '三個月以上，')]

def rules():
    return json.load(open(os.path.join(HERE, 'voice_rules.json'), encoding='utf-8'))

def sanitize(t, level=1):
    """level1=查表+通則；level2=再剔除 BlueMagpie 可能不支援的字元。"""
    r = rules()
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
    return out

def relabel_single(block):
    """把第 n 則事件改標成 I.，讓既有 parse/opusvideo/hfvideo（只讀 I. 區塊）不用改。"""
    return re.sub(r'^[IVX]+\.\s', 'I. ', block.strip(), count=1) + '\n'

def names(block):
    out = []
    for l in block.splitlines():
        m = re.match(r'[•·\-\*]\s*([^\s\d（(]+)', l.strip())
        if m: out.append(m.group(1))
    return out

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
    sents = [s + '。' for s in re.split(r'。', summ) if s.strip()][:2]
    return dict(title=title, hook=hook, summary=summ, summary_sents=sents, benefit=ben, harm=harm, horizons=hz)

def build(text):
    p = parse(text)
    if not p['hook'] or not p['summary_sents'] or not p['benefit'] or not p['harm'] or len(p['horizons']) < 3:
        raise ValueError(f"事件欄位不完整: hook={bool(p['hook'])} sum={len(p['summary_sents'])} ben={len(p['benefit'])} harm={len(p['harm'])} hz={len(p['horizons'])}")
    lines = [p['hook'].rstrip('。') + '？' if not p['hook'].endswith(('？', '。')) else p['hook']] + p['summary_sents'] \
        + ['受益股：' + '、'.join(p['benefit']) + '。', '受害股：' + '、'.join(p['harm']) + '。'] + p['horizons'] + [DISCLAIMER]
    return p, [sanitize(l) for l in lines]

def meta(p, date, lines):
    hook = p['hook'].rstrip('。')
    title = f"{hook} #Shorts"
    if len(title) > 100: title = f"{hook[:100-len(' #Shorts')-1]}… #Shorts"
    link = f'{SITE}/{date}'
    desc = (f"{p['summary']}\n\n受益股：{'、'.join(p['benefit'])}\n受害股：{'、'.join(p['harm'])}\n\n完整報告：{link}\n\n"
            "【AI 揭露】本影片文稿由 AI 彙整新聞後生成，旁白為 AI 合成語音（BlueMagpie TTS），畫面為程式自動合成。\n"
            "【免責聲明】內容僅供資訊參考，不構成投資建議，投資請自行評估風險。\n\n#Shorts #台股 #全球衝擊雷達")
    return dict(date=date, event_title=p['title'], title=title, description=desc, link=link, tags=['Shorts', '台股', '全球衝擊雷達'], lines=lines)

if __name__ == '__main__':
    src, date, out = sys.argv[1:4]
    p, lines = build(open(src, encoding='utf-8').read())
    os.makedirs(out, exist_ok=True)
    open(f'{out}/lines.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(meta(p, date, lines), open(f'{out}/meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n'.join(lines))
