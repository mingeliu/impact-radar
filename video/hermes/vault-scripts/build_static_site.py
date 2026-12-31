#!/usr/bin/env python3
"""
將 pipeline 產出轉為靜態站部署到 Cloudflare Pages
輸出結構：
  site/
    index.html          # 首頁：最新日期 + 連結列表
    YYYY-MM-DD.html     # 每日詳細報告
    tag/xxx.html        # 標籤聚合頁
    stock/xxxx.html     # 個股聚合頁
    sitemap.xml         # SEO 網站地圖
    robots.txt          # 爬蟲規則
    assets/
      style.css
      fb_main.png       # 當日圖片
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os
import re
import shutil
import sys
import json
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from urllib.parse import quote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_guards import has_english_residue


SITE_DIR = Path("/home/HERMES_USER/my_knowledge_vault/global_impact_radar/site")
CONTENT_DIR = Path("/home/HERMES_USER/my_knowledge_vault/global_impact_radar")
RADAR_DIR = CONTENT_DIR  # 同目錄下有 2026-08-23/ 等日期資料夾

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { 
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans TC", sans-serif; 
    line-height: 1.8; 
    color: #1a1a1a; 
    background: #fafafa; 
}
.container { max-width: 800px; margin: 0 auto; padding: 2rem 1rem; }

/* ===== Header ===== */
header { border-bottom: 1px solid #e0e0e0; padding-bottom: 1.5rem; margin-bottom: 2rem; }
h1 { font-size: 2rem; font-weight: 700; color: #111; }
h2 { font-size: 1.4rem; font-weight: 600; color: #222; margin-top: 2.5rem; margin-bottom: 1rem; padding-bottom: 0.5rem; border-bottom: 2px solid #e5e5e5; }
h3 { font-size: 1.15rem; font-weight: 600; color: #333; margin-top: 1.5rem; }
.subtitle { color: #666; margin-top: 0.5rem; font-size: 1.1rem; }
.meta { color: #888; font-size: 0.9rem; margin-top: 0.3rem; }
a { color: #2563eb; text-decoration: none; }
a:hover { text-decoration: underline; }

/* ===== Content Cards ===== */
.card { background: white; border: 1px solid #e5e5e5; border-radius: 12px; padding: 1.5rem; margin-bottom: 1.5rem; }
.card:hover { box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
.stock-table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.stock-table th, .stock-table td { text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid #e5e5e5; vertical-align: top; }
.stock-table th { color: #666; font-weight: 600; font-size: 0.85rem; }
.stock-table td.code { font-family: monospace; white-space: nowrap; }
.stock-table td.name { white-space: nowrap; font-weight: 600; }
@media (max-width: 640px) {
  .stock-table { display: block; overflow-x: auto; -webkit-overflow-scrolling: touch; }
  .stock-table td.name { white-space: normal; min-width: 5rem; }
  .tag-link { padding: 0.55rem 1rem; }
}
h3.sec { margin-top: 1.4rem; }
.timeline-list { margin: 0.6rem 0 0 1.2rem; line-height: 1.8; }
.source { color: #888; font-size: 0.85rem; margin-top: 1rem; }
img.hero { width: 100%; height: auto; border-radius: 10px; margin: 1rem 0; }
.stock-line { font-family: monospace; background: #f5f5f5; padding: 0.3rem 0.6rem; border-radius: 6px; display: inline-block; margin: 0.3rem; font-size: 0.9rem; }
.benefit { border-left: 4px solid #16a34a; background: #f0fdf4; }
.harm { border-left: 4px solid #dc2626; background: #fef2f2; }

/* ===== Callout Boxes (Vocus style) ===== */
.callout { 
    border-left: 4px solid; 
    padding: 1rem 1.5rem; 
    margin: 1.5rem 0; 
    border-radius: 0 10px 10px 0; 
    background: #fafafa;
}
.callout-core { border-color: #f59e0b; background: #fffbeb; }
.callout-timeline { border-color: #16a34a; background: #f0fdf4; }
.callout-note { border-color: #3b82f6; background: #eff6ff; }
.callout-title { font-weight: 700; margin-bottom: 0.5rem; color: #111; }
.callout-content { color: #374151; line-height: 1.7; }

/* ===== Images (Vocus centered with caption) ===== */
.figure { text-align: center; margin: 2rem 0; }
.figure img { 
    max-width: 100%; 
    height: auto; 
    border-radius: 12px; 
    box-shadow: 0 4px 24px rgba(0,0,0,0.1);
}
.figure-caption { 
    margin-top: 0.75rem; 
    font-size: 0.85rem; 
    color: #6b7280; 
    font-style: italic; 
}

/* ===== Code Blocks (Syntax highlighting ready) ===== */
pre { 
    background: #1e1e1e; 
    color: #d4d4d4; 
    padding: 1.5rem; 
    border-radius: 10px; 
    overflow-x: auto; 
    margin: 1.5rem 0; 
    font-size: 0.9rem; 
    line-height: 1.6;
}
code { 
    font-family: "JetBrains Mono", "Fira Code", "SF Mono", Menlo, monospace; 
    background: #f1f1f1; 
    padding: 0.2rem 0.4rem; 
    border-radius: 4px; 
    font-size: 0.9em; 
}
pre code { background: none; padding: 0; font-size: inherit; }

/* ===== Tab Navigation ===== */
.tab-nav { display: flex; gap: 0; margin: 1.5rem 0 1rem; border-bottom: 2px solid #e5e5e5; }
.tab-btn { flex: 1; padding: 0.75rem 1rem; background: transparent; border: none; border-bottom: 3px solid transparent; font-size: 1rem; font-weight: 600; color: #666; cursor: pointer; transition: all 0.2s; }
.tab-btn:hover { color: #2563eb; background: #f8fafc; }
.tab-btn.active { color: #2563eb; border-bottom-color: #2563eb; }
.tab-panel { display: none; }
.tab-panel.active { display: block; animation: fadeIn 0.2s ease; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }

/* ===== Lists & Links ===== */
.date-link { display: block; padding: 1rem; background: white; border: 1px solid #e5e5e5; border-radius: 10px; margin-bottom: 0.8rem; transition: all 0.2s; }
.date-link:hover { border-color: #2563eb; transform: translateX(4px); box-shadow: 0 4px 12px rgba(37,99,235,0.1); }
.date-link .date { font-weight: 600; color: #111; }
.date-link .summary { color: #666; font-size: 0.9rem; margin-top: 0.3rem; }

/* ===== Tag Cloud ===== */
.tag-cloud { display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 1rem 0; }
.tag-link { display: inline-block; padding: 0.4rem 1rem; background: #eef2ff; color: #3730a3; border-radius: 999px; font-size: 0.85rem; border: 1px solid #c7d2fe; transition: all 0.2s; }
.tag-link:hover { background: #3730a3; color: white; border-color: #3730a3; }

/* ===== Related Grid ===== */
.related-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem; margin: 1.5rem 0; }
.related-card { background: white; border: 1px solid #e5e5e5; border-radius: 10px; padding: 1rem; transition: all 0.2s; }
.related-card:hover { border-color: #2563eb; box-shadow: 0 4px 16px rgba(37,99,235,0.1); transform: translateY(-2px); }
.related-card h4 { font-size: 0.95rem; margin-bottom: 0.5rem; }
.related-card .date { color: #888; font-size: 0.8rem; }

/* ===== Site Nav ===== */
.site-nav { display: flex; gap: 1.25rem; font-size: 0.95rem; font-weight: 600; margin-bottom: 1.5rem; }
.site-nav a { padding: 0.4rem 0; }
.source { overflow-wrap: anywhere; }

/* ===== Deep report ===== */
.deep h1 { margin-top: 1rem; }
.deep .meta { margin-bottom: 2rem; }
.deep .section { margin-bottom: 2rem; overflow-wrap: anywhere; }
.back-link { display: inline-block; }
.toc { background: white; border: 1px solid #e5e5e5; border-radius: 12px; padding: 1rem 1.5rem; margin-bottom: 2rem; font-size: 0.9rem; }
.toc h3 { margin: 0 0 0.5rem; }
.toc ul { padding-left: 1.2rem; }
.toc .toc-event { font-weight: 600; margin-top: 0.5rem; }
.toc .toc-section { margin-left: 1rem; font-size: 0.85rem; font-weight: 400; }
.stock-ref { background: #eef2ff; padding: 2px 6px; border-radius: 4px; font-family: monospace; }
.tags-section { margin-top: 3rem; padding-top: 2rem; border-top: 1px solid #e5e5e5; }
.disclaimer { margin-top: 3rem; padding: 1rem; background: #fffbeb; border-radius: 10px; font-size: 0.85rem; color: #92400e; }

/* ===== Breadcrumb ===== */
.breadcrumb { font-size: 0.85rem; color: #888; margin-bottom: 1.5rem; }
.breadcrumb a { color: #666; }
.breadcrumb a:hover { color: #2563eb; }

/* ===== Footer ===== */
footer { text-align: center; color: #999; font-size: 0.85rem; padding: 2rem; border-top: 1px solid #e5e5e5; margin-top: 3rem; }
hr { border: none; border-top: 1px solid #e5e5e5; margin: 2.5rem 0; }

/* ===== Monetization / 變現樣式 ===== */
.broker-cta { background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%); border: 1px solid #fcd34d; border-radius: 12px; padding: 1.5rem; margin: 1.5rem 0; text-align: center; }
.broker-badge { display: inline-block; background: #f59e0b; color: white; font-size: 0.75rem; font-weight: 600; padding: 0.2rem 0.6rem; border-radius: 999px; margin-bottom: 0.8rem; }
.broker-cta h4 { margin: 0.5rem 0; color: #92400e; font-size: 1.1rem; }
.broker-btn { display: inline-block; background: #16a34a; color: white; font-weight: 600; padding: 0.8rem 1.5rem; border-radius: 8px; margin: 0.5rem 0; transition: background 0.2s; }
.broker-btn:hover { background: #15803d; text-decoration: none; }
.broker-disclaimer { font-size: 0.75rem; color: #92400e; margin-top: 0.5rem; }
.broker-futu .broker-badge { background: #0ea5e9; }
.broker-firstrade .broker-badge { background: #dc2626; }
.broker-yuanta .broker-badge { background: #7c3aed; }

.subscription-gate { background: #fef2f2; border: 2px solid #fecaca; border-radius: 12px; padding: 2rem; margin: 2rem 0; text-align: center; }
.gate-icon { font-size: 3rem; margin-bottom: 1rem; }
.subscription-gate h4 { color: #991b1b; margin-bottom: 1rem; font-size: 1.2rem; }
.subscription-gate p { color: #7f1d1d; margin-bottom: 1.5rem; }
.gate-preview { background: white; border: 1px solid #fecaca; border-radius: 8px; padding: 1.5rem; margin: 1.5rem 0; text-align: left; }
.gate-preview h5 { color: #991b1b; margin-bottom: 0.8rem; }
.gate-preview ul { list-style: none; padding: 0; }
.gate-preview li { padding: 0.4rem 0; border-bottom: 1px solid #fecaca; color: #7f1d1d; }
.gate-preview li:last-child { border-bottom: none; }
.gate-btn { display: inline-block; background: #dc2626; color: white; font-weight: 700; padding: 1rem 2rem; border-radius: 8px; font-size: 1.1rem; margin: 1rem 0; transition: background 0.2s; }
.gate-btn:hover { background: #b91c1c; text-decoration: none; }
.gate-note { font-size: 0.8rem; color: #991b1b; margin-top: 0.5rem; }

.ad-slot { background: #f9fafb; border: 2px dashed #d1d5db; border-radius: 10px; padding: 2rem; margin: 2rem 0; text-align: center; min-height: 100px; }
.ad-slot.ad-in-article { min-height: 80px; padding: 1.5rem; }
.ad-placeholder { color: #9ca3af; font-size: 0.9rem; }
.ad-slot.filled { border-style: solid; border-color: #e5e7eb; background: white; }
"""


