# -*- coding: utf-8 -*-
"""新趨勢網頁（/trend/）。2026-12-20 新增。

資料來源：~/my_knowledge_vault/new_trend_analysis/<日期>/01_raw_*.txt（與 FB 發佈器同一份）。
由 build_static_site.build_static_site() 在 try/except 內呼叫；任何失敗只略過新趨勢頁，不影響晨報／深度版。
"""
import re
import glob
import json
import html as _html
import os
import sys
from pathlib import Path

# 禁用框架字眼守門與影片同一支（claude-a1 在 impact-radar-video/，hermes 與本檔同目錄）
sys.path += [os.path.dirname(os.path.abspath(__file__)), os.path.expanduser('~/work/impact-radar-video')]
import frame_words

BASE_URL = "https://impact-radar.mingeliu.workers.dev"
TREND_DIR = Path("/home/HERMES_USER/my_knowledge_vault/new_trend_analysis")
MIN_BYTES = 3000   # 網頁門檻（FB 發佈器另有 7000 的自己的門檻）
esc = lambda s: _html.escape(s or '', quote=True)

CSS = """
.tv2 .crumb{font-size:.85rem;color:#6b7280;margin:0 0 .6rem}
.tv2 .tag{display:inline-block;font-size:.75rem;padding:1px 9px;border-radius:99px;background:#ede9fe;color:#5b21b6;margin-right:.4rem}
.tv2 h1{font-size:1.5rem;line-height:1.45;margin:.5rem 0 .3rem}
.tv2 .card{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:1rem 1.1rem;margin:0 0 1rem}
.tv2 .card:hover{box-shadow:none}
.tv2 .tldr{border-left:5px solid #7c3aed}.tv2 .tldr .lbl{font-size:.8rem;font-weight:700;letter-spacing:.08em;color:#7c3aed;margin:0 0 .3rem}
.tv2 .tldr ul{margin:0;padding-left:1.15rem}.tv2 .tldr li{margin:.4rem 0;line-height:1.65}
.tv2 .card h2{font-size:1.1rem;margin:1.4rem 0 .6rem;padding:0;border:0;color:#111}
.tv2 .card p{margin:.55rem 0;line-height:1.85;color:#374151;overflow-wrap:anywhere}
.tv2 details{border-top:1px solid #eef0f3;margin-top:.6rem;padding-top:.5rem}.tv2 summary{cursor:pointer;color:#2563eb;font-size:.9rem}
.tv2 .links{display:flex;flex-wrap:wrap;gap:.5rem}.tv2 .links a{padding:.4rem .9rem;border-radius:8px;background:#eef2ff;color:#3730a3;font-size:.9rem}
.tv2 .list a.item{display:block;background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:.8rem 1rem;margin:0 0 .8rem;color:inherit}
.tv2 .list a.item:hover{border-color:#7c3aed;text-decoration:none}
.tv2 .list .d{font-size:.8rem;color:#6b7280}.tv2 .list .t{font-weight:700;margin:.1rem 0}.tv2 .list .s{font-size:.9rem;color:#4b5563;line-height:1.6}
"""

GATE_FROM = '2027-01-01'   # 這天起的文章剔除框架句並守門；更早的舊文內文不動
# 範本章名（分析 prompt 固定給的）不上版面：換成口語問句或不加；作者自訂的章名照用
_GENERIC = ((r'根因|核心痛點', ''), (r'應用場景|多維', '實際會用在哪裡？'),
            (r'現實盲點|對立面', '那問題出在哪裡？'), (r'未來演進|終極目標|演進目標', '接下來會怎麼走？'))


def subhead(name):
    for pat, q in _GENERIC:
        if re.search(pat, name):
            return q
    return '' if frame_words.hits(name) else name


def strip_frames(text):
    """剔除含框架字眼的句子（與影片 trendnarr.sents 同做法），保留換行。"""
    return ''.join(s for s in re.split(r'(?<=[。！？\n])', text) if not frame_words.hits(s))


def frame_hits(t):
    """文章上版面的文字裡殘留的框架字眼。"""
    return frame_words.hits(t['topic'], *[subhead(n) for _, n, _ in t['sections']],
                            *[p for _, _, ps in t['sections'] for p in ps])


