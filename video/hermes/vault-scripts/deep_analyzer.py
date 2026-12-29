#!/usr/bin/env python3
"""
深度分析生成器 - 獨立於主 pipeline
讀取 04_final.txt，每個事件擴寫為 1500+ 字深度版
輸出：{date}-deep.html、/deep/ 目錄
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys
import os
import re
import json
import ssl
import urllib.request
from datetime import datetime
from pathlib import Path

# ═══════════════════════════════════════════════════════
# 設定
# ═══════════════════════════════════════════════════════
TODAY = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
ARCHIVE = f"/home/HERMES_USER/my_knowledge_vault/global_impact_radar/{TODAY}"
INPUT_FILE = os.path.join(ARCHIVE, "04_final.txt")
OUTPUT_DEEP = os.path.join(ARCHIVE, f"{TODAY}-deep.txt")
OUTPUT_HTML = os.path.join(ARCHIVE, f"{TODAY}-deep.html")  # 輸出到日期資料夾，build 時再複製

# SSL
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
CTX.load_default_certs()

# 讀取 .env
ENV = {}
env_path = os.path.expanduser("~/.env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                ENV[k] = v.strip()
                os.environ[k] = v.strip()

# NVIDIA NIM 免費 API（meta/llama-3.1-8b-instruct 等）
NIM_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
NIM_TOKEN = ENV.get("HERMES_LLM_TOKEN", "")  # 直接用現有的 Hermes LLM token
NIM_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"  # 推理模型，目前 NIM 唯一可用模型

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def nim_call(system_msg, user_msg, max_tokens=15000, timeout=120, min_length=500, max_retries=3):
    """2026-12-09：改走共用守門 llm_guard.chat（串行化、退避+jitter、熔斷、主模型→DeepSeek fallback）。
    llm_guard 不可用時退回原本的單模型實作（_nim_call_legacy）。"""
    try:
        import llm_guard
    except Exception:
        return _nim_call_legacy(system_msg, user_msg, max_tokens, timeout, min_length, max_retries)
    if not llm_guard.chain_from_env():
        return _nim_call_legacy(system_msg, user_msg, max_tokens, timeout, min_length, max_retries)
    return llm_guard.chat(system_msg, user_msg, max_tokens=max_tokens, timeout=timeout,
                          min_length=min_length, max_retries=max_retries, label="deep")


def _nim_call_legacy(system_msg, user_msg, max_tokens=15000, timeout=120, min_length=500, max_retries=3):
    """呼叫 NVIDIA NIM API（OpenAI 相容格式），支援重試機制"""
    if not NIM_TOKEN:
        log("HERMES_LLM_TOKEN 未設定")
        return None
    
    for attempt in range(max_retries):
        payload = {
            "model": NIM_MODEL,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg}
            ],
            "max_tokens": max_tokens,
            "temperature": 0.3,
            "stream": True
        }
        
        req = urllib.request.Request(
            NIM_URL,
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {NIM_TOKEN}",
                "Content-Type": "application/json"
            },
            method="POST"
        )
        
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                full = ""
                for line in r:
                    line = line.decode("utf-8").strip()
                    if not line.startswith("data: "):
                        continue
                    payload_str = line[6:]
                    if payload_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(payload_str)
                        choices = chunk.get("choices", [])
                        if choices and len(choices) > 0:
                            delta = choices[0].get("delta", {}).get("content", "")
                            if delta:
                                full += delta
                    except json.JSONDecodeError:
                        pass
                
                if full and len(full) >= min_length:
                    return full
                elif full:
                    log(f"NIM 回應過短（{len(full)} 字，需 ≥{min_length}），重試 {attempt+1}/{max_retries}")
                else:
                    log(f"NIM 回應為空，重試 {attempt+1}/{max_retries}")
                    
        except Exception as e:
            log(f"NIM API 呼叫失敗：{e}，重試 {attempt+1}/{max_retries}")
        
        # 指數退避
        if attempt < max_retries - 1:
            wait_time = 5 * (2 ** attempt)
            log(f"等待 {wait_time}s 後重試...")
            import time
            time.sleep(wait_time)
    
    log(f"NIM API 重試 {max_retries} 次仍失敗")
    return None


DEEP_SYSTEM_PROMPT = """你是全球衝擊雷達資深分析師，專精「全球重大新聞 → 台灣供應鏈/個股傳導」的深度推演。