def _title_ok(title: str, event: dict) -> bool:
    """標題需以中文為主，且與內容有交集（中文雙字詞或 ≥4 字英文詞），否則視為機翻錯置。"""
    import re
    zh = "".join(re.findall(r"[一-鿿]", title or ""))
    if len(re.findall(r"[A-Za-z]", title or "")) > len(zh) or len(zh) < 4:
        return False
    body = (event.get("summary", "") + event.get("core_impact", ""))
    body_zh = "".join(re.findall(r"[一-鿿]", body))
    grams = {zh[i:i + 2] for i in range(len(zh) - 1)}
    if any(g in body_zh for g in grams):
        return True
    return any(w.lower() in body.lower() for w in re.findall(r"[A-Za-z]{4,}", title))


def derive_title(event: dict, max_len: int = 30) -> str:
    """從摘要推導一句話標題：取前幾個子句，整個子句為單位、不在字中間截斷、不加刪節號。"""
    import re
    summary = (event.get("summary", "") or "").strip()
    clauses = [c.strip() for c in re.split(r"[，。；]", summary) if c.strip()]
    if not clauses:
        return "全球重大事件衝擊台股"
    title = clauses[0]
    for c in clauses[1:]:
        if len(title) >= 12 or len(title) + 1 + len(c) > max_len:
            break
        title = title + "，" + c
    return title


def parse_report(text: str, date_str: str) -> dict:
    """解析 04_final.txt 內容，回傳結構化資料
    
    支援兩種格式：
    1. 標準多行格式（原始 2026-05-xx）：標題、摘要、受益股、受害股、核心影響、影響時序各佔獨立行
    2. 單行格式（目前 AI 輸出）：全擠一行，用中文標記分隔區塊
    """
    import re
    events = []
    current_event = None

    # 先按 --- 分割事件（標準格式），或按羅馬數字分割（單行格式）
    # 檢測格式
    has_delimiter = '---' in text
    
    if has_delimiter:
        # 標準多行格式
        event_blocks = [b.strip() for b in text.split('---') if b.strip()]
    else:
        # 單行格式：按羅馬數字 I. II. III. 分割
        roman_pattern = r'(^|\n)([IVX]+)\.\s+'
        matches = list(re.finditer(roman_pattern, text))
        if len(matches) >= 2:
            event_blocks = []
            for i, m in enumerate(matches):
                start = m.start()
                end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
                block = text[start:end].strip()
                if block:
                    event_blocks.append(block)
        else:
            event_blocks = [text.strip()]

    for block in event_blocks:
        # 解析單個事件區塊
        lines = [l.strip() for l in block.split('\n') if l.strip()]
        if not lines:
            continue
            
        # 第一行應該是標題，但可能包含整個事件內容（單行格式）
        # 先嘗試匹配標準標題格式
        m = re.match(r'^([IVX]+)\.\s+(.+)$', lines[0])
        if not m:
            continue
            
        full_title_line = m.group(2)
        
        # 檢查標題行是否包含「摘要：」等標記（單行格式特徵）
        # 如果有，將標題和內容分離
        summary_marker_match = re.search(r'\s+(摘要：|概要：)', full_title_line)
        if summary_marker_match:
            # 單行格式：標題到「摘要：」之前，其餘為內容
            actual_title = full_title_line[:summary_marker_match.start()].strip()
            block_text = full_title_line[summary_marker_match.start():].strip()
            # 加上剩餘行（如果有）
            if len(lines) > 1:
                block_text += ' ' + ' '.join(lines[1:])
        else:
            # 多行格式：第一行是標題，其餘是內容
            actual_title = full_title_line
            block_text = '\n'.join(lines[1:]) if len(lines) > 1 else ''
        
        current_event = {
            'number': m.group(1),
            'title': actual_title,
            'raw_title': actual_title,  # 守門改寫前的原標題（深度版舊頁對應用）
            'summary': '',
            'benefits': [],
            'harms': [],
            'core_impact': '',
            'timeline': []
        }
        
        # 根據格式解析
        if not block_text or '\n' not in block_text or len(block_text) > 500:
            # 單行格式解析
            parse_single_line_format(current_event, block_text)
        else:
            # 多行格式解析
            parse_multi_line_format(current_event, lines[1:])
        drop_cross_listed(current_event)
        
        # 2026-12-10：FB鉤子只給 FB 主文，不進網頁摘要（解析後才移除，避免改變下方 500 字分支）
        current_event['summary'] = re.sub(r'FB鉤子：[^\n]*?(?:\s*摘要：|\n|$)', '', current_event['summary']).strip()

        events.append(current_event)

    # 品質守門（2026-12-08）：同事件去重＋未翻譯標題修正
    def _zh(t): return "".join(re.findall(r"[一-鿿]", t or ""))
    deduped = []
    for e in events:
        def _grams(t):
            z=_zh(t); return set(z[i:i+2] for i in range(len(z)-1))
        g=_grams(e.get('summary',''))
        if g and any(len(g & _grams(x.get('summary',''))) / max(1,len(g | _grams(x.get('summary','')))) > 0.15 for x in deduped):
            continue
        title = e.get('title','')
        bad = not _title_ok(title, e)
        if bad or (e.get('summary') and has_english_residue(title)):
            better = derive_title(e)
            if bad or not has_english_residue(better):
                e['title'] = better
        deduped.append(e)
    events = deduped
    return {
        'date': date_str,
        'events': events
    }


def parse_single_line_format(event: dict, text: str):
    """解析單行格式：用中文標記切分"""
    import re
    
    # 移除開頭的「摘要：」標記（如果有）
    text = re.sub(r'^(摘要：|概要：)', '', text)
    
    # 用標記切分：受益股： 受害股： 核心影響： 影響時序：
    # 先找摘要（從開頭到第一個標記）
    markers = ['受益股：', '受益股:', '受害股：', '受害股:', '核心影響：', '核心影响：', '影響時序：', '影响时序：']
    
    # 找第一個標記的位置
    first_pos = len(text)
    first_marker = None
    for marker in markers:
        pos = text.find(marker)
        if pos != -1 and pos < first_pos:
            first_pos = pos
            first_marker = marker
    
    if first_pos > 0:
        event['summary'] = text[:first_pos].strip()
    
    # 提取受益股區塊
    benefits_text = extract_section(text, '受益股', ['受害股', '核心影響', '核心影响', '影響時序', '影响时序'])
    if benefits_text:
        parse_stocks(benefits_text, event['benefits'])
    
    # 提取受害股區塊
    harms_text = extract_section(text, '受害股', ['核心影響', '核心影响', '影響時序', '影响时序'])
    if harms_text:
        parse_stocks(harms_text, event['harms'])
    
    # 提取核心影響
    core_text = extract_section(text, '核心影響', ['影響時序', '影响时序'])
    if not core_text:
        core_text = extract_section(text, '核心影响', ['影響時序', '影响时序'])
    if core_text:
        event['core_impact'] = core_text.strip()
    
    # 提取影響時序
    timeline_text = extract_section(text, '影響時序', [])
    if not timeline_text:
        timeline_text = extract_section(text, '影响时序', [])
    if timeline_text:
        parse_timeline(timeline_text, event['timeline'])


def parse_multi_line_format(event: dict, lines: list):
    """解析多行格式（原始邏輯）"""
    current_section = None
    for line in lines:
        if not line:
            continue
        if line.startswith('受益股：') or line.startswith('受益股:'):
            current_section = 'benefits'
            continue
        if line.startswith('受害股：') or line.startswith('受害股:'):
            current_section = 'harms'
            continue
        if line.startswith('核心影響：') or line.startswith('核心影响：'):
            event['core_impact'] = line[5:].strip()
            current_section = None
            continue
        if line.startswith('影響時序：') or line.startswith('影响时序：'):
            current_section = 'timeline'
            continue
        
        m = re.match(r'^(短|中|長)[\\(（](.+)[\\)）][：:](.+)$', line)
        if m:
            event['timeline'].append({
                'period': m.group(1),
                'range': m.group(2),
                'desc': m.group(3)
            })
            continue
        
        if line.startswith('摘要：') or line.startswith('概要：'):
            current_section = 'summary'
            event['summary'] = line[3:].strip()
            continue
        
        if current_section == 'summary' and line.strip():
            event['summary'] += ' ' + line.strip()
            continue
        
        # 股票行
        stock = parse_stock_line(line)
        if stock and current_section in ('benefits', 'harms'):
            if current_section == 'benefits':
                event['benefits'].append(stock)
            else:
                event['harms'].append(stock)


def _section_pattern(marker: str) -> str:
    """段落標題＝「標記：」或整行只有標記。冒號不可省：2026-12-30 鉤子「受益受害股一次看」被當成受害股段落起點，受害表混入整份受益名單。"""
    note = r'(?:[（(][^（）()\n]*[）)])?'   # 舊格式「受益股（正面）：」
    return rf'(?m)(?:{marker}{note}[ \t]*[：:]|^[ \t]*{marker}{note}[ \t]*$)'