def _clean(s):
    return re.sub(r'\*\*|^#+\s*', '', s, flags=re.M).strip()


def _first_sentence(t, limit=None):
    t = re.sub(r'\s+', ' ', (t or '').strip())
    m = re.search(r'^.*?[。！？]', t)
    s = m.group(0) if m else t
    if limit and len(s) > limit:
        s = s[:limit].rstrip('，、；： ') + '…'
    return s


def parse_trend(path):
    """回傳 dict(date, topic, source, url, sections=[(羅馬, 標題, [段落])], size) 或 None（不合格）。"""
    p = Path(path)
    try:
        raw = p.read_text(encoding='utf-8')
    except OSError:
        return None
    if p.stat().st_size < MIN_BYTES or "O2 無回應" in raw or "由系統直接撰寫" in raw:
        return None
    g = lambda k: (re.search(r'^# %s：(.*)$' % k, raw, re.M) or [None, ''])[1].strip()
    topic, source, url = g('主題'), g('來源'), g('URL')
    body = raw.split('# 分析時間', 1)[-1].split('\n', 1)[-1]
    parts = re.split(r'^\*{0,2}\[(I{1,3}|IV)\]\.?\s*(.*?)\*{0,2}\s*$', body, flags=re.M)
    secs = []
    old = re.fullmatch(r'\d{4}-\d\d-\d\d', p.parent.name) and p.parent.name < GATE_FROM
    keep = (lambda x: x) if old else (lambda x: strip_frames(x).strip())
    for i in range(1, len(parts) - 2, 3):
        paras = [y for y in (keep(_clean(x)) for x in re.split(r'\n\s*\n', parts[i + 2].strip())) if y]
        if paras:
            secs.append((parts[i], _clean(parts[i + 1]), paras))
    if len(secs) != 4 or not topic:
        return None
    date = p.parent.name
    return {'date': date, 'topic': topic, 'source': source, 'url': url, 'sections': secs, 'size': p.stat().st_size}


def summary_points(t, limit=70):
    """重點（各段首句）；FB 摘要與網頁共用。不帶章名。"""
    return [_first_sentence(paras[0], limit) for _, _, paras in t['sections']]


def _head(title, desc, canonical, extra_ld=''):
    return f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <link rel="canonical" href="{canonical}">
    <link rel="stylesheet" href="/assets/style.css">
    <style id="trend-v2">{CSS}</style>
    {extra_ld}