【輸出目標】：單一事件產出 1,500+ 字繁體中文深度分析，供付費訂閱者閱讀。

【結構要求】（每個區塊必須有標題，字數分配參考）：
1. 事件背景與核心衝擊（約 200 字）：新聞原始內容、為什麼這件事重要、全球影響範圍
2. 傳導路徑圖解（4-5 行，格式見輸出格式）：新聞 → 全球巨頭 → 台灣供應鏈上中下游 → 終端品牌 → 個股，層層拆解
3. 受益股深度剖析（約 400 字）：每檔受益股獨立段落（首行格式見輸出格式），包含具體業務切入點、營收關聯程度（定性描述）、時間窗、風險提示
4. 受害股深度剖析（約 300 字）：同樣結構，說明被替代/擠壓的具體機制
5. 產業鏈重組與關鍵變數（約 200 字）：未來 6-18 個月關鍵觀察點、政策/技術/需求三大變數
6. 操作建議與時序（約 100 字）：短/中/長期部署建議、停損/停利參考

【寫作鐵律】：
- 繁體中文、口語化、像資深業內人跟朋友喝咖啡聊天
- 數字誠信（最高優先）：只能使用事件原文或輸入資料中出現的數字；沒有就用定性描述，禁止自行編造百分比、營收佔比、金額、用戶數、日期
- 不得寫出新聞來源、網址或媒體名稱（來源由系統另行附上）
- 標題行為一句話標題：完整一句、約 12-25 字、不加刪節號、不截斷
- 必須點出具體公司、具體產品線、具體供應鏈關係（台積電 CoWoS、聯發科天璣 9300、鴻海 AI 伺服器母板等）
- 禁止空話：「持續觀察」、「有待追蹤」、「值得關注」、「利多利空參半」
- 禁止 Markdown、禁止 LaTeX、禁止 $ \\ / % 等符號
- 股票格式：公司簡稱 代號（例：台積電 2330），代號必須 4 碼且為真實上市櫃

【輸出格式】（直接輸出以下結構，不要額外說明，標題行務必填入事件實際標題；版式固定，網頁會依此排版）：
=== 事件標題 ===
[事件實際中文標題，如：微軟圖片編輯軟體隱藏水印]

=== 30秒重點 ===
結論：[一句話，40 字內，講清楚這件事誰受益、誰受害]
受益：[公司簡稱 代號、公司簡稱 代號]
受害：[公司簡稱 代號、公司簡稱 代號；沒有就寫「無」]
時間窗：[一句話：短線與中期各看什麼]
關鍵變數：[一句話：最關鍵的一個觀察點]

=== 背景與核心衝擊 ===
[內容]

=== 傳導路徑圖解 ===
[4 到 5 行，由新聞源頭依序走到個股；每行格式「環節名稱：一句話說明」（名稱 12 字內、說明 50 字內），不要編號、不要空行]

=== 受益股深度剖析 ===
[每檔一段，段與段之間空一行；每段第一行固定為「公司簡稱 代號｜一句話判斷（20 字內）」，第二行起寫內文]

=== 受害股深度剖析 ===
[格式同上]

=== 產業鏈重組與關鍵變數 ===
[內容]