def drop_cross_listed(event: dict):
    """同一事件內同一代號不得同時在受益與受害（解析後的最後一道；文字層另有 dedup_cross_listed，取捨規則相同）。"""
    ben, harm = event.get('benefits', []), event.get('harms', [])
    for code in sorted({s['code'] for s in ben} & {s['code'] for s in harm}):
        drop_harm = any(s['code'] != code for s in harm) or not any(s['code'] != code for s in ben)
        side = harm if drop_harm else ben
        side[:] = [s for s in side if s['code'] != code]
        print(f"⚠️ 代號 {code} 同時列受益與受害，已移除{'受害' if drop_harm else '受益'}側：{event.get('title', '')[:30]}")


def extract_section(text: str, start_marker: str, end_markers: list) -> str:
    """從文本中提取某個標記之後、下一個標記之前的內容"""
    import re
    # 找開始標記（支援全形/半形冒號）
    start_pattern = _section_pattern(start_marker)
    start_match = re.search(start_pattern, text)
    if not start_match:
        return ''
    
    start_pos = start_match.end()
    
    # 找結束標記
    end_pos = len(text)
    for end_marker in end_markers:
        end_pattern = _section_pattern(end_marker)
        end_match = re.search(end_pattern, text[start_pos:])
        if end_match:
            end_pos = min(end_pos, start_pos + end_match.start())
    
    return text[start_pos:end_pos].strip()


def parse_stocks(text: str, stock_list: list):
    """解析股票清單文字"""
    import re
    # 格式：• 台積電 2330 (現價 NT 2360)：理由
    # 或：台積電 2330：理由
    # 關鍵：用「•」或數字編號分隔每檔股票
    # 先按 bullet point 分割（不要包含括號）
    # 2026-12-08 修正：原本以任何 '-' 切分，「亞獅康-KY」被切成「KY」、「倚天酷碁-創」被丟棄
    entries = re.split(r'\s*•\s*|\s+[-*]\s+|\n\s*[-*]\s*', text)
    for entry in entries:
        entry = entry.strip()
        if not entry:
            continue
        # 也處理數字編號格式：1. 台積電 2330：理由
        entry = re.sub(r'^(?:[-*]\s+|\d+\.\s*)', '', entry)   # 段落第一行的「- 」前面沒有換行，上面切不掉
        # 每個 entry 格式：名稱 代號 (現價...)：理由
        m = re.match(r'([\u4e00-\u9fa5A-Za-z0-9\-－]{2,14})\s+(\d{4,5})\s*(?:\(現價\s*NT\s*[:$]?\s*([\d\.]+)\))?\s*[:：]\s*(.+)', entry)
        if m:
            stock_list.append({
                'name': m.group(1).strip(),
                'code': m.group(2),
                'price': m.group(3) if m.group(3) else '',
                'reason': m.group(4).strip()
            })


def parse_timeline(text: str, timeline_list: list):
    """解析影響時序"""
    import re
    # 格式：短（1週內）：內容 中（1-3月）：內容 長（3個月以上）：內容
    # 內容到下一個「時段（…）：」或換行為止。不可用 [^短中長]：「中國」「短期」「成長」會從那個字截斷（2026-12-31）
    marks = list(re.finditer(r'(短|中|長)[\\(（](.+?)[\\)）][：:]', text))
    for match, nxt in zip(marks, marks[1:] + [None]):
        desc = text[match.end():nxt.start() if nxt else len(text)].strip().split('\n')[0].strip()
        if desc:
            timeline_list.append({
                'period': match.group(1),
                'range': match.group(2),
                'desc': desc
            })


def parse_stock_line(line: str):
    """解析單行股票（多行格式用）"""
    import re
    # 格式 A：CODE NAME
    m = re.match(r'^\d+\.\s+(\d{4,5})\s+(.+?)\s*(?:\(現價\s*NT\s*[:$]?\s*(\d+(?:\.\d+)?)\))?\s*[:：]\s*(.+)$', line)
    if m:
        return {
            'name': m.group(2).strip(),
            'code': m.group(1),
            'price': m.group(3) if m.group(3) else '',
            'reason': m.group(4).strip()
        }
    # 格式 B：NAME CODE
    m = re.match(r'^\d+\.\s+(.+?)\s+(\d{4,5})\s*(?:\(現價\s*NT\s*[:$]?\s*(\d+(?:\.\d+)?)\))?\s*[:：]\s*(.+)$', line)
    if m:
        return {
            'name': m.group(1).strip(),
            'code': m.group(2),
            'price': m.group(3) if m.group(3) else '',
            'reason': m.group(4).strip()
        }
    # 格式 C：Bullet point
    m = re.match(r'^•\s+(.+?)\s+(\d{4,5})\s*(?:\(現價\s*NT\s*[:$]?\s*(\d+(?:\.\d+)?)\))?\s*[:：]\s*(.+)$', line)
    if m:
        return {
            'name': m.group(1).strip(),
            'code': m.group(2),
            'price': m.group(3) if m.group(3) else '',
            'reason': m.group(4).strip()
        }
    return None


# ===== SEO / Tag 系統 =====
INDUSTRY_KEYWORDS = {
    'AI': ['AI', '人工智慧', '大語言模型', 'LLM', '生成式AI', 'GPU', '晶片', '資料中心', '伺服器', 'H100', 'H200', 'Blackwell', '開源模型', 'Agent', '推理', '訓練'],
    '台積電 AI 晶片受益股': ['台積電 AI', 'AI 晶片 台股', '台積電 受益股', 'CoWoS 概念股', '先進封裝 台股', 'H100 供應鏈', 'AI 伺服器 組裝股', '英偉達 供應鏈 台股'],
    '半導體': ['台積電', '半導體', '晶圓', '封測', 'IC設計', '先進製程', '3奈米', '5奈米', '7奈米', 'EUV', '光罩', '光阻', '設備商', '材料'],
    '法人買賣超': ['外資買超', '投信買賣超', '自營商避險', '三大法人買賣超', '外資買賣超查詢', '投信買超個股', '法人動向 台股'],
    '生技醫療': ['生技', '醫療', '藥', '疫苗', '基因', '細胞治療', '醫院', '健保', '新藥', '醫材', '檢驗'],
    '電動車': ['電動車', 'EV', '特斯拉', '電池', '車用電子', '自駕', 'ADAS', '車電', '充電樁'],
    '綠能': ['綠能', '太陽能', '風電', '儲能', '電網', '離岸風電', '碳權', '淨零', 'RE100', '綠電'],
    '資安': ['資安', '網路安全', '駭客', '勒索軟體', '零信任', '身分驗證', '加密', '防火牆', 'SIEM', 'SOC'],
    '雲端': ['雲端', 'AWS', 'Azure', 'GCP', '雲服務', 'SaaS', '資料中心', '邊緣運算', '混合雲'],
    '金融科技': ['金融科技', '區塊鏈', '加密貨幣', '支付', '數位帳戶', '虛擬銀行', '保險科技', '監管科技'],
    '面板': ['面板', 'LCD', 'OLED', 'MiniLED', 'MicroLED', '顯示器', '電視面板', '手機面板'],
    '通訊': ['5G', '6G', '通訊', '基地台', '衛星通訊', '低軌衛星', '光纖', 'WiFi 7'],
    '鋼鐵': ['鋼鐵', '鋼鐵廠', '熱軋', '冷軋', '鋼筋', 'H型鋼', '鋼價'],
    '航運': ['航運', '貨櫃', '海運', '運價', '長榮', '陽明', '萬海', '航線'],
    '觀光': ['觀光', '旅遊', '飯店', '航空', '免稅', '入境', '觀光客'],
    '傳產': ['傳產', '紡織', '機械', '自動化', '工具機', '精密零組件'],
    '財報季受益股': ['財報季 概念股', '除權息 填息股', '股東會 概念股', '漲停鎖單股', '法說會 重訊'],
    '技術面選股': ['均線多頭排列', '爆量長紅', '月線級買點', 'KD黃金交叉', '量價配合個股'],
}

# ===== Tag slug mapping (中文標籤 -> ASCII slug) =====
TAG_SLUGS = {
    'AI': 'ai',
    '台積電 AI 晶片受益股': 'tsmc-ai-chip-beneficiaries',
    '半導體': 'semiconductor',
    '法人買賣超': 'institutional-trading',
    '生技醫療': 'biotech-medical',
    '電動車': 'electric-vehicle',
    '綠能': 'green-energy',
    '資安': 'cybersecurity',
    '雲端': 'cloud-computing',
    '金融科技': 'fintech',
    '面板': 'display-panel',
    '通訊': 'telecommunications',
    '鋼鐵': 'steel',
    '航運': 'shipping',
    '觀光': 'tourism',
    '傳產': 'traditional-industry',
    '財報季受益股': 'earnings-season-beneficiaries',
    '技術面選股': 'technical-analysis-picks',
}


def slugify_tag(tag: str) -> str:
    """將中文標籤轉為 ASCII slug，用於檔名與 URL"""
    return TAG_SLUGS.get(tag, tag.lower().replace(' ', '-').replace('/', '-'))


# ===== Monetization / 變現系統 =====
BROKER_AFFILIATES = {
    'futu': {
        'name': '富途證券',
        'base_url': 'https://account.futunn.com/register',
        'params': '?invite_code=IMPACT_RADAR&channel=seo_content',
        'label': '開戶享永久免佣金',
        'class': 'broker-futu'
    },
    'firstrade': {
        'name': '第一證券',
        'base_url': 'https://www.firstrade.com.tw/open-account',
        'params': '?ref=IMPACT_RADAR',
        'label': '開戶贈台股手續費優惠',
        'class': 'broker-firstrade'
    },
    'yuanta': {
        'name': '元大證券',
        'base_url': 'https://www.yuanta.com.tw/account/open',
        'params': '?source=IMPACT_RADAR',
        'label': '開戶享專屬理顧服務',
        'class': 'broker-yuanta'
    }
}