</head>"""


def _article_html(t, site_dir, prev_d, next_d):
    d = t['date']
    canonical = f"{BASE_URL}/trend/{d}.html"
    pts = summary_points(t, 90)
    desc = f"新趨勢分析：{t['topic']}。{pts[0]}"[:150]
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"新趨勢分析：{t['topic']}"[:110],
          "datePublished": d, "dateModified": d, "inLanguage": "zh-TW", "mainEntityOfPage": canonical,
          "author": {"@type": "Organization", "name": "全球衝擊雷達"},
          "publisher": {"@type": "Organization", "name": "全球衝擊雷達"}}
    ldb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "首頁", "item": BASE_URL + "/"},
        {"@type": "ListItem", "position": 2, "name": "新趨勢", "item": BASE_URL + "/trend/"},
        {"@type": "ListItem", "position": 3, "name": d, "item": canonical}]}
    lds = ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld, ldb))
    h = [_head(f"新趨勢分析：{t['topic']} - {d}", desc, canonical, lds), '<body>\n<div class="container tv2">']
    h.append(f'<div class="crumb"><a href="/">首頁</a> / <a href="/trend/">新趨勢</a> / {d}</div>')
    h.append(f'<span class="tag">新趨勢</span>' + (f'<span class="tag" style="background:#dbeafe;color:#1e40af">來源：{esc(t["source"])}</span>' if t['source'] else ''))
    h.append(f'<h1>{esc(t["topic"])}</h1>')
    h.append(f'<p class="meta">{d}' + (f' · <a href="{esc(t["url"])}" rel="nofollow noopener" target="_blank">原文連結</a>' if t['url'].startswith('http') else '') + '</p>')
    h.append('<div class="card tldr"><p class="lbl">重點</p><ul>' +
             ''.join(f'<li>{esc(s)}</li>' for s in pts) + '</ul></div>')
    h.append('<div class="card">')
    for _, name, paras in t['sections']:
        q = subhead(name)
        h.append((f'<h2>{esc(q)}</h2>' if q else '') + f'<p>{esc(paras[0])}</p>')
        if len(paras) > 1:
            h.append(f'<details><summary>展開其餘 {len(paras) - 1} 段</summary>' + ''.join(f'<p>{esc(p)}</p>' for p in paras[1:]) + '</details>')
    h.append('</div>')
    links = []
    if (Path(site_dir) / f"{d}.html").exists():
        links.append(f'<a href="/{d}.html">當日晨報</a>')
    if (Path(site_dir) / "deep" / f"{d}.html").exists():
        links.append(f'<a href="/deep/{d}.html">當日深度版</a>')
    links.append('<a href="/trend/">新趨勢列表</a>')
    if prev_d:
        links.append(f'<a href="/trend/{prev_d}.html">← 前一篇</a>')
    if next_d:
        links.append(f'<a href="/trend/{next_d}.html">後一篇 →</a>')
    h.append('<div class="card"><h2>延伸閱讀</h2><div class="links">' + ''.join(links) + '</div></div>')
    h.append('<div class="disclaimer"><strong>免責聲明</strong><br>本內容為技術與產業趨勢分析，僅供參考，不構成投資建議。</div>')
    h.append('<footer><p>資料來源：HackerNews 等公開資訊 · 內容由 AI 自動整理，可能有誤 · 僅供參考非投資建議</p><p><a href="/">返回首頁</a></p></footer>\n</div>\n</body>\n</html>')
    return '\n'.join(h)


def _index_html(items):
    canonical = f"{BASE_URL}/trend/"
    h = [_head("新趨勢分析列表 - 全球衝擊雷達", "每日一則 AI／科技新趨勢分析：發生了什麼、用在哪裡、有什麼問題、接下來怎麼走。", canonical),
         '<body>\n<div class="container tv2">',
         '<div class="crumb"><a href="/">首頁</a> / 新趨勢</div><h1>新趨勢分析</h1>',
         '<p class="meta">每日挑一則 AI／科技趨勢講清楚來龍去脈。與晨報（台股事件）、深度版（個股傳導）互補。</p><div class="list">']
    for t in items:
        s = summary_points(t, 80)[0]
        h.append(f'<a class="item" href="/trend/{t["date"]}.html"><div class="d">{t["date"]}</div><div class="t">{esc(t["topic"])}</div><div class="s">{esc(s)}</div></a>')
    h.append('</div><footer><p><a href="/">返回首頁</a></p></footer>\n</div>\n</body>\n</html>')
    return '\n'.join(h)


def collect(trend_dir=None):
    """所有合格的新趨勢（日期遞增）。同日多檔取最新修改者。"""
    trend_dir = Path(trend_dir or TREND_DIR)
    out = {}
    for d in sorted(p for p in trend_dir.iterdir() if p.is_dir() and re.fullmatch(r'\d{4}-\d\d-\d\d', p.name)):
        files = sorted(glob.glob(str(d / '01_raw_*.txt')), key=lambda f: Path(f).stat().st_mtime)
        for f in reversed(files):
            t = parse_trend(f)
            if t and d.name >= GATE_FROM and frame_hits(t):
                print(f"   [守門] {d.name} 含禁用框架字眼 {frame_hits(t)}，不出頁：{Path(f).name}")
                continue
            if t:
                out[d.name] = t
                break
    return [out[k] for k in sorted(out)]


def build_trend_pages(site_dir, trend_dir=None):
    """寫入 site_dir/trend/*.html；回傳日期清單。呼叫端需 try/except。"""
    items = collect(trend_dir)
    if not items:
        return []
    tdir = Path(site_dir) / 'trend'
    tdir.mkdir(parents=True, exist_ok=True)
    dates = [t['date'] for t in items]
    for i, t in enumerate(items):
        (tdir / f"{t['date']}.html").write_text(
            _article_html(t, site_dir, dates[i - 1] if i > 0 else None, dates[i + 1] if i + 1 < len(dates) else None), encoding='utf-8')
    (tdir / 'index.html').write_text(_index_html(list(reversed(items))), encoding='utf-8')
    return dates