=== 操作建議與時序 ===
[內容]"""


def parse_04_final(filepath):
    """解析 04_final.txt，回傳 events list，每個 event 是 dict（單一事件格式）"""
    with open(filepath, encoding="utf-8") as f:
        content = f.read()
    
    # 檢查是否為 fallback 降級報告（LLM 全失敗時產生）
    if "服務降級通知" in content and "核心影響：全球衝擊雷達今日的 AI 分析服務全部失敗" in content:
        log("偵測到 04_final.txt 為 fallback 降級報告，嘗試回退讀取 01_draft.txt")
        # 嘗試讀取 01_draft.txt 作為備用來源
        draft_path = filepath.replace("04_final.txt", "01_draft.txt")
        if os.path.exists(draft_path):
            with open(draft_path, encoding="utf-8") as f:
                draft_content = f.read()
            # 確認 01_draft.txt 不是 fallback
            if not ("服務降級通知" in draft_content and "核心影響：全球衝擊雷達今日的 AI 分析服務全部失敗" in draft_content):
                log("使用 01_draft.txt 作為深度分析輸入來源")
                content = draft_content
            else:
                log("01_draft.txt 也是 fallback，不生成深度版")
                return None
        else:
            log("找不到 01_draft.txt，不生成深度版")
            return None
    
    # 2026-12-27 人工定稿事件不做深度版（LLM 擴寫會生出未查證個股）；沒有其他事件就整日略過
    try:
        sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/global_impact_radar/library/analysis/harnesses/event-selection/harness/scripts")
        import manual_events
        content = manual_events.strip_reviewed(content, TODAY)
    except Exception as e:
        log(f"[manual] 檢查失敗，不生成深度版：{e}")
        return None
    if not content.strip():
        log("當日只有人工定稿事件，不生成深度版")
        return None

    # 單一事件格式：整個檔案就是一個事件，第一行為標題
    events = []
    lines = content.strip().split('\n')
    # 標題 = 第一行（若以羅馬數字開頭則移除前綴）
    title = lines[0].strip()
    title = re.sub(r'^I{1,3}V?\.\s*', '', title).strip()
    event = {"title": title, "raw": content.strip()}
    
    # 提取受益股、受害股
    benefit_match = re.search(r'受益股：\n(.+?)(?=\n\n受害股：|\n\n核心影響：)', content, re.DOTALL)
    if benefit_match:
        stocks = re.findall(r'• (.+?)(?:（現價 NT \d+）)?', benefit_match.group(1))
        event["benefits"] = [s.strip() for s in stocks if s.strip()]
    
    harm_match = re.search(r'受害股：\n(.+?)(?=\n\n核心影響：)', content, re.DOTALL)
    if harm_match:
        stocks = re.findall(r'• (.+?)(?:（現價 NT \d+）)?', harm_match.group(1))
        event["harms"] = [s.strip() for s in stocks if s.strip()]
       
    events.append(event)
    return events


def guard_deep_title(event, analysis, date_str):
    """深度版標題守門（2026-12-08）：共用晨間版 build_static_site 的 _title_ok / derive_title。
    標題與 04_final 的摘要／核心影響不一致（機翻錯置）時，改由內容推導。
    只動標題：回傳 (event, analysis)；任何例外都原樣回傳，不影響深度版生成。"""
    try:
        sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
        import build_static_site as bss
        raw = event.get("raw", "")
        if not re.match(r"^\s*[IVX]+\.\s", raw):
            raw = "I. " + raw.lstrip()  # parse_report 需要羅馬數字前綴（單事件檔沒有）
        parsed = bss.parse_report(raw, date_str).get("events") or []
        if not parsed or not (parsed[0].get("summary") or "").strip():
            log("[TITLE] 無法解析 04_final 摘要，標題維持原樣")
            return event, analysis
        ref = parsed[0]
        lines = analysis.split("\n")
        idx = next((i for i, l in enumerate(lines) if l.strip().startswith("===") and "事件標題" in l), None)
        cur = ""
        tidx = None
        if idx is not None:
            for j in range(idx + 1, len(lines)):
                if lines[j].strip():
                    cur, tidx = lines[j].strip(), j
                    break
        cur = cur or re.sub(r"^[IVX]+\.\s*", "", event.get("title", "")).strip()
        if bss._title_ok(cur, ref):
            return event, analysis
        new = bss.derive_title(ref)
        log(f"[TITLE] 深度版標題與內容不一致，改由內容推導：「{cur}」→「{new}」")
        if tidx is not None:
            lines[tidx] = new
            analysis = "\n".join(lines)
        event = {**event, "title": new}
    except Exception as e:
        log(f"[WARN] 深度版標題守門失敗（標題維持原樣）：{e}")
    return event, analysis


def build_deep_prompt(event, all_events_text):
    """為單一事件建構深度分析 prompt"""
    benefit_stocks = ", ".join(event.get("benefits", []))
    harm_stocks = ", ".join(event.get("harms", []))
    # 移除羅馬數字前綴：I. II. III.
    event_title = re.sub(r'^I{1,3}V?\.\s*', '', event["title"]).strip()
    
    return f"""請針對以下事件產出 1500+ 字深度分析：