SUBSCRIPTION_TIERS = {
    'free': {
        'name': '免費版',
        'events_access': 1,  # 僅開放第 1 個事件
        'features': ['每日 1 篇完整事件', '受益/受害股代號', '核心影響摘要']
    },
    'pro': {
        'name': '專業版',
        'price_monthly': 499,
        'price_yearly': 4990,
        'events_access': 3,  # 全部 3 個事件
        'features': ['每日 3 篇完整事件', '完整受益/受害股分析', '核心影響深度解析', '影響時序', '標籤/個股聚合頁', '歷史報告全文搜尋', '郵件/Telegram 即時推播']
    }
}


def build_broker_cta_html(event_index: int, is_subscriber: bool = False) -> str:
    """產生券商 CTA 區塊（暫時關閉，之後再處理）"""
    return ''


def build_subscription_gate_html(event_index: int, total_events: int) -> str:
    """產生訂閱閘（暫時關閉，之後再處理）"""
    return ''


def build_ad_slot_html(slot_id: str, position: str) -> str:
    """廣告版位標記。AdSense 尚未開通，只留不可見註解（開通後在此放廣告碼）。"""
    return f'<!-- ad-slot {position} {slot_id} -->'


def extract_tags(text: str, events: list) -> list:
    """從報告內容提取標籤（產業 + 個股代號）"""
    tags = set()
    full_text = text + ' ' + ' '.join(e.get('title', '') + ' ' + e.get('summary', '') for e in events)
    
    # 產業標籤
    for industry, keywords in INDUSTRY_KEYWORDS.items():
        for kw in keywords:
            if kw in full_text:
                tags.add(industry)
                break
    
    # 個股標籤（直接用代號，不加 stock: 前綴，避免 URL 編碼問題）
    for event in events:
        for stock in event.get('benefits', []) + event.get('harms', []):
            code = stock.get('code', '')
            if code and code.isdigit() and len(code) in (4, 5):
                tags.add(code)  # 直接用代號，如 "2330"
    
    return sorted(tags)


def extract_keywords(events: list, max_keywords: int = 10) -> list:
    """從事件標題/摘要提取關鍵字給 meta keywords"""
    keywords = set()
    for event in events:
        # 標題關鍵字
        title = event.get('title', '')
        # 嘗試用 jieba 分詞，失敗則用簡單正則
        try:
            import jieba
            words = jieba.lcut(title)
            for w in words[:5]:
                if len(w) >= 2 and not w.isdigit():
                    keywords.add(w)
        except ImportError:
            # fallback: 簡單中文切分
            for w in re.findall(r'[\u4e00-\u9fa5]{2,}', title):
                keywords.add(w)
        
        # 受益/受害股名稱
        for stock in event.get('benefits', []) + event.get('harms', []):
            name = stock.get('name', '')
            if name:
                keywords.add(name)
    
    return list(keywords)[:max_keywords]


def build_json_ld_article(data: dict, url: str, og_image: str) -> str:
    """產生 Article JSON-LD"""
    first_title = data['events'][0].get('title', '全球重大新聞') if data['events'] else '全球重大新聞'
    article = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": f"全球衝擊雷達 - {data['date']} 晨間快報",
        "description": f"{first_title} 等事件深度解析。完整受益/受害股名單、核心影響、影響時序。",
        "image": [og_image],
        "datePublished": data['date'] + "T03:00:00+08:00",
        "dateModified": data['date'] + "T03:00:00+08:00",
        "author": {
            "@type": "Organization",
            "name": "全球衝擊雷達"
        },
        "publisher": {
            "@type": "Organization",
            "name": "全球衝擊雷達",
            "logo": {
                "@type": "ImageObject",
                "url": "https://impact-radar.mingeliu.workers.dev/assets/logo.png"
            }
        },
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": url
        }
    }
    return json.dumps(article, ensure_ascii=False)


def build_json_ld_breadcrumb(url: str, title: str) -> str:
    """產生 BreadcrumbList JSON-LD"""
    parts = url.rstrip('/').split('/')
    items = [
        {"@type": "ListItem", "position": 1, "name": "首頁", "item": "https://impact-radar.mingeliu.workers.dev/"}
    ]
    if len(parts) > 3:  # https://domain.com/page.html
        items.append({"@type": "ListItem", "position": 2, "name": title, "item": url})
    
    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": items
    }
    return json.dumps(breadcrumb, ensure_ascii=False)


def build_json_ld_website() -> str:
    """產生 WebSite JSON-LD（搜尋框）"""
    website = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "url": "https://impact-radar.mingeliu.workers.dev/",
        "name": "全球衝擊雷達"
    }
    return json.dumps(website, ensure_ascii=False)


THIN_TITLES = {"服務降級通知", "事件分析（系統直接撰寫）", "全球重大事件衝擊台股", "全球重大新聞對台股影響分析"}


def is_thin_report(data: dict) -> bool:
    events = data.get('events', [])
    if not events:
        return True
    first = (events[0].get('title') or '').strip()
    return first in THIN_TITLES or '降級' in first


def build_sitemap(dates: list, tag_pages: dict, stock_pages: dict, base_url: str, deep_dates: list = None, thin_dates=None, trend_dates: list = None) -> str:
    """產生 sitemap.xml"""
    from datetime import datetime
    thin_dates = thin_dates or set()
    dates = [d for d in dates if d not in thin_dates] or dates
    today = datetime.now().strftime("%Y-%m-%d")
    
    urls = []
    # 首頁
    urls.append({
        'loc': base_url + '/',
        'lastmod': today,
        'changefreq': 'daily',
        'priority': '1.0'
    })
    # 每日報告頁
    for d in sorted(dates, reverse=True):
        urls.append({
            'loc': f"{base_url}/{d}.html",
            'lastmod': d,
            'changefreq': 'never',
            'priority': '0.8' if d == max(dates) else '0.6'
        })
    # 深度版報告頁
    if deep_dates:
        for d in sorted(deep_dates, reverse=True):
            urls.append({
                'loc': f"{base_url}/deep/{d}.html",
                'lastmod': d,
                'changefreq': 'never',
                'priority': '0.7' if d == max(dates) else '0.5'
            })
    # 新趨勢頁（/trend/）
    if trend_dates:
        urls.append({'loc': f"{base_url}/trend/", 'lastmod': max(trend_dates), 'changefreq': 'daily', 'priority': '0.6'})
        for d in sorted(trend_dates, reverse=True):
            urls.append({'loc': f"{base_url}/trend/{d}.html", 'lastmod': d, 'changefreq': 'never', 'priority': '0.5'})
    # 標籤聚合頁
    for tag, tag_dates in tag_pages.items():
        urls.append({
            'loc': f"{base_url}/tag/{slugify_tag(tag)}.html",
            'lastmod': max(tag_dates),
            'changefreq': 'weekly',
            'priority': '0.5'
        })
    # 個股聚合頁
    for code, code_dates in stock_pages.items():
        urls.append({
            'loc': f"{base_url}/stock/{code}.html",
            'lastmod': max(code_dates),
            'changefreq': 'weekly',
            'priority': '0.5'
        })
    
    def _valid_lastmod(u):
        m = re.match(r'\d{4}-\d\d-\d\d', str(u.get('lastmod', '')))
        if not m:
            print(f"⚠️ sitemap 略過 lastmod 不合法：{u['loc']} ({u.get('lastmod')})")
            return False
        u['lastmod'] = m.group(0)
        return True
    urls = [u for u in urls if _valid_lastmod(u)]

    xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        xml_lines.append('  <url>')
        xml_lines.append(f'    <loc>{u["loc"]}</loc>')
        xml_lines.append(f'    <lastmod>{u["lastmod"]}</lastmod>')
        xml_lines.append(f'    <changefreq>{u["changefreq"]}</changefreq>')
        xml_lines.append(f'    <priority>{u["priority"]}</priority>')
        xml_lines.append('  </url>')
    xml_lines.append('</urlset>')
    return '\n'.join(xml_lines)


_EXT_RE = re.compile(r'(https://impact-radar\.mingeliu\.workers\.dev)?/((?:tag/|stock/|deep/|trend/)?[\w\-]+)\.html(?![\w])')


def strip_html_ext(text: str) -> str:
    """線上實際網址無 .html（.html 會 307 轉址）：內部連結、canonical、og、JSON-LD、sitemap 一律去副檔名"""
    def _r(m):
        host = m.group(1) or ''
        name = m.group(2)
        if name == 'index':
            return host + '/'
        return f'{host}/{name}'
    return _EXT_RE.sub(_r, text)