【事件標題】：{event_title}
【完整原始分析】：
{event["raw"]}

【已識別受益股】：{benefit_stocks or "無"}
【已識別受害股】：{harm_stocks or "無"}

【其他同期事件脈絡】（僅供參考交叉驗證，勿直接複製）：
{all_events_text[:2000]}

請嚴格按照系統提示詞的結構與字數要求產出，特別注意「=== 事件標題 ===" 區塊務必只填入事件標題純文字：「{event_title}」，不要包含任何編號或前綴。"""


def generate_deep_analysis(event, all_events_text):
    """呼叫 LLM 產出單一事件深度分析"""
    user_prompt = build_deep_prompt(event, all_events_text)
    return nim_call(DEEP_SYSTEM_PROMPT, user_prompt, max_tokens=15000, timeout=300, min_length=500, max_retries=3)


def parse_deep_output(text):
    """解析深度分析輸出，回傳結構化 dict"""
    sections = {}
    current_section = None
    current_content = []
    
    for line in text.split('\n'):
        # 支援 === 標題 === 和 ### 標題 === 兩種格式
        if (line.startswith('===') and line.endswith('===')) or (line.startswith('###') and line.endswith('===')):
            if current_section:
                sections[current_section] = '\n'.join(current_content).strip()
            # 移除前綴符號
            current_section = line.strip('=# ').strip()
            current_content = []
        else:
            current_content.append(line)
    
    if current_section:
        sections[current_section] = '\n'.join(current_content).strip()
    
    return sections


def build_json_ld_deep_article(data: dict, url: str) -> str:
    """產生深度版 Article JSON-LD"""
    first_title = data['events'][0].get('title', '全球重大新聞') if data['events'] else '全球重大新聞'
    article = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": f"全球衝擊雷達深度版 - {data['date']} 晨間快報",
        "description": f"{first_title} 等事件完整深度解析。含傳導路徑、受益受害股深度剖析、產業鏈重組與操作建議。",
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
        },
        "isPartOf": {
            "@type": "WebSite",
            "name": "全球衝擊雷達",
            "url": "https://impact-radar.mingeliu.workers.dev/"
        }
    }
    return json.dumps(article, ensure_ascii=False)


def build_json_ld_breadcrumb_deep(date: str) -> str:
    """產生深度版 BreadcrumbList JSON-LD"""
    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": "https://impact-radar.mingeliu.workers.dev/"},
            {"@type": "ListItem", "position": 2, "name": f"{date} 晨間快報", "item": f"https://impact-radar.mingeliu.workers.dev/{date}.html"},
            {"@type": "ListItem", "position": 3, "name": "深度版", "item": f"https://impact-radar.mingeliu.workers.dev/deep/{date}.html"}
        ]
    }
    return json.dumps(breadcrumb, ensure_ascii=False)


def linkify_stock_codes(text: str) -> str:
    """將文字中的 4 碼股票代號自動連結到 /stock/xxxx.html"""
    import re
    # 匹配 4 碼數字（股票代號），避免匹配年份、價格等
    def replace_code(match):
        code = match.group(0)
        if re.fullmatch(r'(19|20)\d{2}', code):  # 年份不是股票代號
            return code
        # 排除年份 (20xx)、價格 (NT 開頭)、百分比等
        context_before = text[max(0, match.start()-10):match.start()]
        if re.search(r'(NT\s*|20\d{2}|%)', context_before):
            return code
        return f'<a href="/stock/{code}.html" class="stock-ref">{code}</a>'
    
    # 先保護已經是連結的代號
    text = re.sub(r'(?<!>)(\b\d{4}\b)(?!</a>)', replace_code, text)
    return text