def seo_postprocess(site_dir: Path, base_url: str, thin_dates: set):
    """建站後的 SEO 統一處理：網址、og/twitter 標籤、薄頁 noindex、選配分析碼"""
    import html as _html
    # 2026-12-22：行程環境沒帶時退回讀 ~/.env（cron／wrapper 皆可生效）。CF_WA_TOKEN＝Cloudflare Web Analytics site token；GSC_VERIFY＝Search Console meta 驗證 content 值（皆為公開識別碼，非機密）
    _e = {}
    try:
        for _l in open(os.path.expanduser('~/.env'), encoding='utf-8'):
            if '=' in _l and not _l.startswith(('#', ' ')):
                _k, _v = _l.rstrip('\n').split('=', 1); _e[_k.strip()] = _v.strip().strip('\'"')
    except OSError:
        pass
    cf_token = (os.environ.get('CF_WA_TOKEN') or _e.get('CF_WA_TOKEN', '')).strip()
    gsc = (os.environ.get('GSC_VERIFY') or _e.get('GSC_VERIFY', '')).strip()
    imgs = sorted((site_dir / 'assets').glob('fb_main_2*.png'))
    og_img = f"{base_url}/assets/{imgs[-1].name}" if imgs else ''
    for f in site_dir.rglob('*.html'):
        t = f.read_text(encoding='utf-8')
        t = strip_html_ext(t)
        extra = []
        m_t = re.search(r'<title>(.*?)</title>', t, re.S)
        m_d = re.search(r'<meta name="description" content="([^"]*)"', t)
        m_c = re.search(r'<link rel="canonical" href="([^"]*)"', t)
        if 'og:title' not in t and m_t and m_c:
            title = m_t.group(1).strip()
            desc = m_d.group(1) if m_d else title
            kind = 'article' if re.search(r'/(\d{4}-\d\d-\d\d)$', m_c.group(1)) else 'website'
            og = [('og:type', kind), ('og:url', m_c.group(1)), ('og:title', title), ('og:description', desc)]
            if og_img:
                og.append(('og:image', og_img))
            extra += [f'<meta property="{k}" content="{v}">' for k, v in og]
            extra.append('<meta name="twitter:card" content="summary_large_image">')
        rel = f.relative_to(site_dir).as_posix()
        if re.fullmatch(r'\d{4}-\d\d-\d\d\.html', rel) and rel[:-5] in thin_dates and 'name="robots"' not in t:
            extra.append('<meta name="robots" content="noindex,follow">')
        if gsc and 'google-site-verification' not in t:
            extra.append(f'<meta name="google-site-verification" content="{_html.escape(gsc)}">')
        if cf_token and 'cloudflareinsights' not in t:
            extra.append('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                         f"data-cf-beacon='{{\"token\": \"{_html.escape(cf_token)}\"}}'></script>")
        if extra and '</head>' in t:
            t = t.replace('</head>', '    ' + '\n    '.join(extra) + '\n</head>', 1)
        f.write_text(t, encoding='utf-8')
    # description 唯一：重複者在日期頁／deep 頁後面加日期
    seen = {}
    pages = {}
    for f in site_dir.rglob('*.html'):
        t = f.read_text(encoding='utf-8')
        m = re.search(r'(name="description" content=")([^"]*)(")', t)
        if m:
            pages[f] = (t, m)
            seen.setdefault(m.group(2), []).append(f)
    for desc, fs in seen.items():
        if len(fs) < 2:
            continue
        for f in fs:
            dm = re.search(r'(\d{4}-\d\d-\d\d)', f.name)
            if not dm:
                continue
            t, m = pages[f]
            new = f"{desc}（{dm.group(1)}）"
            t = t.replace(m.group(0), m.group(1) + new + m.group(3), 1)
            t = t.replace(f'<meta property="og:description" content="{desc}"', f'<meta property="og:description" content="{new}"', 1)
            _ot = re.search(r'<meta property="og:title" content="([^"]*)"', t)
            if _ot:
                t = t.replace(_ot.group(0), _ot.group(0)[:-1] + f"（{dm.group(1)}）\"", 1)
            f.write_text(t, encoding='utf-8')
    sm = site_dir / 'sitemap.xml'
    if sm.exists():
        sm.write_text(strip_html_ext(sm.read_text(encoding='utf-8')), encoding='utf-8')


def build_robots_txt(base_url: str) -> str:
    """產生 robots.txt"""
    return f"""User-agent: *
Allow: /

Sitemap: {base_url}/sitemap.xml
"""


def build_tag_page(tag: str, dates: list, all_reports: dict) -> str:
    """產生標籤聚合頁"""
    slug = slugify_tag(tag)
    links = []
    for d in sorted(dates, reverse=True):
        report = all_reports.get(d, {})
        events = report.get('events', [])
        # 找該標籤相關的事件
        related_events = []
        for e in events:
            e_tags = extract_tags('', [e])
            if tag in e_tags:  # 現在直接用代號，不需要 stock: 前綴
                related_events.append(e)
        if related_events:
            title = related_events[0]['title'][:60]
        else:
            title = report.get('events', [{}])[0].get('title', '相關報告')[:60]
        links.append(f'''
        <a href="/{d}.html" class="date-link">
            <span class="date">{d}</span>
            <span class="summary">{title}</span>
        </a>''')

    links_html = '\\n'.join(links) if links else '<p class="date-link">暫無相關報告</p>'

    breadcrumb = '<div class="breadcrumb"><a href="/">首頁</a> / <span>標籤：{}</span></div>'.format(tag)
    tag_cloud = ''.join(f'<a href="/tag/{slugify_tag(t)}.html" class="tag-link">{t}</a>' for t in sorted(set(tag for d in dates for t in extract_tags('', all_reports.get(d, {}).get('events', [])))))

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>標籤：{tag} - 全球衝擊雷達</title>
    <meta name="description" content="全球衝擊雷達 - {tag} 相關報告彙整。每日 03:00 更新台股影響分析。">
    <link rel="stylesheet" href="/assets/style.css">
    <link rel="canonical" href="https://impact-radar.mingeliu.workers.dev/tag/{slug}.html">
</head>
<body>
    <div class="container">
        <header>
            <h1>全球衝擊雷達</h1>
            <p class="subtitle">標籤：{tag}</p>
            <p class="meta">分析全球重大新聞對台股影響 · 每日 03:00 更新</p>
        </header>

        {breadcrumb}
        <div class="tag-cloud">{tag_cloud}</div>

        <h2>相關報告 ({len(dates)} 篇)</h2>
        {links_html}
        
        <footer>
            <p>資料來源：HackerNews、Google News、Last30Days · 內容由 AI 自動整理，可能有誤 · 僅供參考非投資建議</p>
            <p><a href="/">返回首頁</a></p>
        </footer>
    </div>
</body>
</html>"""
    return html


def build_stock_page(code: str, dates: list, all_reports: dict, stock_name_map: dict) -> str:
    """產生個股聚合頁"""
    stock_name = stock_name_map.get(code, code)
    
    links = []
    for d in sorted(dates, reverse=True):
        report = all_reports.get(d, {})
        events = report.get('events', [])
        # 找該股票相關的事件
        related_events = []
        for e in events:
            for stock in e.get('benefits', []) + e.get('harms', []):
                if stock.get('code') == code:
                    related_events.append(e)
                    break
        if related_events:
            title = related_events[0]['title'][:60]
            # 加上受益/受害標記
            for stock in related_events[0].get('benefits', []):
                if stock.get('code') == code:
                    title = f"[受益] {title}"
                    break
            for stock in related_events[0].get('harms', []):
                if stock.get('code') == code:
                    title = f"[受害] {title}"
                    break
        else:
            title = report.get('events', [{}])[0].get('title', '相關報告')[:60]
        links.append(f'''
        <a href="/{d}.html" class="date-link">
            <span class="date">{d}</span>
            <span class="summary">{title}</span>
        </a>''')
    
    links_html = '\n'.join(links) if links else '<p class="date-link">暫無相關報告</p>'
    
    breadcrumb = '<div class="breadcrumb"><a href="/">首頁</a> / <span>個股：{} {}</span></div>'.format(code, stock_name)
    
    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{code} {stock_name} - 全球衝擊雷達</title>
    <meta name="description" content="全球衝擊雷達 - {code} {stock_name} 相關報告彙整。受益/受害股分析、核心影響、影響時序。每日 03:00 更新。">
    <link rel="stylesheet" href="/assets/style.css">
    <link rel="canonical" href="https://impact-radar.mingeliu.workers.dev/stock/{code}.html">
</head>
<body>
    <div class="container">
        <header>
            <h1>全球衝擊雷達</h1>
            <p class="subtitle">個股：{code} {stock_name}</p>
            <p class="meta">分析全球重大新聞對台股影響 · 每日 03:00 更新</p>
        </header>
        
        {breadcrumb}
        
        <h2>相關報告 ({len(dates)} 篇)</h2>
        {links_html}
        
        <footer>
            <p>資料來源：HackerNews、Google News、Last30Days · 內容由 AI 自動整理，可能有誤 · 僅供參考非投資建議</p>
            <p><a href="/">返回首頁</a></p>
        </footer>
    </div>
</body>
</html>"""
    return html


def render_event_html(event: dict, event_index: int, total_events: int) -> str:
    """事件區塊（2026-12-08 重寫）：標題／發生什麼事／為什麼影響台股／受益受害股表格／影響時序／來源。
    不再引用任何以固定檔名存放的圖表（event{n}_stocks.png、event{n}_timeline.png 已廢止）。
    """
    from html import escape as esc

    def _table(stocks, css, caption):
        rows = ''.join(
            f'<tr><td class="code">{esc(s["code"])}</td><td class="name">{esc(s["name"])}</td>'
            f'<td class="why">{esc(s["reason"])}</td></tr>' for s in stocks)
        return (f'<div class="{css} card"><h3>{caption}</h3>'
                f'<table class="stock-table"><thead><tr><th>代號</th><th>名稱</th><th>理由</th></tr></thead>'
                f'<tbody>{rows}</tbody></table></div>')

    html = [f"<h2>{esc(event['title'])}</h2>"]

    # 摘要第一句＝發生什麼事；其餘句子（多為台股連結說明）併入「為什麼影響台股」
    sents = [x.strip() for x in event['summary'].split('。') if x.strip()] if event['summary'] else []
    # 2026-12-11：摘要只有一句時，從台股傳導子句拆開，避免「為什麼影響台股」沒有內文
    # 只套用 2026-12-11 起的頁面，避免重建時改掉全部舊頁
    new_layout = event.get('date', '') >= '2026-12-11'
    if new_layout and len(sents) == 1:
        m = re.search(r'，(?:進而|並)?(?=(?:傳導|台灣|台股|對台))', sents[0])
        if m:
            sents = [sents[0][:m.start()], sents[0][m.end():]]
    if sents:
        html.append('<h3 class="sec">發生什麼事</h3>')
        html.append(f"<p>{esc(sents[0])}。</p>")

    if sents[1:] or event['core_impact']:
        html.append('<h3 class="sec">為什麼影響台股</h3>')
        for s in sents[1:]:
            html.append(f"<p>{esc(s)}。</p>")
        if new_layout and event['core_impact'] and not sents[1:]:  # 拆不出台股段：核心影響當內文，不留空段
            html.append(f"<p><strong>核心影響</strong>：{esc(event['core_impact'])}</p>")
        elif event['core_impact']:
            html.append(f'<div class="callout callout-core"><div class="callout-title">核心影響</div><div class="callout-content">{esc(event["core_impact"])}</div></div>')

    if event['benefits']:
        html.append(_table(event['benefits'], 'benefit', '受益股'))
    if event['harms']:
        html.append(_table(event['harms'], 'harm', '受害股'))

    if event['timeline']:
        items = ''.join(
            f'<li><strong>{esc(t["period"])}期（{esc(t["range"])}）</strong>：{esc(t["desc"])}</li>'
            for t in event['timeline'])
        html.append(f'<h3 class="sec">影響時序</h3><ul class="timeline-list">{items}</ul>')

    # 來源：資料沒有就老實標「來源待補」，不編造
    src = event.get('sources') or []
    if src:
        links = ' · '.join(
            f'<a href="{esc(s["url"])}" target="_blank" rel="noopener nofollow">{esc(s["title"])}</a>'
            f'（{esc(urlsplit(s["url"]).netloc)}）' for s in src)
        html.append(f'<p class="source">來源：{links}</p>')
    else:
        html.append('<p class="source">來源：來源待補</p>')

    # 變現元素：券商 CTA + 訂閱閘（第 2、3 篇事件前）
    html.append(build_subscription_gate_html(event_index, total_events))
    html.append(build_broker_cta_html(event_index))
    if event_index < total_events - 1:
        html.append(build_ad_slot_html(f"in-article-{event_index}", "in-article"))

    return '\n'.join(html)


# 事件與新聞清單自此日起一一對應（之前有內文錯置，不回補以免掛錯來源）
SOURCE_SINCE = "2026-12-09"


def attach_sources(data: dict, date_dir: Path):
    """由當日 news_events.txt（事件順序）＋news_top10.json（網址）補上來源。
    事件數對不上（有事件被捨棄／去重）就整日不掛，寧缺勿錯。"""
    if data.get('date', '') < SOURCE_SINCE:
        return
    try:
        listing = (date_dir / "news_events.txt").read_text(encoding='utf-8')
        news = json.loads((date_dir / "news_top10.json").read_text(encoding='utf-8'))
        urls = {n.get('title', '').strip(): n.get('url', '') for n in news}
    except (OSError, ValueError, AttributeError):
        return
    titles = [t.strip() for t in re.findall(r'^[IVX]+\.\s+(.+)$', listing, flags=re.MULTILINE)]
    if len(titles) != len(data.get('events', [])):
        return
    for event, title in zip(data['events'], titles):
        url = urls.get(title, '')
        if url.startswith(('https://', 'http://')):
            event['sources'] = [{'title': title, 'url': url}]


def build_related_articles_html(current_date: str, current_event_tags: list, all_reports: dict, max_related: int = 5) -> str:
    """產生相關報告區塊"""
    # 計算其他日期的相關度
    scores = []
    for d, report in all_reports.items():
        if d == current_date:
            continue
        events = report.get('events', [])
        score = 0
        for e in events:
            e_tags = extract_tags('', [e])
            # 標籤重疊度
            overlap = len(set(current_event_tags) & set(e_tags))
            score += overlap
        if score > 0:
            scores.append((score, d))
    
    scores.sort(reverse=True)
    top_dates = [d for _, d in scores[:max_related]]
    
    if not top_dates:
        return ''
    
    cards = []
    for d in top_dates:
        report = all_reports.get(d, {})
        events = report.get('events', [])
        first_title = events[0].get('title', '相關報告')[:50] if events else '相關報告'
        cards.append(f'''
        <div class="related-card">
            <h4><a href="/{d}.html">{first_title}</a></h4>
            <div class="date">{d}</div>
        </div>''')
    
    return f'''
    <h3>相關報告</h3>
    <div class="related-grid">
        {''.join(cards)}
    </div>
    '''


def build_daily_page(date_str: str, report_text: str, all_reports: dict) -> str:
    data = parse_report(report_text, date_str)
    attach_sources(data, RADAR_DIR / date_str)

    # 保留所有 3 個事件（靜態站完整顯示）
    # if data['events']:
    #     data['events'] = data['events'][:1]

    for e in data['events']:
        e['date'] = date_str
    events_html = '\n<hr>\n'.join(render_event_html(e, idx, len(data['events'])) for idx, e in enumerate(data['events']))

    # 收集所有事件的標籤（用於相關推薦）
    all_event_tags = []
    for e in data['events']:
        all_event_tags.extend(extract_tags('', [e]))

    # 產生 OG tags 內容
    first_event_title = data['events'][0]['title'] if data['events'] else "全球重大新聞對台股影響分析"
    og_title = f"{first_event_title}｜全球衝擊雷達"[:80]
    og_desc = f"{first_event_title} 深度解析。完整受益/受害股名單、核心影響、影響時序。"
    # og:image 用當日圖；當日無圖時退回最新一張既有圖，避免指向不存在的 fb_main.png
    hero_name = None
    if data['events']:
        try:
            import sys as _sys
            _sys.path.insert(0, str(Path(__file__).resolve().parent))
            import page_hero
            try:
                hero_name = page_hero.generate_hero(data['events'][0], date_str, SITE_DIR / "assets").name
            except ImportError:  # 此 python 無 Pillow → 交給有 Pillow 的直譯器
                hero_name = page_hero.generate_hero_via_subprocess(data['events'][0], date_str, SITE_DIR / "assets")
        except Exception as _e:  # 產圖失敗 → 省略圖片（不重用舊圖）
            print(f"[WARN] {date_str} 首圖產生失敗，頁面省略圖片：{_e}")
    og_image = (f"https://impact-radar.mingeliu.workers.dev/assets/{hero_name}" if hero_name
                else "https://impact-radar.mingeliu.workers.dev/assets/logo.png")
    og_url = f"https://impact-radar.mingeliu.workers.dev/{date_str}.html"

    # 圖片路徑
    img_html = (f'<img class="hero" src="/assets/{hero_name}" alt="{first_event_title}">'
                if hero_name else '')

    # Keywords
    keywords = extract_keywords(data['events'])
    keywords_str = '、'.join(keywords)

    # JSON-LD
    json_ld_article = build_json_ld_article(data, og_url, og_image)
    json_ld_breadcrumb = build_json_ld_breadcrumb(og_url, f"{date_str} 晨間快報")
    json_ld_website = build_json_ld_website()

    # 相關推薦
    related_html = build_related_articles_html(date_str, all_event_tags, all_reports)

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>全球衝擊雷達 - {date_str}</title>
    <meta name="description" content="{og_desc}">
    <meta name="keywords" content="{keywords_str}">
    <link rel="stylesheet" href="/assets/style.css">
    <link rel="canonical" href="{og_url}">

    <!-- Open Graph / Facebook -->
    <meta property="og:type" content="article">
    <meta property="og:url" content="{og_url}">
    <meta property="og:title" content="{og_title}">
    <meta property="og:description" content="{og_desc}">
    <meta property="og:image" content="{og_image}">

    <!-- Twitter -->
    <meta property="twitter:card" content="summary_large_image">
    <meta property="twitter:url" content="{og_url}">
    <meta property="twitter:title" content="{og_title}">
    <meta property="twitter:description" content="{og_desc}">
    <meta property="twitter:image" content="{og_image}">

    <!-- JSON-LD Structured Data -->
    <script type="application/ld+json">{json_ld_article}</script>
    <script type="application/ld+json">{json_ld_breadcrumb}</script>
    <script type="application/ld+json">{json_ld_website}</script>
</head>
<body>
    <div class="container">
        <header>
            <h1>全球衝擊雷達</h1>
            <p class="subtitle">{date_str} 晨間快報</p>
            <p class="meta">分析全球重大新聞對台股影響 · 每日 03:00 更新</p>
        </header>

        {img_html}

        {events_html}

        {related_html}

        <footer>
            <p>資料來源：HackerNews、Google News、Last30Days · 內容由 AI 自動整理，可能有誤 · 僅供參考非投資建議</p>
            <p><a href="/">返回首頁</a></p>
        </footer>
    </div>
</body>
</html>"""
    return html


def build_index_page(dates: list, all_reports: dict, tag_pages: dict, deep_dates: list = None) -> str:
    """首頁：列出所有日期連結 + 熱門標籤雲 + 深度版連結"""
    links = []
    for d in sorted(dates, reverse=True):
        # 嘗試讀取該日期的摘要
        summary = "點擊查看詳細分析"
        report = all_reports.get(d, {})
        events = report.get('events', [])
        if events:
            first_title = events[0].get('title', '')
            if first_title:
                summary = first_title[:80] + ("..." if len(first_title) > 80 else "")

        links.append(f'''
        <a href="/{d}.html" class="date-link">
            <span class="date">{d}</span>
            <span class="summary">{summary}</span>
        </a>''')

    links_html = '\n'.join(links) if links else '<p class="date-link">暫無報告</p>'
    
    # 熱門標籤雲（前 20 個最常出現的標籤）
    tag_counts = defaultdict(int)
    for d in dates:
        report = all_reports.get(d, {})
        for tag in extract_tags('', report.get('events', [])):
            tag_counts[tag] += 1

    top_tags = sorted(tag_counts.items(), key=lambda x: -x[1])[:20]
    def _tag_link(tag, count):
        if tag in tag_pages:
            return f'<a href="/tag/{slugify_tag(tag)}.html" class="tag-link">{tag} ({count})</a>'
        if tag.isdigit() and len(tag) in (4, 5):
            return f'<a href="/stock/{tag}.html" class="tag-link">{tag} ({count})</a>'
        return f'<span class="tag-link">{tag} ({count})</span>'
    tag_cloud_html = ''.join(_tag_link(tag, count) for tag, count in top_tags)
    
    # 深度版連結區塊
    deep_html = ''
    if deep_dates:
        deep_links = []
        for d in sorted(deep_dates, reverse=True):
            # 取得該日期第一則事件的標題作為摘要
            report = all_reports.get(d, {})
            events = report.get('events', [])
            summary = "點擊查看詳細分析"
            if events:
                first_title = events[0].get('title', '')
                if first_title:
                    summary = first_title[:80] + ("..." if len(first_title) > 80 else "")
            deep_links.append(f'''
            <a href="/deep/{d}.html" class="date-link" style="border-left: 4px solid #8b5cf6;">
                <span class="date">{d} <span style="color:#8b5cf6;font-size:0.75rem;">[深度版]</span></span>
                <span class="summary">{summary}</span>
            </a>''')
        deep_html = f'''
        <h2>深度版報告 ({len(deep_dates)} 篇)</h2>
        {''.join(deep_links)}
        <hr style="margin: 2rem 0;">'''

    # JSON-LD for homepage
    json_ld_website = build_json_ld_website()

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>全球衝擊雷達</title>
    <meta name="description" content="全球衝擊雷達 - 每日 03:00 更新，分析全球重大新聞對台股影響。完整受益/受害股名單、核心影響、影響時序。">
    <meta name="keywords" content="台股,新聞分析,受益股,受害股,AI,半導體,生技,電動車,綠能,資安">
    <link rel="stylesheet" href="/assets/style.css">
    <link rel="canonical" href="https://impact-radar.mingeliu.workers.dev/">

    <!-- JSON-LD Structured Data -->
    <script type="application/ld+json">{json_ld_website}</script>
</head>
<body>
    <div class="container">
        <header>
            <h1>全球衝擊雷達</h1>
            <p class="subtitle">Global Impact Radar</p>
            <p class="meta">分析全球重大新聞對台股影響 · 每日 03:00 更新</p>
        </header>

        <div class="tag-cloud">{tag_cloud_html}</div>

        <!-- Tab Navigation -->
        <nav class="tab-nav" role="tablist" aria-label="報告類型">
            <button class="tab-btn active" role="tab" aria-selected="true" aria-controls="panel-daily" id="tab-daily" data-panel="panel-daily">每日快訊</button>
            <button class="tab-btn" role="tab" aria-selected="false" aria-controls="panel-deep" id="tab-deep" data-panel="panel-deep">深度分析</button>
        </nav>

        <!-- Panel: 每日快訊 -->
        <div class="tab-panel active" role="tabpanel" id="panel-daily" aria-labelledby="tab-daily">
            <h2>歷史報告 ({len(dates)} 篇)</h2>
            {links_html}
        </div>

        <!-- Panel: 深度分析 -->
        <div class="tab-panel" role="tabpanel" id="panel-deep" aria-labelledby="tab-deep" hidden>
            {deep_html}
        </div>

        <footer>
            <p>資料來源：HackerNews、Google News、Last30Days · 內容由 AI 自動整理，可能有誤 · 僅供參考非投資建議</p>
        </footer>
    </div>

    <script>
    document.querySelectorAll('.tab-btn').forEach(btn => {{
        btn.addEventListener('click', () => {{
            const panelId = btn.dataset.panel;
            document.querySelectorAll('.tab-btn').forEach(b => {{
                b.classList.remove('active');
                b.setAttribute('aria-selected', 'false');
            }});
            document.querySelectorAll('.tab-panel').forEach(p => {{
                p.classList.remove('active');
                p.hidden = true;
            }});
            btn.classList.add('active');
            btn.setAttribute('aria-selected', 'true');
            const panel = document.getElementById(panelId);
            panel.classList.add('active');
            panel.hidden = false;
        }});
    }});
    function openDeepTab() {{
        if (location.hash === '#deep') document.getElementById('tab-deep').click();
    }}
    window.addEventListener('hashchange', openDeepTab);
    openDeepTab();
    </script>
</body>
</html>"""
    return html


def clean_deep_titles(html: str, events: list) -> str:
    """歷史深度版的中英混雜標題，改用同日快訊版的乾淨標題。
    對應方式：原始標題完全相同；否則事件數一致時依順序。對不上就不改。"""
    heads = re.findall(r'<h2 id="event-\d+">(?:[IVX]+\.\s+)?([^<]+)</h2>', html)
    by_raw = {e.get('raw_title'): e.get('title', '') for e in events}
    for idx, old in enumerate(heads):
        new = by_raw.get(old) or (events[idx].get('title', '') if len(heads) == len(events) else '')
        if len(old) >= 8 and new and has_english_residue(old) and not has_english_residue(new):
            html = html.replace(old, new)
    return html


def unify_deep_page(html: str) -> str:
    """深度版改用主站 style.css、同一版心與頁尾；導覽列由 add_site_nav 統一加。"""
    html = re.sub(r'<style>.*?</style>', '<link rel="stylesheet" href="/assets/style.css">', html, count=1, flags=re.S)
    footer = ('    <footer>\n            <p>資料來源：HackerNews、Google News、Last30Days · 內容由 AI 自動整理，可能有誤 · 僅供參考非投資建議</p>\n'
              '            <p><a href="/">返回首頁</a></p>\n        </footer>\n    </div>\n</body>')
    html = html.replace('<body>', '<body>\n    <div class="container deep">', 1)
    return html.replace('</body>', footer, 1)


def build_legal_pages(site_dir: Path, base_url: str):
    """2026-12-23：/about 與 /privacy（Google OAuth 驗證要求首頁與隱私權政策網址）。每次建站重新產生（站台目錄會整個重建）。"""
    contact = ('<ul><li>GitHub：<a href="https://github.com/mingeliu/impact-radar/issues">github.com/mingeliu/impact-radar/issues</a>（開 issue 留言）</li>'
               '<li>Facebook 粉絲專頁：<a href="https://www.facebook.com/1056878887509833">智慧應用情報站</a>（私訊）</li></ul>')
    pages = {
      'about': ('關於全球衝擊雷達', '全球衝擊雷達（Global Impact Radar）由「智慧應用情報站」營運，以自動化方式整理全球重大新聞，並分析對台灣上市櫃公司的可能影響。',
        f"""<h1>關於全球衝擊雷達</h1>
<p>全球衝擊雷達（Global Impact Radar）由<strong>智慧應用情報站</strong>營運，是一個自動化新聞整理與分析服務：每天蒐集全球重大新聞，整理事件如何經由產業與供應鏈影響台灣上市櫃公司的訂單、營收與毛利，並列出可能的受益股與受害股。</p>
<h2>內容如何產生</h2>
<ul><li>新聞標題來自公開新聞來源；分析文稿由 AI 模型自動生成，旁白為 AI 合成語音，影片畫面由程式自動合成。</li>
<li>每天產出的報告發布在本網站，並製作成短影片發布到 YouTube、Facebook、Instagram、Threads。</li></ul>
<h2>重要聲明</h2>
<p>本站內容僅供資訊參考，<strong>不構成任何投資建議</strong>。AI 生成內容可能有誤，投資前請自行查證並評估風險。</p>
<h2>聯絡方式</h2>{contact}
<p><a href="/privacy">隱私權政策</a> · <a href="/">回首頁</a></p>"""),
      'privacy': ('隱私權政策', '全球衝擊雷達（智慧應用情報站）的隱私權政策：網站不蒐集個人資料；說明 YouTube 與社群平台發布所用的授權與資料處理方式。',
        f"""<h1>隱私權政策</h1>
<p>生效日期：2026-12-23。適用範圍：本網站（impact-radar.mingeliu.workers.dev）及「智慧應用情報站」於 YouTube、Facebook、Instagram、Threads 發布內容所使用的自動化程式。</p>
<h2>1. 我們蒐集什麼</h2>
<ul><li><strong>網站訪客</strong>：本站沒有會員、登入、留言或表單，不主動蒐集姓名、Email 等個人資料，也不投放廣告。網站由 Cloudflare 託管，Cloudflare 可能依其一般運作記錄連線資訊（如 IP、瀏覽器），詳見 <a href="https://www.cloudflare.com/privacypolicy/">Cloudflare 隱私權政策</a>。若日後啟用不使用 Cookie 的流量統計（Cloudflare Web Analytics），只會取得彙總數據，並更新本頁。</li>
<li><strong>我們自己的內容</strong>：新聞標題、AI 生成的分析文稿、影片與統計數字，均為我們自己產製或自己頻道的資料。</li></ul>
<h2>2. YouTube API 服務與 Google 使用者資料</h2>
<p>我們的自動化程式透過 YouTube Data API 與 Google OAuth，<strong>僅用於把我們自己製作的影片上傳到我們自己擁有的 YouTube 頻道</strong>（範圍 <code>youtube.upload</code>），並可能讀取我們自己頻道影片的公開統計數字（觀看、按讚、留言數；範圍 <code>youtube.readonly</code>）以檢討內容成效。</p>
<ul><li>只有頻道擁有者（營運者本人）授權過；我們<strong>不</strong>向其他使用者索取或儲存其 Google 資料。</li>
<li>授權憑證僅存放於營運者控管的私有伺服器，不公開、不與第三方分享、不出售、不用於廣告。</li>
<li>我們對 Google API 取得之資訊的使用與轉移，遵守 <a href="https://developers.google.com/terms/api-services-user-data-policy">Google API 服務使用者資料政策</a>（包含有限使用規定）。</li>
<li>使用 YouTube 即適用 <a href="https://www.youtube.com/t/terms">YouTube 服務條款</a> 與 <a href="https://policies.google.com/privacy">Google 隱私權政策</a>。授權可隨時至 <a href="https://myaccount.google.com/permissions">Google 帳戶權限頁</a>撤銷。</li></ul>
<h2>3. Meta 平台（Facebook／Instagram／Threads）</h2>
<p>我們同樣以營運者本人授權的存取權杖，把自己的文稿與影片發布到自己的專頁與帳號，不蒐集粉絲或訪客的個人資料；平台本身對互動者的資料處理，適用各平台自己的隱私權政策。</p>
<h2>4. 資料保存與安全</h2>
<p>發布用的憑證與暫存檔只放在營運者控管的主機，權限限制為擁有者可讀，並定期檢查是否過期；不再使用的憑證會撤銷或刪除。</p>
<h2>5. 兒童</h2><p>本服務不以 13 歲以下兒童為對象，也不蒐集兒童資料。</p>
<h2>6. 政策更新</h2><p>政策若有變動會更新本頁並修改生效日期。</p>
<h2>7. 聯絡方式</h2>{contact}
<p><a href="/about">關於本站</a> · <a href="/">回首頁</a></p>"""),
    }
    for slug, (title, desc, body) in pages.items():
        url = f"{base_url}/{slug}"
        (site_dir / f"{slug}.html").write_text(f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - 全球衝擊雷達</title>
    <meta name="description" content="{desc}">
    <link rel="stylesheet" href="/assets/style.css">
    <link rel="canonical" href="{url}">
</head>
<body>
    <div class="container">
        {body}
        <footer><p>全球衝擊雷達 · 智慧應用情報站 · 內容由 AI 自動整理，僅供參考，非投資建議</p></footer>
    </div>
</body>
</html>
""", encoding='utf-8')


def add_site_nav(site_dir: Path):
    """所有頁面頂端加同一組導覽。"""
    nav = '<nav class="site-nav" aria-label="網站導覽"><a href="/">首頁</a><a href="/#deep">深度分析</a><a href="/trend/">新趨勢</a><a href="/etf-calendar/">ETF 除息行事曆</a><a href="/about">關於</a><a href="/privacy">隱私權政策</a></nav>'
    for f in site_dir.rglob('*.html'):
        t = f.read_text(encoding='utf-8')
        if 'class="site-nav"' not in t:
            t = re.sub(r'(<div class="container[^"]*">)', lambda m: m.group(1) + '\n        ' + nav, t, count=1)
            f.write_text(t, encoding='utf-8')


def logo_png(n: int = 512) -> bytes:
    """JSON-LD publisher.logo 用的雷達圖樣（純標準庫產生、內容固定，不會每次重建都改檔）。"""
    import struct, zlib
    c, rows = (n - 1) / 2, bytearray()
    for y in range(n):
        rows.append(0)
        for x in range(n):
            d = ((x - c) ** 2 + (y - c) ** 2) ** 0.5 / n
            on = d < 0.06 or any(abs(d - r) < 0.012 for r in (0.16, 0.28, 0.40))
            rows += b"\x7d\xd3\xfc" if on else b"\x0f\x17\x2a"
    chunk = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


def copy_assets(date_str: str):
    """複製圖片等靜態資源到 site/assets/"""
    assets_dir = SITE_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # CSS
    (assets_dir / "style.css").write_text(CSS, encoding='utf-8')
    (assets_dir / "logo.png").write_bytes(logo_png())

    # 當日圖片
    src_img = RADAR_DIR / date_str / "fb_main.png"
    dst_img = assets_dir / "fb_main.png"
    if src_img.exists():
        shutil.copy2(src_img, dst_img)

    # 複製所有歷史圖片（避免連結失效）
    for date_dir in RADAR_DIR.iterdir():
        if date_dir.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', date_dir.name):
            for img in date_dir.glob("fb_main.png"):
                dst = assets_dir / f"fb_main_{date_dir.name}.png"
                if not dst.exists():
                    shutil.copy2(img, dst)


def build_static_site():
    """主建置函數"""
    STOCK_NAME_TO_CODE = {}  # 股票代號 -> 名稱對照
    # 保留 .git 目錄（如果存在）
    git_backup = None
    if SITE_DIR.exists():
        git_src = SITE_DIR / ".git"
        if git_src.exists():
            import tempfile
            git_backup = tempfile.mkdtemp(prefix="git_backup_")
            shutil.move(str(git_src), os.path.join(git_backup, ".git"))

    # 2026-12-22：docs/、video/ 是人工維護的文件與影片程式（同一 repo），整個站台清掉重建會把它們一併刪除並被 git add . 推上去
    # （這就是 docs/video 反覆被洗掉的根因）。先搬開、重建後原樣放回。
    _keep = {}
    for _n in ("docs", "video", "etf-calendar", "wrangler.jsonc", "worker.js", ".assetsignore"):   # 2026-12-26：免費名單磁鐵 ETF 除息行事曆（claude-a1 產生並推 repo）
        _src = SITE_DIR / _n
        if _src.exists():
            import tempfile as _tf
            _tmp = _tf.mkdtemp(prefix="site_keep_"); shutil.move(str(_src), os.path.join(_tmp, _n)); _keep[_n] = _tmp

    # 清理並建立 site 目錄
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir(parents=True)
    for _n, _tmp in _keep.items():
        shutil.move(os.path.join(_tmp, _n), str(SITE_DIR / _n)); shutil.rmtree(_tmp, ignore_errors=True)

    # 恢復 .git 目錄
    if git_backup:
        git_dst = SITE_DIR / ".git"
        shutil.move(os.path.join(git_backup, ".git"), str(git_dst))
        shutil.rmtree(git_backup, ignore_errors=True)

    # 掃描所有日期資料夾，先解析所有報告建立索引
    dates = []
    all_reports = {}
    tag_pages = defaultdict(list)      # tag -> [dates]
    stock_pages = defaultdict(list)    # stock code -> [dates]
    deep_dates = []                    # 深度版日期
    
    for date_dir in RADAR_DIR.iterdir():
        if date_dir.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', date_dir.name):
            report_path = date_dir / "04_final.txt"
            if report_path.exists():
                d = date_dir.name
                dates.append(d)
                text = report_path.read_text(encoding='utf-8')
                data = parse_report(text, d)
                all_reports[d] = data
                
                # 建立標籤索引
                for e in data.get('events', []):
                    tags = extract_tags(text, [e])
                    for tag in tags:
                        if tag.isdigit() and len(tag) in (4, 5):
                            code = tag
                            stock_pages[code].append(d)
                            # 記錄股票名稱對照
                            for stock in e.get('benefits', []) + e.get('harms', []):
                                if stock.get('code') == code:
                                    STOCK_NAME_TO_CODE[code] = stock.get('name', code)
                        else:
                            tag_pages[tag].append(d)
            
            # 檢查深度版
            deep_path = date_dir / f"{date_dir.name}-deep.txt"
            if deep_path.exists():
                deep_dates.append(date_dir.name)

    # 薄內容頁（無事件或只有降級／佔位標題）：noindex 並不進 sitemap
    thin_dates = {d for d in dates if is_thin_report(all_reports.get(d, {}))}
    # 報告開頭幾乎無中文（模型輸出英文思考稿等）也視為薄頁
    for d in dates:
        _head = (RADAR_DIR / d / "04_final.txt").read_text(encoding='utf-8')[:300]
        if len(re.findall(r'[\u4e00-\u9fff]', _head)) < 30:
            thin_dates.add(d)

    # 複製靜態資源
    latest_date = max(dates) if dates else datetime.now().strftime("%Y-%m-%d")
    copy_assets(latest_date)

    # 產生每日頁面（傳入 all_reports 以支援相關推薦）
    for d in dates:
        report_path = RADAR_DIR / d / "04_final.txt"
        text = report_path.read_text(encoding='utf-8')
        html = build_daily_page(d, text, all_reports)
        (SITE_DIR / f"{d}.html").write_text(html, encoding='utf-8')

    # 產生深度版連結頁（首頁顯示用）
    deep_dir = SITE_DIR / "deep"
    if deep_dir.exists():
        shutil.rmtree(deep_dir)
    deep_dir.mkdir(parents=True)
    # 深度版 HTML 已由 deep_analyzer.py 產生在各日期資料夾，複製過去並重命名
    import glob
    for deep_html in glob.glob(str(RADAR_DIR / "*" / "*-deep.html")):
        fname = os.path.basename(deep_html)
        # 重命名：2026-08-25-deep.html -> 2026-08-25.html
        new_fname = fname.replace("-deep.html", ".html")
        _t = Path(deep_html).read_text(encoding='utf-8')
        _t = re.sub(r'<a href="/stock/(\d+)\.html" class="stock-ref">(\d+)</a>',
                    lambda m: m.group(0) if m.group(1) in stock_pages else m.group(2), _t)
        _slugs = {slugify_tag(_x) for _x in tag_pages}
        def _fix_tag(m, _slugs=_slugs):
            if m.group(1) in _slugs:
                return m.group(0)
            _alt = slugify_tag(m.group(2))
            if _alt in _slugs:
                return f'<a href="/tag/{_alt}" class="tag-link">{m.group(2)}</a>'
            return m.group(2)
        _t = re.sub(r'<a href="/tag/([^"]+)" class="tag-link">([^<]*)</a>', _fix_tag, _t)
        _day = new_fname[:-len('.html')]
        _t = clean_deep_titles(_t, all_reports.get(_day, {}).get('events', []))
        _t = unify_deep_page(_t)
        (deep_dir / new_fname).write_text(_t, encoding='utf-8')
        _dp = SITE_DIR / new_fname
        if _dp.exists():
            _dh = _dp.read_text(encoding='utf-8')
            if f'/deep/{new_fname}' not in _dh:
                _dh = _dh.replace('<p><a href="/">返回首頁</a></p>',
                                  f'<p><a href="/deep/{new_fname}" class="tag-link">閱讀深度分析版 →</a></p>\n            <p><a href="/">返回首頁</a></p>', 1)
                _dp.write_text(_dh, encoding='utf-8')

    # 產生標籤聚合頁
    tag_dir = SITE_DIR / "tag"
    tag_dir.mkdir(parents=True, exist_ok=True)
    for tag, tag_dates in tag_pages.items():
        html = build_tag_page(tag, tag_dates, all_reports)
        safe_tag = slugify_tag(tag)
        (tag_dir / f"{safe_tag}.html").write_text(html, encoding='utf-8')

    # 產生個股聚合頁
    stock_dir = SITE_DIR / "stock"
    stock_dir.mkdir(parents=True, exist_ok=True)
    for code, code_dates in stock_pages.items():
        html = build_stock_page(code, code_dates, all_reports, STOCK_NAME_TO_CODE)
        (stock_dir / f"{code}.html").write_text(html, encoding='utf-8')

    # 新趨勢頁（/trend/）：失敗只略過這一塊，不影響晨報／深度版建置
    trend_dates = []
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import importlib, trend_page
        importlib.reload(trend_page)
        trend_dates = trend_page.build_trend_pages(SITE_DIR)
        print(f"   新趨勢頁：{len(trend_dates)} 篇")
    except Exception as _e:
        print(f"⚠️ 新趨勢頁略過（{type(_e).__name__}: {_e}）")
        shutil.rmtree(SITE_DIR / 'trend', ignore_errors=True)
        trend_dates = []

    # 產生首頁
    index_html = build_index_page(dates, all_reports, tag_pages, deep_dates)
    (SITE_DIR / "index.html").write_text(index_html, encoding='utf-8')

    # 產生 sitemap.xml
    base_url = "https://impact-radar.mingeliu.workers.dev"
    sitemap_xml = build_sitemap(dates, tag_pages, stock_pages, base_url, deep_dates, thin_dates, trend_dates)
    (SITE_DIR / "sitemap.xml").write_text(sitemap_xml, encoding='utf-8')

    build_legal_pages(SITE_DIR, base_url)
    add_site_nav(SITE_DIR)
    seo_postprocess(SITE_DIR, base_url, thin_dates)

    # 產生 robots.txt
    robots_txt = build_robots_txt(base_url)
    (SITE_DIR / "robots.txt").write_text(robots_txt, encoding='utf-8')

    print(f"✅ 靜態站建置完成：{SITE_DIR}")
    print(f"   頁面數：{len(dates)} 篇報告 + 首頁 + {len(tag_pages)} 標籤頁 + {len(stock_pages)} 個股頁 + {len(deep_dates)} 深度版")
    print(f"   最新：{latest_date}.html")
    print(f"   Sitemap: {len(dates) + len(tag_pages) + len(stock_pages) + len(deep_dates) + 1} URLs")

    # Google Sitemap ping 端點已於 2023/06 棄用
    # 改為：在 Search Console 提交 sitemap 後，Google 會定期自動抓取
    # 此處不再發送 ping，避免產生錯誤日誌
    print(f"   ℹ️  Sitemap 已更新：{base_url}/sitemap.xml（Google 會定期自動抓取）")

    return SITE_DIR


if __name__ == "__main__":
    build_static_site()