def extract_event_tags_from_analysis(analysis: str, events: list, event_idx: int) -> list:
    """從深度分析內容提取該事件的標籤（產業 + 個股）"""
    tags = set()
    
    # 從對應的原始事件提取個股代號
    import re as _re
    if events and event_idx < len(events):
        event = events[event_idx]
        for stock in event.get('benefits', []) + event.get('harms', []):
            # 相容兩種格式：dict（含 code 欄位）或 str（如「公司簡稱 2330」）
            if isinstance(stock, dict):
                code = stock.get('code', '')
            else:
                m = _re.search(r'\b(\d{4})\b', str(stock))
                code = m.group(1) if m else ''
            if code and code.isdigit() and len(code) in (4, 5):
                tags.add(code)
    
    # 從分析文字提取產業關鍵字
    industry_keywords_map = {
        'AI': ['AI', '人工智慧', '大型語言模型', 'LLM', '生成式AI', '晶片', 'GPU', 'H100', 'B100', 'Blackwell'],
        '半導體': ['半導體', '晶圓', '封測', '台積電', '聯發科', 'CoWoS', '先進封裝', '光罩', '光阻'],
        '生技醫療': ['生技', '醫療', '藥', '疫苗', '基因', '細胞治療', '醫院', '健保'],
        '綠能': ['綠能', '太陽能', '風電', '電動車', 'EUV', '儲能', '電池', '充電'],
        '資安': ['資安', '網路安全', '加密', '零信任', '滲透測試', '勒索軟體', '駭客'],
        '雲端': ['雲端', '資料中心', '伺服器', 'CDN', '邊緣運算', '雲服務', 'AWS', 'Azure', 'GCP'],
        '通訊': ['5G', '6G', '通訊', '基地台', '衛星通訊', '光纖', '低軌衛星'],
        '金融科技': ['金融科技', '區塊鏈', '加密貨幣', 'DeFi', '數位帳戶', '行動支付'],
        '面板': ['面板', 'OLED', 'MicroLED', 'MiniLED', '顯示器', '電視面板', '筆電面板'],
        '電動車': ['電動車', 'Tesla', '車用電子', '車載晶片', '自駕', 'ADAS', '車聯網'],
        '傳產': ['鋼鐵', '水泥', '紡織', '造紙', '塑膠', '化工', '航運', '航運'],
    }
    
    for industry, keywords in industry_keywords_map.items():
        for kw in keywords:
            if kw in analysis:
                tags.add(industry)
                break
    
    return sorted(tags)


def build_deep_html_legacy(date, deep_analyses, events=None):
    """產出深度版 HTML 頁面（含 JSON-LD、內部連結、標籤、目錄導航）"""
    meta_desc = f"{date} 深度版報告 - 三大全球衝擊事件完整深度解析，含傳導路徑、受益受害股深度剖析、產業鏈重組與操作建議"
    canonical_url = f"https://impact-radar.mingeliu.workers.dev/deep/{date}.html"
    
    # 載入原版報告資料以產生 JSON-LD
    import json as json_mod
    report_data = {"date": date, "events": events or []}
    json_ld_article = build_json_ld_deep_article(report_data, canonical_url)
    json_ld_breadcrumb = build_json_ld_breadcrumb_deep(date)
    
    # 收集所有事件的標籤
    all_event_tags = []
    for i, analysis in enumerate(deep_analyses):
        tags = extract_event_tags_from_analysis(analysis, events or [], i)
        all_event_tags.append(tags)
    
    # 合併所有標籤
    all_tags = set()
    for tags in all_event_tags:
        all_tags.update(tags)
    all_tags = sorted(all_tags)
    
    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>全球衝擊雷達深度版 - {date}</title>
    <meta name="description" content="{meta_desc}">
    <meta name="keywords" content="深度分析,台股,供應鏈,受益股,受害股,投資策略,{','.join(all_tags[:10])}">
    <link rel="canonical" href="{canonical_url}">
    
    <!-- JSON-LD Structured Data -->
    <script type="application/ld+json">{json_ld_article}</script>
    <script type="application/ld+json">{json_ld_breadcrumb}</script>
    
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang TC", "Microsoft JhengHei", sans-serif; line-height: 1.8; max-width: 900px; margin: 0 auto; padding: 20px; color: #1f2937; }}
        h1 {{ font-size: 1.8rem; border-bottom: 3px solid #3b82f6; padding-bottom: 10px; }}
        h2 {{ font-size: 1.4rem; color: #1e40af; margin-top: 2.5rem; padding-bottom: 5px; border-bottom: 1px solid #e5e7eb; }}
        h3 {{ font-size: 1.1rem; color: #374151; margin-top: 1.5rem; }}
        .meta {{ color: #6b7280; font-size: 0.9rem; margin-bottom: 2rem; }}
        .section {{ margin-bottom: 2rem; }}
        .back-link {{ display: inline-block; margin-bottom: 1.5rem; color: #3b82f6; text-decoration: none; }}
        .back-link:hover {{ text-decoration: underline; }}
        .stock-ref {{ background: #eff6ff; padding: 2px 6px; border-radius: 4px; font-family: monospace; color: #1e40af; text-decoration: none; }}
        .stock-ref:hover {{ background: #dbeafe; text-decoration: underline; }}
        .disclaimer {{ margin-top: 3rem; padding: 1rem; background: #fef3c7; border-radius: 8px; font-size: 0.85rem; color: #92400e; }}
        
        /* 目錄導航 - 不固定，隨頁面滾動 */
        .toc {{ 
            background: #f8fafc; border: 1px solid #e2e8f0; 
            border-radius: 8px; padding: 1rem; margin-bottom: 2rem;
            font-size: 0.9rem;
        }}
        .toc h3 {{ margin: 0 0 0.5rem 0; font-size: 1rem; color: #1e40af; }}
        .toc ul {{ margin: 0; padding-left: 1.2rem; }}
        .toc li {{ margin: 0.3rem 0; }}
        .toc a {{ color: #3b82f6; text-decoration: none; }}
        .toc a:hover {{ text-decoration: underline; }}
        .toc .toc-event {{ font-weight: 600; margin-top: 0.5rem; }}
        .toc .toc-section {{ margin-left: 1rem; font-size: 0.85rem; color: #4b5563; }}
        
        /* 相關標籤 */
        .tags-section {{ margin-top: 3rem; padding-top: 2rem; border-top: 1px solid #e5e7eb; }}
        .tags-section h3 {{ font-size: 1.1rem; color: #374151; margin-bottom: 1rem; }}
        .tag-link {{ 
            display: inline-block; margin: 0.3rem 0.3rem 0.3rem 0; 
            padding: 0.3rem 0.8rem; background: #eff6ff; 
            color: #1e40af; border-radius: 9999px; 
            text-decoration: none; font-size: 0.85rem;
        }}
        .tag-link:hover {{ background: #dbeafe; }}
    </style>
</head>
<body>
    <a href="/{date}.html" class="back-link">← 返回快訊版</a>
    <h1>全球衝擊雷達 深度版</h1>
    <p class="meta">{date} 晨間快報 · 深度分析版 · 每日 03:00 更新</p>
    
    <!-- 目錄導航 -->
    <nav class="toc" aria-label="文章目錄">
        <h3>📑 本文目錄</h3>
        <ul id="toc-list"></ul>
    </nav>
"""
    
    # 建構目錄項目
    toc_items = []
    for i, analysis in enumerate(deep_analyses):
        sections = parse_deep_output(analysis)
        event_title = sections.get('事件標題', '')
        if not event_title and events and i < len(events):
            raw_title = events[i].get('title', '')
            import re
            event_title = re.sub(r'^[IVX]+\.\s*', '', raw_title)
        if not event_title:
            event_title = f"事件 {i+1}"
        
        event_id = f"event-{i+1}"
        roman_numerals = ["I", "II", "III", "IV", "V"]
        # 僅多事件時加羅馬數字編號（與快訊版一致）
        prefix = f"{roman_numerals[i]}. " if len(deep_analyses) > 1 else ""
        toc_items.append(f'<li class="toc-event"><a href="#{event_id}">{prefix}{event_title}</a></li>')
        
        for section_name in ['背景與核心衝擊', '傳導路徑圖解', '受益股深度剖析', '受害股深度剖析', '產業鏈重組與關鍵變數', '操作建議與時序']:
            content = sections.get(section_name, '')
            if content:
                section_id = f"event-{i+1}-{section_name}"
                toc_items.append(f'<li class="toc-section"><a href="#{section_id}">└ {section_name}</a></li>')
    
    html += f"""
    <script>
        document.addEventListener('DOMContentLoaded', function() {{
            var tocList = document.getElementById('toc-list');
            tocList.innerHTML = `{chr(10).join(toc_items)}`;
        }});
    </script>
"""
    
    for i, analysis in enumerate(deep_analyses):
        sections = parse_deep_output(analysis)
        event_title = sections.get('事件標題', '')
        if not event_title and events and i < len(events):
            raw_title = events[i].get('title', '')
            import re
            event_title = re.sub(r'^[IVX]+\.\s*', '', raw_title)
        if not event_title:
            event_title = f"事件 {i+1}"
        
        event_id = f"event-{i+1}"
        roman_numerals = ["I", "II", "III", "IV", "V"]
        # 僅多事件時加羅馬數字編號（與快訊版一致）
        prefix = f"{roman_numerals[i]}. " if len(deep_analyses) > 1 else ""
        html += f"""
<hr style="margin: 3rem 0;">
<h2 id="{event_id}">{prefix}{event_title}</h2>
"""
        for section_name in ['背景與核心衝擊', '傳導路徑圖解', '受益股深度剖析', '受害股深度剖析', '產業鏈重組與關鍵變數', '操作建議與時序']:
            content = sections.get(section_name, '')
            if content:
                # 自動連結股票代號
                content = linkify_stock_codes(content)
                section_id = f"event-{i+1}-{section_name}"
                html += f"""
    <div class="section" id="{section_id}">
        <h3>{section_name}</h3>
        <div>{content.replace(chr(10), '<br>')}</div>
    </div>
"""
    
    # 相關標籤區塊
    if all_tags:
        tag_links = ''.join(f'<a href="/tag/{slugify_tag(tag)}.html" class="tag-link">{tag}</a>' for tag in all_tags)
        html += f"""
    <div class="tags-section">
        <h3>相關標籤</h3>
        <div>{tag_links}</div>
    </div>
"""
    
    html += """
    <div class="disclaimer">
        <strong>免責聲明</strong><br>
        本內容僅供參考，不構成投資建議。股市有風險，投資需謹慎。所有分析基於公開資訊與邏輯推演，不保證準確性。決策前請自行評估風險承受度。
    </div>
</body>
</html>"""
    return html


def build_deep_html(date, deep_analyses, events=None):
    """深度版 HTML：先用 v2 版式（deep_layout.py，重點先行）；任何例外或結構驗證失敗，退回 legacy 版式。"""
    try:
        sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
        import importlib, deep_layout
        importlib.reload(deep_layout)
        H = {k: globals()[k] for k in ("build_json_ld_deep_article", "build_json_ld_breadcrumb_deep",
                                       "extract_event_tags_from_analysis", "parse_deep_output",
                                       "linkify_stock_codes", "slugify_tag")}
        return deep_layout.build(date, deep_analyses, events or [], H)
    except Exception as e:
        log(f"  [WARN] 深度版 v2 版式失敗，退回 legacy 版式：{type(e).__name__}: {e}")
        return build_deep_html_legacy(date, deep_analyses, events)


# 從 build_static_site 引入 slugify_tag
sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
from build_static_site import slugify_tag


def main():
    log(f"=== 深度分析生成器啟動：{TODAY} ===")

    if not os.path.exists(INPUT_FILE):
        log(f"找不到輸入檔：{INPUT_FILE}")
        sys.exit(1)
    
    # 解析原始報告
    events = parse_04_final(INPUT_FILE)
    
    # 若回傳 None（fallback 降級報告），直接退出，不生成深度版、不部署
    if events is None:
        log("=== 深度分析生成器結束（略過 fallback 內容）===")
        sys.exit(0)
    
    log(f"解析到 {len(events)} 個事件")
    
    # 只處理第一則事件
    if events:
        events = events[:1]
        log("僅保留第一則事件進行深度分析")
    
    # 合併所有事件文字供交叉參考
    all_events_text = "\n\n".join([e["raw"] for e in events])
    
    # 逐事件生成深度分析
    deep_analyses = []
    for i, event in enumerate(events, 1):
        log(f"生成第 {i} 事件深度分析：{event['title'][:30]}...")
        result = generate_deep_analysis(event, all_events_text)
        if result:
            event, result = guard_deep_title(event, result, TODAY)
            events[i - 1] = event
            deep_analyses.append(result)
            log(f"  → 成功（{len(result)} 字）")
        else:
            log(f"  → 失敗，使用原始內容補齊")
            event, _ = guard_deep_title(event, "", TODAY)  # 頁面標題退回 event['title'] 時同樣守門
            events[i - 1] = event
            deep_analyses.append(event["raw"])
    
    # 存文字版
    with open(OUTPUT_DEEP, "w", encoding="utf-8") as f:
        f.write("\n\n" + "="*80 + "\n\n".join(deep_analyses))
    log(f"深度版文字存檔：{OUTPUT_DEEP}")
    
    # 產出 HTML
    os.makedirs(os.path.dirname(OUTPUT_HTML), exist_ok=True)
    html = build_deep_html(TODAY, deep_analyses, events)
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    log(f"深度版 HTML 存檔：{OUTPUT_HTML}")
    
    # 重新建置靜態站（包含新深度版）
    log("重新建置靜態站...")
    sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
    from build_static_site import build_static_site, SITE_DIR
    from pathlib import Path
    import subprocess
    site_dir = build_static_site()
    log(f"靜態站已更新：{site_dir}")
    
    # Git commit & push 觸發 Cloudflare Pages 部署
    log("推送到 GitHub 觸發部署...")
    repo_dir = site_dir
    try:
        status = subprocess.run(["git", "status", "--porcelain"], cwd=repo_dir, capture_output=True, text=True)
        if status.stdout.strip():
            subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
            commit_msg = f"build: static site {TODAY} (deep analysis)"
            subprocess.run(["git", "commit", "-m", commit_msg], cwd=repo_dir, check=True, capture_output=True)
            branch_result = subprocess.run(["git", "branch", "--show-current"], cwd=repo_dir, capture_output=True, text=True)
            current_branch = branch_result.stdout.strip()
            # 2026-12-22：不再 push -f；pull --rebase 失敗或 push 被拒 → 停止並 Telegram 告警（site_push.safe_push）
            import sys as _s; _s.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
            from site_push import safe_push
            _ok, _m = safe_push(repo_dir, current_branch, "deep")
            log(f"  ✅ Git 推送完成 ({current_branch})" if _ok else f"  ❌ Git 推送中止：{_m}")
        else:
            log(f"  無變更，跳過推送")
    except subprocess.CalledProcessError as e:
        log(f"  [WARN] Git 推送失敗：{e.stderr if e.stderr else str(e)}")
    
    # 2026-12-29：確認深度版頁面上線；未上線只告警（發文端 deep_analyzer_fb_publisher 會再查並中止）
    sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
    from site_push import link_live, alert_link
    deep_url = f"https://impact-radar.mingeliu.workers.dev/deep/{TODAY}.html"
    if not link_live(deep_url, waits=(10, 20, 30, 60)):
        alert_link("deep", f"{TODAY} 建站後深度版頁面未回 200：{deep_url}")
    
    log("=== 深度分析生成完成 ===")


if __name__ == "__main__":
    main()