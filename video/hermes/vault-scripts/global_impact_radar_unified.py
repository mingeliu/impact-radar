#!/usr/bin/env python3
"""
全球衝擊雷達 — 整合版（完全取代舊 pipeline）
直接執行：新聞收集 → 事件挑選 → AI 分析 → 股價注入 → 靜態站部署 → FB 連結導流
不走 LLM Agent，不經過 Hermes 轉手，1800 秒 HTTP 直接 call。
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, flags={"--force"}, pos=(0, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, json, ssl, re, time, urllib.request, urllib.error
import subprocess
import random
from datetime import datetime
from xml.etree import ElementTree
from pathlib import Path
import shutil
import hashlib

# ═══════════════════════════════════════════════════════
# 基本設定
# ═══════════════════════════════════════════════════════
MANUAL_RUN = os.environ.get("MANUAL_RUN", "") == "1"
RUN_TAG = "[手動觸發] " if MANUAL_RUN else ""

# TODAY 取第一個「非旗標」參數作為日期；--force 等旗標會被略過
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
TODAY = _args[0] if _args else datetime.now().strftime("%Y-%m-%d")
ARCHIVE = f"/home/HERMES_USER/my_knowledge_vault/global_impact_radar/{TODAY}"
os.makedirs(ARCHIVE, exist_ok=True)

# SSL（同時支援內網 VM + 外部 API）
CTX = ssl.create_default_context()  # 2026-12-29：恢復憑證與主機名驗證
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
                os.environ[k] = v.strip()  # 同步到 os.environ，供 hermes_llm_call 使用

# Telegram 通知設定
TELEGRAM_BOT_TOKEN = ENV.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = ENV.get("TELEGRAM_CHAT_ID", "")

def tg_notify(text: str, parse_mode: str = "HTML"):
    """發送 Telegram 通知，失敗不阻塞主流程"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True
    }
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10, context=CTX) as r:
            pass  # 成功即可
    except Exception as e:
        log(f"  [WARN] Telegram 通知失敗：{e}")

# openclaw_shell_call 用的 executor（與 new_trend_collector.py 同定義；目前 LLM_PROVIDERS 無 "o2"，該路徑未啟用，2026-12-27 補定義以免日後啟用時 NameError）
EXECUTOR_SCRIPT = os.path.expanduser("~/my_knowledge_vault/scripts/openclaw_executor.sh")

# LLM 提供商設定（可透過環境變數覆蓋）
LLM_PROVIDERS = {
    "hermes": {
        "enabled": ENV.get("LLM_HERMES_ENABLED", "true").lower() == "true",
        "url_env": "HERMES_LLM_URL",
        "token_env": "HERMES_LLM_TOKEN",
        "model_env": "HERMES_LLM_MODEL",
    },
    # 未來可擴充：例如 "local_llama": {...}
}

# ═══════════════════════════════════════════════════════
# 跨日主題去重快取
# ═══════════════════════════════════════════════════════
TOPIC_CACHE_DIR = "/home/HERMES_USER/my_knowledge_vault/global_impact_radar/.topic_cache"
os.makedirs(TOPIC_CACHE_DIR, exist_ok=True)
TOPIC_CACHE_FILE = os.path.join(TOPIC_CACHE_DIR, "analyzed_topics.json")
MAX_CACHE_DAYS = 30  # 保留 30 天的主題指紋

def load_topic_cache():
    """載入已分析主題快取"""
    if os.path.exists(TOPIC_CACHE_FILE):
        try:
            with open(TOPIC_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {"topics": {}, "last_cleanup": datetime.now().isoformat()}

def save_topic_cache(cache):
    """儲存已分析主題快取"""
    try:
        with open(TOPIC_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log(f"  [WARN] 快取儲存失敗：{e}")

def cleanup_topic_cache(cache):
    """清理超過 MAX_CACHE_DAYS 的快取"""
    now = datetime.now()
    last_cleanup = datetime.fromisoformat(cache.get("last_cleanup", now.isoformat()))
    if (now - last_cleanup).days < 1:
        return cache  # 每天只清理一次
    
    cutoff = now.timestamp() - (MAX_CACHE_DAYS * 86400)
    original_count = len(cache["topics"])
    cache["topics"] = {k: v for k, v in cache["topics"].items() if v.get("ts", 0) > cutoff}
    cache["last_cleanup"] = now.isoformat()
    removed = original_count - len(cache["topics"])
    if removed:
        log(f"  快取清理：移除 {removed} 個超過 {MAX_CACHE_DAYS} 天的主題")
    return cache

def event_fingerprint(title):
    """從標題產生事件指紋（關鍵字 hash，支援同義詞正規化）"""
    import re
    # 同義詞對應表（正規化為標準詞）
    synonyms = {
        "併購": "收購", "合併": "收購", "收購": "收購", "买下": "收購",
        "買下": "收購", "併": "收購", "購併": "收購",
        "推出": "發布", "發表": "發布", "發佈": "發布", "推出新": "發布",
        "漲": "上漲", "跌": "下跌", "升": "上漲", "降": "下跌",
        "大漲": "暴漲", "大跌": "暴跌",
        "獲利": "盈餘", "虧損": "虧損", "營收": "營收",
        "獲利大增": "盈餘大增", "獲利暴增": "盈餘暴增", "盈餘大增": "盈餘大增", "盈餘暴增": "盈餘暴增",
        "擴產": "擴產", "擴充": "擴產", "增產": "擴產",
        "投資": "投資", "入股": "投資", "參投": "投資",
        "合作": "合作", "聯手": "合作", "結盟": "合作",
        "裁員": "裁員", "減員": "裁員", "離職": "裁員",
        "上市": "上市", "掛牌": "上市", "IPO": "上市",
        "併": "收購",
    }
    
    # 常見公司名（僅含真實公司名，用於分詞輔助）
    known_companies = [
        "輝達", "台積電", "鴻海", "緯創", "廣達", "緯穎", "英業達", "華碩", "微星", "技嘉",
        "蘋果", "微軟", "谷歌", "Google", "Meta", "亞馬遜", "Amazon", "NVIDIA", "AMD", "Intel",
        "Hugging", "Face", "OpenAI", "Anthropic", "台塑", "中鋼", "台泥", "南亞", "亞泥",
        "聯發科", "聯電", "世界先進", "力積電", "旺宏", "南電", "旺普", "敦吉", "普安",
        "元創", "精密", "鉸鏈", "DDR5", "光模組", "800G",
        "PCB", "面板", "主機板", "GPU", "AI", "3nm",
    ]
    
    # 提取關鍵詞：優先識別公司名，再提取剩餘關鍵詞
    # 已知公司名集合
    known_companies_set = set(known_companies)
    
    # 找出標題中出現的公司名（最長優先，避免較短名遮蔽較長名）
    sorted_companies = sorted(known_companies, key=len, reverse=True)
    found_companies = []
    covered = [False] * len(title)  # 標記已被公司名覆蓋的字符位置
    
    for comp in sorted_companies:
        start = 0
        while True:
            idx = title.find(comp, start)
            if idx == -1:
                break
            # 檢查這段是否已被更長的公司名覆蓋
            if not any(covered[idx:idx+len(comp)]):
                found_companies.append(comp)
                for i in range(idx, idx + len(comp)):
                    covered[i] = True
            start = idx + 1
    
    # 從標題中移除已識別的公司名字符，提取剩餘 token
    # 建構「去除公司名」的字符串
    remaining_chars = []
    for i, ch in enumerate(title):
        if not covered[i]:
            remaining_chars.append(ch)
        else:
            remaining_chars.append(' ')  # 用空格分隔，避免字符意外合併
    remaining_text = ''.join(remaining_chars)
    
    # 從剩餘文本提取關鍵詞（中英詞彙，長度>1）
    other_tokens = re.findall(r'[A-Za-z]+|[\u4e00-\u9fff]{2,}', remaining_text)
    
    # 合併：公司名 + 其他關鍵詞
    merged = found_companies + other_tokens
    
    # 正規化：同義詞轉標準詞
    normalized = []
    for k in merged:
        k_low = k.lower()
        if len(k_low) > 1:
            std = synonyms.get(k, synonyms.get(k_low, k))
            normalized.append(std.lower())
    
    # 過濾通用詞 + 數字/貨幣單位（去重應忽略具體金額）
    stopwords = {'the', 'and', 'or', 'to', 'a', 'of', 'in', 'for', 'on', 'with', 'by', 'is', 'as', 'at', 'from', '將', '以', '等', '及', '或', '與', '被', '對', '有', '其', '可', '在', '已', '也', '而', '之', '這', '那', '個', '項', '則', '則'}
    currency_units = {'億', '萬', '千', '百', '十', '美元', '台幣', '新台幣', '人民幣', '日圓', '歐元', '英鎊', '港幣', '韓元', '美元', 'usd', 'twd', 'cny', 'jpy', 'eur', 'gbp', 'hkd', 'krw', '億美元', '億美金', '兆美元', '兆美金'}
    keywords = [k for k in normalized if k not in stopwords and k not in currency_units and not k.isdigit()]
    
    # 取前 8 個關鍵字生成指紋
    key_str = "|".join(sorted(keywords)[:8])
    return hashlib.md5(key_str.encode()).hexdigest()[:12]

def filter_new_events(events):
    """過濾掉已分析過的事件，回傳 (新事件列表, 已分析列表)
    同時進行批次內去重：同一批次中指紋相同的只保留第一個。"""
    cache = load_topic_cache()
    cache = cleanup_topic_cache(cache)
    
    new_events = []
    seen_events = []
    batch_fingerprints = set()  # 批次內已見指紋
    
    for e in events:
        fp = event_fingerprint(e.get("title", ""))
        # 批次內去重
        if fp in batch_fingerprints:
            seen_events.append((e, "同批次", "批次內重複"))
            continue
        # 跨日去重
        if fp in cache["topics"]:
            seen_events.append((e, cache["topics"][fp]["date"], cache["topics"][fp]["title"]))
        else:
            new_events.append(e)
            batch_fingerprints.add(fp)
    
    return new_events, seen_events, cache

def mark_events_analyzed(events, cache):
    """標記事件為已分析"""
    now = datetime.now()
    for e in events:
        fp = event_fingerprint(e.get("title", ""))
        cache["topics"][fp] = {
            "title": e.get("title", "")[:100],
            "date": TODAY,
            "ts": now.timestamp()
        }
    save_topic_cache(cache)

def openclaw_shell_call(url, token, system_msg, user_msg,
                        max_tokens=7000, timeout=600, max_retries=3):
    """透過 openclaw_executor.sh 呼叫 OpenClaw，回傳拼接文字。
    加入重試邏輯：失敗時最多重試 max_retries 次。"""
    import tempfile, uuid
    # 寫入 temp 檔，避免 shell 引號地獄
    uid = uuid.uuid4().hex
    output_file = f"/tmp/oc_{uid}.txt"
    log_file = f"/tmp/oc_{uid}.log"
    
    for attempt in range(max_retries):
        try:
            with open(f"/tmp/oc_sys_{uid}.txt", "w", encoding="utf-8") as f:
                f.write(system_msg)
            with open(f"/tmp/oc_usr_{uid}.txt", "w", encoding="utf-8") as f:
                f.write(user_msg)
            rc = subprocess.run(
                [EXECUTOR_SCRIPT, token, url, str(max_tokens), str(timeout),
                 output_file,
                 f"/tmp/oc_sys_{uid}.txt",
                 f"/tmp/oc_usr_{uid}.txt"],
                capture_output=True, text=True, timeout=timeout + 60
            )
            # rc 為 0 表示成功
            if os.path.exists(output_file) and os.path.getsize(output_file) > 0:
                with open(output_file, encoding="utf-8") as f:
                    return f.read()
            # 失敗
            err = (rc.stderr or "").strip()
            log(f"openclaw_shell_call 失敗（嘗試 {attempt+1}/{max_retries}）：{err}")
        except subprocess.TimeoutExpired:
            log(f"openclaw_shell_call 超時 ({timeout + 60}s)，嘗試 {attempt+1}/{max_retries}")
        except Exception as e:
            log(f"openclaw_shell_call 例外（嘗試 {attempt+1}/{max_retries}）：{e}")
        finally:
            for f in [output_file, log_file,
                      f"/tmp/oc_sys_{uid}.txt",
                      f"/tmp/oc_usr_{uid}.txt"]:
                if os.path.exists(f):
                    os.remove(f)
        
        if attempt < max_retries - 1:
            time.sleep(5 * (attempt + 1))
    
    return None

FB_PAGE_ID = ENV.get("FB_PAGE_ID", "")
FB_TOKEN   = ENV.get("FB_ACCESS_TOKEN") or ENV.get("FB_PAGE_ACCESS_TOKEN", "")

# TWSE 股票代號快取（用於股價注入比對）
STOCK_CACHE = {}
_cache_path = os.path.expanduser("~/my_knowledge_vault/stock_list_cache.txt")
if os.path.exists(_cache_path):
    with open(_cache_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "|" in line:
                code, name = line.split("|", 1)
                STOCK_CACHE[code] = name

HN_API = "https://hacker-news.firebaseio.com/v0"
GN_RSS = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant"

# last30days 整合設定
LAST30DAYS_COLLECTOR = "/home/HERMES_USER/my_knowledge_vault/scripts/last30days_collector.py"
LAST30DAYS_PYTHON = "python3.12"

# 產業關鍵字對應表（事件關鍵字 → 公司名稱中可能出現的字）
# 包含中英文關鍵字，支援混合語言新聞標題
_THEME_KEYWORDS = {
    "遊戲": ["遊戲", "電玩", "手遊", "PC", "顯卡", "繪圖", "晶片組", "CPU", "處理器",
             "gaming", "game", "GPU", "graphics", "chipset", "processor"],
    "AI": ["AI", "人工智慧", "機器學習", "深度學習", "模型", "語音", "影像",
           "artificial intelligence", "machine learning", "deep learning", "LLM", "model"],
    "半導體": ["半導體", "晶圓", "封測", "IC", "邏輯", "類比", "記憶體", "flash",
               "semiconductor", "wafer", "foundry", "packaging", "testing", "memory", "chip"],
    "雲端": ["雲端", "資料中心", "伺服器", "運算", "儲存", "IDC", "AWS", "Azure",
             "cloud", "data center", "server", "compute", "storage", "IDC"],
    "辦公設備": ["辦公", "筆電", "筆電", "桌上", "顯示器", "鍵盤", "滑鼠", "視訊",
                "office", "laptop", "notebook", "desktop", "monitor", "keyboard", "mouse", "webcam"],
    "網路": ["網路", "交換器", "路由器", "防火牆", "資安", "VPN", "5G", "通訊",
             "network", "switch", "router", "firewall", "security", "cybersecurity", "5G", "telecom",
             "malware", "hack", "ransomware", "vulnerability", "exploit", "breach", "cyber"],
    "電商": ["電商", "電子商務", "物流", "配送", "零售", "線上",
             "ecommerce", "e-commerce", "logistics", "delivery", "retail", "online"],
    "製藥": ["製藥", "藥品", "生技", "生醫", "新藥", "學名藥",
             "pharma", "pharmaceutical", "biotech", "biomedical", "drug", "generic"],
    "汽車": ["汽車", "車用", "電動車", "EV", "自駕", "ADAS", "動力電池",
             "auto", "automotive", "electric vehicle", "EV", "autonomous", "ADAS", "battery",
             "head unit", "infotainment", "android auto"],
    "傳產": ["紡織", "製鞋", "運動", "成衣", "石化", "塑膠", "橡膠", "鋼鐵",
             "textile", "footwear", "sportswear", "apparel", "petrochemical", "plastic", "rubber", "steel"],
    "金融": ["金控", "銀行", "保險", "證券", "壽險", "產險", "投信",
             "financial", "holding", "bank", "insurance", "securities", "life insurance", "property insurance", "asset management"],
    "媒體": ["媒體", "內容", "影音", "串流", "平台", "創作",
             "media", "content", "streaming", "platform", "creator"],
    "災害": ["地震", "強震", "海嘯", "災害", "重建", "防災", "救災",
             "earthquake", "tsunami", "disaster", "reconstruction"],
    "能源": ["能源", "電力", "核能", "太陽能", "風電", "綠能", "儲能",
             "energy", "power", "nuclear", "solar", "wind", "renewable", "battery storage"],
}

# 2026-12-10：台股主要權值／供應鏈代表股（名稱一律取自 STOCK_CACHE）。原 fallback 取快取檔前 100 筆，
# 是任意順序的小型股，導致每天硬湊同幾檔且永遠選不到台積電等。
_CORE_CODES = ("2330 2317 2454 2308 2303 3711 2382 3231 2357 2376 2377 6669 3017 3324 2345 5388 2379 3034 "
               "2408 2344 3443 3661 5274 3037 8046 3189 2383 6274 2368 2301 4938 2324 2353 2395 3008 2409 "
               "3481 2412 3045 4904 6214 5203 7765 6690 2881 2882 2891 1301 1303 2002 2603 2609 2207 2201 "
               "1519 1513 1504 6505 9904 9910").split()


def _match_stocks_by_themes(events):
    """根據事件標題的關鍵字，收集相關的股票代號（精確匹配公司名稱關鍵字）"""
    all_matched = set()
    for e in events:
        title = e.get("title", "")
        matched_themes = set()
        for theme, keywords in _THEME_KEYWORDS.items():
            for kw in keywords:
                # 英文關鍵字用單詞邊界，避免 "IC" 匹配到 "Munich"
                if re.search(r'[a-zA-Z]', kw):
                    pattern = r'\b' + re.escape(kw) + r'\b'
                    if re.search(pattern, title, re.IGNORECASE):
                        matched_themes.add(theme)
                        break
                else:
                    # 中文關鍵字：直接子字串匹配
                    if kw in title:
                        matched_themes.add(theme)
                        break
        if not matched_themes:
            log(f"  [WARN] 事件「{e['title'][:30]}」無匹配關鍵字，僅用權值股清單")
            continue
        for theme in matched_themes:
            for code, name in STOCK_CACHE.items():
                for kw in _THEME_KEYWORDS.get(theme, []):
                    # 中文公司名：關鍵字作為子字串即可（中文無空白分詞）
                    # 英文關鍵字：需要單詞邊界
                    if re.search(r'[a-zA-Z]', kw):
                        # 英文關鍵字用單詞邊界
                        pattern = r'\b' + re.escape(kw) + r'\b'
                        if re.search(pattern, name, re.IGNORECASE):
                            all_matched.add(code)
                            break
                    else:
                        # 中文關鍵字：直接子字串匹配
                        if kw in name:
                            all_matched.add(code)
                            break
    return all_matched

def load_stock_list_for_prompt(events=None):
    """讀取 stock_list_cache.txt，只送事件相關的股票（大幅縮減 prompt）"""
    if not STOCK_CACHE:
        return ""
    if events:
        matched_codes = _match_stocks_by_themes(events)
        log(f"  產業過濾：從 {len(STOCK_CACHE)} 檔中取出 {len(matched_codes)} 檔相關股票")
        matched_codes = set(matched_codes) | set(_CORE_CODES)  # 權值股一律可選
        lines = [f"{code}|{STOCK_CACHE[code]}" for code in matched_codes if code in STOCK_CACHE]
    else:
        # 無事件時只取前 100
        lines = [f"{code}|{name}" for code, name in list(STOCK_CACHE.items())[:100]]
    return "\n".join(sorted(lines))

def log(msg):
    print(f"{RUN_TAG}[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

# ════════════════════════════════════════════════════════
# Step 1: 新聞收集（從 news_collector.py 而來）
# ═══════════════════════════════════════════════════════
def _is_news_article(item):
    """過濾非新聞類內容（Show HN, Ask HN, 招聘, 個人部落格等）"""
    title = item.get("title", "")
    url = item.get("url", "")
    
    # 明確排除的前綴
    exclude_prefixes = [
        "show hn:", "ask hn:", "launch hn:", "offer hn:", "tell hn:",
        "hiring:", "who is hiring", "freelancer:", "求職", "徵才",
        "how to", "guide:", "tutorial:", "learn ", "book:", "paper:",
        "my ", "i built", "i made", "i wrote", "we built", "we made",
        "introducing", "announcing", "release:", "version ", "v1.", "v2.", "v3.",
        "why ", "what is", "what are", "how i", "things i", "the end of",
        "a day in", "notes on", "thoughts on", "review:", "opinion:",
        "deep dive", "explained", "primer:", "introduction to", "getting started",
        "best practices", "lessons learned", "postmortem", "retrospective",
    ]
    title_lower = title.lower()
    for prefix in exclude_prefixes:
        if title_lower.startswith(prefix) or f" {prefix}" in title_lower:
            return False
    
    # 排除明顯非新聞域名
    exclude_domains = [
        "github.com", "gitlab.com", "bitbucket.org", "stackoverflow.com",
        "reddit.com", "twitter.com", "x.com", "linkedin.com", "medium.com",
        "substack.com", "youtube.com", "vimeo.com", "docs.google.com",
        "notion.site", "figma.com", "drive.google.com", "dropbox.com",
        "earendil.com", "sporks.space", "nappertime.com", "os2museum.com",
        "malisper.me", "forum.level1techs.com", "martypc.net",
        "blog.", "dev.to", "hashnode.dev", "ghost.io", "write.as",
    ]
    for domain in exclude_domains:
        if domain in url.lower():
            return False
    
    # 排除無 URL 的文字貼文
    if not url:
        return False
    
    # 排除太短的標題
    if len(title) < 15:
        return False
    
    # 必須包含新聞源域名特徵（知名新聞網站）
    news_domains = [
        "reuters.com", "bloomberg.com", "wsj.com", "ft.com", "nytimes.com",
        "bbc.com", "cnn.com", "theguardian.com", "apnews.com", "npr.org",
        "cnbc.com", "marketwatch.com", "finance.yahoo.com", "barrons.com",
        "techcrunch.com", "theverge.com", "ars technica", "engadget.com",
        "wired.com", "zdnet.com", "venturebeat.com", "theinformation.com",
        "businessinsider.com", "forbes.com", "fortune.com", "economist.com",
        "scmp.com", "taipeitimes.com", "chinatimes.com", "udn.com",
        "ltn.com.tw", "storm.mg", "thenewslens.com", "cnyes.com", "money.udn.com",
        "sec.gov", "federalreserve.gov", "ecb.europa.eu", "boj.or.jp",
        "bloombergquint.com", "money.cnn.com", "financialtimes.com",
        "tw.news.yahoo.com", "news.google.com", "news.yahoo.com",
        "securelist.com", "kaspersky.com", "darkreading.com", "thehackernews.com",
        "theregister.com", "techradar.com", "tomshardware.com", "anandtech.com",
    ]
    # 如果 URL 包含已知新聞域名，直接通過
    for domain in news_domains:
        if domain in url.lower():
            return True
    
    # 未知域名：標題必須包含新聞關鍵字
    news_keywords = [
        "stock", "market", "shares", "earnings", "revenue", "profit", "loss",
        "ipo", "merger", "acquisition", "deal", "partnership", "contract",
        "launch", "unveil", "announce", "release", "report", "surge", "plunge",
        "rise", "fall", "gain", "drop", "jump", "slump", "rally", "selloff",
        "fed", "rate", "inflation", "gdp", "economy", "recession", "growth",
        "china", "taiwan", "korea", "japan", "semiconductor", "chip", "ai",
        "nvidia", "tsmc", "intel", "amd", "apple", "microsoft", "google",
        "meta", "amazon", "tesla", "samsung", "lg", "sk hynix", "micron",
        "布局", "獲利", "營收", "股價", "漲停", "跌停", "大單", "法人",
        "併購", "合作", "簽約", "授權", "擴產", "減產", "轉投資",
    ]
    title_lower = title.lower()
    has_news_keyword = any(kw in title_lower for kw in news_keywords)
    if not has_news_keyword:
        return False
    
    return True


def fetch_hn_top(n=30):
    try:
        req = urllib.request.Request(f"{HN_API}/topstories.json",
            headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10, context=CTX) as r:
            ids = json.loads(r.read().decode())[:n]
    except Exception as e:
        log(f"  [HN] 無法抓 Top IDs: {e}")
        return []
    items = []
    for bid in ids:
        try:
            req2 = urllib.request.Request(f"{HN_API}/item/{bid}.json",
                headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req2, timeout=10, context=CTX) as r2:
                item = json.loads(r2.read().decode())
                if item and item.get("title") and _is_news_article(item):
                    items.append(item)
        except:
            pass
    return items

def fetch_gn_rss(n=20):
    try:
        req = urllib.request.Request(GN_RSS, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15, context=CTX) as r:
            raw = r.read().decode("utf-8", errors="ignore")
        root = ElementTree.fromstring(raw)
        entries = []
        for item in root.findall("channel/item")[:n]:
            title = (item.findtext("title") or "").strip()
            link  = (item.findtext("link")  or "").strip()
            pub   = (item.findtext("pubDate") or "").strip()
            if title and link:
                entries.append({"title": title, "url": link, "pub": pub})
        return entries
    except Exception as e:
        log(f"  [GN] 無法抓 RSS: {e}")
        return []


# ═══════════════════════════════════════════════════════
# last30days 深度研究整合
# ═══════════════════════════════════════════════════════
def fetch_last30days():
    """呼叫 last30days_collector.py，回傳標準化的 topics 列表"""
    try:
        result = subprocess.run([
            LAST30DAYS_PYTHON, LAST30DAYS_COLLECTOR, TODAY
        ], capture_output=True, text=True, timeout=600)
        if result.returncode == 0:
            l30_path = f"{ARCHIVE}/last30days_topics.json"
            if os.path.exists(l30_path):
                with open(l30_path, encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("topics", [])
        log(f"  [last30days] 執行失敗: {result.stderr[:200]}")
        return []
    except subprocess.TimeoutExpired:
        log("  [last30days] 執行超時 (600s)")
        return []
    except Exception as e:
        log(f"  [last30days] 執行異常: {e}")
        return []


def score_articles(hn_items, gn_items):
    seen = {}
    now  = datetime.now().timestamp()
    for it in hn_items:
        url    = it.get("url") or f"https://news.ycombinator.com/?id={it['id']}"
        score  = it.get("score", 0) or 0
        kids   = it.get("descendants", 0) or 0
        title  = it.get("title", "")
        t      = it.get("time", 0)
        age_h  = (now - t) / 3600 if t else 24
        hot    = (score + kids * 2) / (age_h ** 0.5 + 1)
        if title:
            seen[url] = {"title": title, "url": url, "source": "HN",
                         "score": score, "kids": kids, "hot": round(hot, 2),
                         "pub": datetime.fromtimestamp(t).isoformat() if t else ""}
    for it in gn_items:
        url = it["url"]
        if url in seen:
            continue
        title = it["title"]
        pub_str = it["pub"]
        try:
            from email.utils import parsedate_to_datetime
            pub_t = parsedate_to_datetime(pub_str).timestamp()
            age_h = (now - pub_t) / 3600
        except:
            age_h = 12
        hot = 50 / (age_h ** 0.5 + 1)
        if title:
            seen[url] = {"title": title, "url": url, "source": "GN",
                         "score": 0, "kids": 0, "hot": round(hot, 2), "pub": pub_str}
    return sorted(seen.values(), key=lambda x: x["hot"], reverse=True)

# ════════════════════════════════════════════════════════
# Step 2: 事件挑選（從 news_top10.json 自己選 1 個）
# ════════════════════════════════════════════════════════
def pick_top3_events(top10):
    """從 Top 10 新聞中自行選擇 1 個最重要事件（不需要 AI 介入）"""
    hn_events = [a for a in top10 if a.get("source") == "HN"]
    if hn_events:
        return [hn_events[0]]
    gn_events = [a for a in top10 if a.get("source") == "GN"]
    if gn_events:
        return [gn_events[0]]
    return [top10[0]] if top10 else []

def translate_titles(events):
    """將事件標題翻成繁體中文。依序嘗試：
    1. 擴充版離線字典（快速、無網路依賴、覆蓋科技/財經/常用詞）
    2. 原文（最後手段）
    回傳事件列表，保留 title_en（原文），title 更新為中文
    """
    if not events:
        return events
    titles = [e["title"] for e in events]
    translated = _offline_translate(titles)
    log(f"  本地翻譯完成：{len(translated)} 個")
    return [{**e, "title_en": e["title"], "title": t_zh} for e, t_zh in zip(events, translated)]

# 離線英→繁中字典（科技新聞常用詞，足夠把標題翻成可讀中文）
_OFFLINE_DICT = {
    # 公司/品牌
    "apple": "蘋果", "ios": "iOS", "android": "安卓", "openai": "OpenAI",
    "chatgpt": "ChatGPT", "gpt": "GPT", "ai": "AI", "artificial intelligence": "人工智慧",
    "machine learning": "機器學習", "ai model": "AI 模型", "large language model": "大型語言模型",
    "llm": "大型語言模型", "model": "模型", "chip": "晶片", "semiconductor": "半導體",
    "nvidia": "輝達", "tsmc": "台積電", "server": "伺服器", "data center": "資料中心",
    "datacenter": "資料中心", "cloud": "雲端", "quantum": "量子", "robot": "機器人",
    "autonomous": "自駕", "ev": "電動車", "electric vehicle": "電動車", "battery": "電池",
    "solar": "太陽能", "wind": "風電", "energy": "能源", "biotech": "生技",
    "pharma": "製藥", "drug": "藥物", "cybersecurity": "資安", "security": "資安",
    "software": "軟體", "hardware": "硬體", "startup": "新創", "funding": "募資",
    "ipo": "上市", "acquisition": "併購", "merger": "合併", "investment": "投資",
    "stock": "股價", "market": "市場", "revenue": "營收", "profit": "獲利",
    "earnings": "財報", "sales": "銷售", "export": "出口", "tariff": "關稅",
    "trade": "貿易", "sanction": "制裁", "regulation": "監管", "antitrust": "反壟斷",
    "lawsuit": "訴訟", "ban": "禁令", "breakthrough": "突破", "milestone": "里程碑",
    "launch": "發表", "release": "發布", "update": "更新", "feature": "功能",
    "ads": "廣告", "advertising": "廣告", "users": "用戶", "driving": "讓", "crazy": "抓狂",
    "adding": "加入", "adds": "加入", "added": "加入", "has": "已", "persistent": "持續的",
    "in": "在", "it": "這", "its": "其", "and": "和", "the": "這",
    "of": "的", "for": "為", "s": "", "'s": "", "a": "", "an": "", "is": "是",
    "are": "是", "was": "是", "were": "是", "on": "在", "at": "於", "with": "伴隨",
    "by": "透過", "from": "來自", "as": "作為", "into": "進入", "over": "超過",
    "after": "之後", "before": "之前", "amid": "在", "despite": "儘管", "as": "作為",
    "drives": "帶動", "boost": "推升", "sparks": "引爆", "fuels": "助燃",
    "record": "創新高", "biggest": "最大", "worst": "最糟", "concern": "擔憂",
    "surging": "激增", "plunge": "暴跌", "surge": "飆升", "crash": "崩跌",
    # 新增：財經/產業/動作動詞（解決混雜標題）
    "owed": "欠下", "billion": "十億", "dollars": "美元", "debt": "債務",
    "normalization": "正規化", "inexplicable": "無法解釋", "failures": "失效",
    "revealing": "揭露", "details": "細節", "agents": "代理", "hacked": "駭入",
    "hugging face": "Hugging Face", "huggingface": "Hugging Face",
    "dutch": "荷蘭", "governments": "政府", "builds": "建構", "alternative": "替代方案",
    "microsoft": "微軟", "based": "基於", "nixos": "NixOS",
    "science": "科學", "monkey island": "猴島", "grog": "朗姆酒",
    "dissolve": "溶解", "metal": "金屬", "mug": "杯子", "fast": "快速",
    "italian": "義大利", "parliament": "議會", "votes": "表決通過",
    "italy": "義大利", "fines": "罰款", "fine": "罰款", "penalty": "罰鍰",
    "eu": "歐盟", "european": "歐洲", "commission": "委員會", "regulator": "監管機構",
    "return": "重返", "nuclear": "核能",
    "trillion": "兆", "million": "百萬", "shares": "股份",
    "surge": "飆升", "plunge": "暴跌", "rally": "反彈", "slump": "下挫",
    "outlook": "展望", "forecast": "預測", "guidance": "財測",
    "partnership": "合作夥伴", "collaboration": "合作", "joint venture": "合資",
    "supply chain": "供應鏈", "chipmaker": "晶片廠", "foundry": "代工廠",
    "packaging": "封裝", "testing": "測試", "assembly": "組裝",
    "hbm": "HBM", "high bandwidth memory": "高頻寬記憶體",
    "coolsing": "CoWoS", "advanced packaging": "先進封裝",
    "ai server": "AI 伺服器", "gpu server": "GPU 伺服器",
    "datacenter": "資料中心", "liquid cooling": "液冷",
    "power": "電力", "electricity": "電力", "grid": "電網",
    "renewable": "再生能源", "carbon": "碳", "emission": "排放",
    "etf": "ETF", "fund": "基金", "inflow": "流入", "outflow": "流出",
    "buyback": "回購", "dividend": "股利", "split": "拆股",
    "analyst": "分析師", "upgrade": "升級", "downgrade": "降級",
    "target price": "目價", "rating": "評級",
    "earnings beat": "超預期", "earnings miss": "不及預期",
    "revenue beat": "營收超預期", "revenue miss": "營收不及預期",
    "margin": "毛利率", "operating margin": "營業利益率",
    "capex": "資本支出", "r&d": "研發", "rd": "研發",
    "cash flow": "現金流", "free cash flow": "自由現金流",
    "debt": "債務", "leverage": "槓桿", "liquidity": "流動性",
    "inflation": "通膨", "cpi": "CPI", "ppi": "PPI",
    "interest rate": "利率", "fed": "聯準會", "rate cut": "降息", "rate hike": "升息",
    "recession": "衰退", "soft landing": "軟著陸", "hard landing": "硬著陸",
    "geopolitical": "地緣政治", "tension": "緊張", "conflict": "衝突",
    "sanctions": "制裁", "export controls": "出口管制",
    "chips act": "晶片法案", "ira": "通膨削減法案",
    "subsidy": "補貼", "tax credit": "稅額抵免",
    "manufacturing": "製造", "fab": "晶圓廠", "node": "製程",
    "3nm": "3奈米", "5nm": "5奈米", "7nm": "7奈米",
    "angstrom": "埃", "a14": "A14", "n2": "N2",
    "yield": "良率", "capacity": "產能", "utilization": "利用率",
    "backlog": "訂單積壓", "booking": "訂單", "order": "訂單",
    "shipment": "出貨", "delivery": "交貨", "lead time": "交期",
    "inventory": "庫存", "digestion": "消化", "correction": "修正",
    "cycle": "週期", "upcycle": "上行週期", "downcycle": "下行週期",
    "supercycle": "超級週期",
    # 針對近期標題補強（解決 "What's Next for Nvidia?" 等未翻問題）
    "what's next for": "下一步怎麼走", "whats next for": "下一步怎麼走",
    "what's next": "下一步怎麼走", "whats next": "下一步怎麼走",
    "next for": "下一步", "next": "下一步",
    "microsoft": "微軟", "outage": "停擺", "leads to": "導致", "chlorine": "氯",
    "gas": "氣", "poisoning": "中毒", "hotel": "飯店", "guests": "住客",
    "macbook": "MacBook", "pro": "Pro", "oled": "OLED", "pwm": "PWM", "problem": "問題",
    "the ": "", "this": "此", "for": "為",
    # 針對最新新聞補強
    "many of": "多數", "amazon's": "亞馬遜", "amazons": "亞馬遜", "amazon": "亞馬遜", "black friday": "黑五", "cyber monday": "網一",
    "deals": "優惠", "offered": "提供", "no savings": "無實惠", "savings": "優惠",
    "frame": "Frame", "color": "彩色", "epaper": "電子紙", "display": "顯示器",
    "thinkpad": "ThinkPad", "powerbutton": "電源鍵", "secret": "秘密", "code": "代碼",
    "bring": "讓", "dead": "當機", "laptops": "筆電", "back to life": "復活",
    "to bring": "讓", "code to": "代碼",
    "31.5": "31.5吋", "31.5\"": "31.5吋",
    # 常用英文功能詞（解決剩餘未翻問題）
    "how": "如何", "that": "那", "can": "能", "could": "可", "would": "會",
    "will": "將", "this": "此", "these": "這些", "those": "那些",
    "what": "什麼", "when": "何時", "where": "哪裡", "why": "為何", "who": "誰",
    "is": "是", "are": "是", "was": "是", "were": "是", "be": "是",
    "have": "有", "has": "有", "had": "有", "do": "做", "does": "做", "did": "做",
    "make": "使", "makes": "使", "made": "使", "let": "讓", "lets": "讓",
    "get": "取得", "gets": "取得", "got": "取得", "give": "給", "gives": "給", "gave": "給",
    "take": "拿", "takes": "拿", "took": "拿", "use": "用", "uses": "用", "used": "用",
    "see": "看", "sees": "看", "saw": "看", "know": "知", "knows": "知", "knew": "知",
    "think": "想", "thinks": "想", "thought": "想", "say": "說", "says": "說", "said": "說",
    "tell": "告訴", "tells": "告訴", "told": "告訴", "ask": "問", "asks": "問", "asked": "問",
    "need": "需", "needs": "需", "needed": "需", "want": "想要", "wants": "想要", "wanted": "想要",
    "like": "像", "likes": "像", "liked": "像", "love": "愛", "loves": "愛", "loved": "愛",
    "hate": "恨", "hates": "恨", "hated": "恨", "help": "幫助", "helps": "幫助", "helped": "幫助",
    "try": "嘗試", "tries": "嘗試", "tried": "嘗試", "start": "開始", "starts": "開始", "started": "開始",
    "stop": "停止", "stops": "停止", "stopped": "停止", "begin": "開始", "begins": "開始", "began": "開始",
    "end": "結束", "ends": "結束", "ended": "結束", "finish": "完成", "finishes": "完成", "finished": "完成",
    "open": "打開", "opens": "打開", "opened": "打開", "close": "關閉", "closes": "關閉", "closed": "關閉",
    "run": "運行", "runs": "運行", "ran": "運行", "walk": "走", "walks": "走", "walked": "走",
    "go": "去", "goes": "去", "went": "去", "come": "來", "comes": "來", "came": "來",
    "work": "工作", "works": "工作", "worked": "工作", "play": "玩", "plays": "玩", "played": "玩",
    "live": "居住", "lives": "居住", "lived": "居住", "die": "死", "dies": "死", "died": "死",
    "buy": "買", "buys": "買", "bought": "買", "sell": "賣", "sells": "賣", "sold": "賣",
    "pay": "付", "pays": "付", "paid": "付", "cost": "成本", "costs": "成本", "cost": "成本",
    "price": "價格", "prices": "價格", "value": "價值", "values": "價值", "worth": "值得",
    "market": "市場", "markets": "市場", "trade": "交易", "trades": "交易", "traded": "交易",
    "invest": "投資", "invests": "投資", "invested": "投資", "fund": "基金", "funds": "基金",
    "stock": "股票", "stocks": "股票", "share": "股份", "shares": "股份", "equity": "權益",
    "bond": "債券", "bonds": "債券", "yield": "殖利率", "yields": "殖利率",
    "rate": "利率", "rates": "利率", "interest": "利息", "interests": "利息",
    "inflation": "通膨", "deflation": "通縮", "growth": "成長", "grows": "成長", "grew": "成長",
    "rise": "上升", "rises": "上升", "rose": "上升", "fall": "下跌", "falls": "下跌", "fell": "下跌",
    "gain": "獲利", "gains": "獲利", "gain": "獲利", "loss": "虧損", "losses": "虧損",
    "profit": "獲利", "profits": "獲利", "revenue": "營收", "revenues": "營收",
    "earning": "盈餘", "earnings": "盈餘", "income": "收入", "incomes": "收入",
    "expense": "支出", "expenses": "支出", "cost": "成本", "costs": "成本",
    "margin": "利潤率", "margins": "利潤率", "ratio": "比率", "ratios": "比率",
    "risk": "風險", "risks": "風險", # "return" 移至長鍵避免與動詞 "重返" 衝突
    "financial return": "財務報酬", "total return": "總報酬", "annual return": "年化報酬",
    "volatility": "波動", "volatilities": "波動", "correlation": "相關", "correlations": "相關",
    "portfolio": "投資組合", "portfolios": "投資組合", "asset": "資產", "assets": "資產",
    "liability": "負債", "liabilities": "負債", "equity": "權益", "equities": "權益",
    "capital": "資本", "capitals": "資本", "funding": "融資", "fundings": "融資",
    "raise": "募資", "raises": "募資", "raised": "募資", "investment": "投資", "investments": "投資",
    "investor": "投資人", "investors": "投資人", "trader": "交易員", "traders": "交易員",
    "analyst": "分析師", "analysts": "分析師", "broker": "經紀商", "brokers": "經紀商",
    "bank": "銀行", "banks": "銀行", "central bank": "中央銀行", "fed": "聯準會",
    "government": "政府", "governments": "政府", "policy": "政策", "policies": "政策",
    "regulation": "監管", "regulations": "監管", "law": "法律", "laws": "法律",
    "tax": "稅", "taxes": "稅", "subsidy": "補貼", "subsidies": "補貼",
    "tariff": "關稅", "tariffs": "關稅", "quota": "配額", "quotas": "配額",
    "export": "出口", "exports": "出口", "import": "進口", "imports": "進口",
    "trade": "貿易", "trades": "貿易", "deficit": "赤字", "deficits": "赤字",
    "surplus": "順差", "surpluses": "順差", "balance": "平衡", "balances": "平衡",
    "currency": "貨幣", "currencies": "貨幣", "exchange": "匯率", "exchanges": "匯率",
    "dollar": "美元", "dollars": "美元", "euro": "歐元", "euros": "歐元",
    "yen": "日圓", "yuan": "人民幣", "won": "韓元", "pound": "英鎊",
    "billion": "十億", "million": "百萬", "trillion": "兆", "thousand": "千",
    "percent": "百分比", "percentage": "百分比", "ratio": "比率",
    "quarter": "季", "quarters": "季", "annual": "年", "annually": "每年",
    "monthly": "每月", "weekly": "每週", "daily": "每日",
    "forecast": "預測", "forecasts": "預測", "outlook": "展望", "outlooks": "展望",
    "guidance": "財測", "guidances": "財測", "estimate": "估計", "estimates": "估計",
    "target": "目標", "targets": "目標", "goal": "目標", "goals": "目標",
    "plan": "計畫", "plans": "計畫", "strategy": "策略", "strategies": "策略",
    "execute": "執行", "executes": "執行", "executed": "執行", "implement": "實施",
    "launch": "發布", "launches": "發布", "launched": "發布", "release": "釋出",
    "announce": "宣布", "announces": "宣布", "announced": "宣布", "confirm": "確認",
    "deny": "否認", "denies": "否認", "denied": "否認", "report": "報告", "reports": "報告",
    "reveal": "揭露", "reveals": "揭露", "revealed": "揭露", "leak": "洩露", "leaks": "洩露",
    "rumor": "傳聞", "rumors": "傳聞", "speculation": "投機", "speculations": "投機",
    "breakthrough": "突破", "breakthroughs": "突破", "innovation": "創新", "innovations": "創新",
    "technology": "技術", "technologies": "技術", "research": "研究", "researches": "研究",
    "development": "開發", "developments": "開發", "patent": "專利", "patents": "專利",
    "intellectual property": "智慧財產", "ip": "IP", "license": "授權", "licenses": "授權",
    "partnership": "合作夥伴", "partnerships": "合作夥伴", "collaboration": "合作",
    "joint venture": "合資", "merger": "合併", "mergers": "合併",
    "acquisition": "併購", "acquisitions": "併購", "takeover": "收購", "takeovers": "收購",
    "divestiture": "資產出售", "spin-off": "分拆", "ipo": "上市", "ipos": "上市",
    "listing": "掛牌", "listings": "掛牌", "delisting": "下市", "delistings": "下市",
    "shareholder": "股東", "shareholders": "股東", "stakeholder": "利害關係人",
    "board": "董事會", "boards": "董事會", "ceo": "執行長", "ceos": "執行長",
    "cfo": "財務長", "cfos": "財務長", "cto": "技術長", "ctos": "技術長",
    "executive": "高管", "executives": "高管", "management": "管理層", "managements": "管理層",
    "employee": "員工", "employees": "員工", "hire": "雇用", "hires": "雇用", "hired": "雇用",
    "fire": "解雇", "fires": "解雇", "fired": "解雇", "layoff": "裁員", "layoffs": "裁員",
    "salary": "薪資", "salaries": "薪資", "wage": "工資", "wages": "工資",
    "bonus": "獎金", "bonuses": "獎金", "benefit": "福利", "benefits": "福利",
    "pension": "退休金", "pensions": "退休金", "insurance": "保險", "insurances": "保險",
    "health": "健康", "healthcare": "醫療", "medical": "醫療", "hospital": "醫院",
    "drug": "藥物", "drugs": "藥物", "vaccine": "疫苗", "vaccines": "疫苗",
    "trial": "試驗", "trials": "試驗", "phase": "期", "phases": "期",
    "approval": "核准", "approvals": "核准", "fda": "FDA", "ema": "EMA",
    "clinical": "臨床", "preclinical": "臨床前", "pipeline": "管線", "pipelines": "管線",
    "indication": "適應症", "indications": "適應症", "therapy": "療法", "therapies": "療法",
    "treatment": "治療", "treatments": "治療", "cure": "治愈", "cures": "治愈",
    "disease": "疾病", "diseases": "疾病", "patient": "病患", "patients": "病患",
    "doctor": "醫生", "doctors": "醫生", "nurse": "護士", "nurses": "護士",
    "hospital": "醫院", "hospitals": "醫院", "clinic": "診所", "clinics": "診所",
    "device": "裝置", "devices": "裝置", "equipment": "設備", "equipments": "設備",
    "diagnostic": "診斷", "diagnostics": "診斷", "imaging": "影像", "imagings": "影像",
    "ai": "AI", "artificial intelligence": "人工智慧", "machine learning": "機器學習",
    "deep learning": "深度學習", "neural network": "神經網路", "transformer": "Transformer",
    "llm": "大型語言模型", "gpt": "GPT", "chatgpt": "ChatGPT", "bert": "BERT",
    "training": "訓練", "inference": "推論", "fine-tuning": "微調", "prompt": "提示詞",
    "token": "Token", "tokens": "Token", "context": "上下文", "window": "視窗",
    "attention": "注意力", "attentions": "注意力", "embedding": "嵌入", "embeddings": "嵌入",
    "vector": "向量", "vectors": "向量", "database": "資料庫", "databases": "資料庫",
    "index": "索引", "indexes": "索引", "search": "搜尋", "searches": "搜尋",
    "retrieval": "檢索", "retrievals": "檢索", "rag": "RAG", "agent": "代理", "agents": "代理",
    "workflow": "工作流", "workflows": "工作流", "automation": "自動化", "automations": "自動化",
    "orchestration": "編排", "orchestrations": "編排", "deployment": "部署",
    "monitoring": "監控", "logging": "日誌", "observability": "可觀測性",
    "scalability": "擴展性", "reliability": "可靠性", "availability": "可用性",
    "latency": "延遲", "throughput": "吞吐量", "bandwidth": "頻寬", "capacity": "容量",
    "server": "伺服器", "servers": "伺服器", "cluster": "叢集", "clusters": "叢集",
    "node": "節點", "nodes": "節點", "pod": "Pod", "pods": "Pod", "container": "容器",
    "kubernetes": "Kubernetes", "k8s": "K8s", "docker": "Docker", "cloud": "雲端",
    "aws": "AWS", "azure": "Azure", "gcp": "GCP", "hybrid": "混合雲", "multi-cloud": "多雲",
    "edge": "邊緣", "iot": "IoT", "5g": "5G", "wifi": "WiFi", "network": "網路",
    "security": "資安", "cybersecurity": "網安", "vulnerability": "漏洞", "exploit": "攻擊",
    "malware": "惡意軟體", "ransomware": "勒索軟體", "phishing": "釣魚攻擊",
    "firewall": "防火牆", "encryption": "加密", "decryption": "解密", "authentication": "驗證",
    "authorization": "授權", "identity": "身分", "access": "存取", "permission": "權限",
    "compliance": "合規", "audit": "稽核", "governance": "治理", "risk": "風險",
    "data": "資料", "dataset": "資料集", "datasets": "資料集", "model": "模型", "models": "模型",
    "algorithm": "演算法", "algorithms": "演算法", "compute": "運算", "computing": "運算",
    "gpu": "GPU", "gpus": "GPU", "cpu": "CPU", "cpus": "CPU", "tpu": "TPU", "tpus": "TPU",
    "memory": "記憶體", "storage": "儲存", "ssd": "SSD", "hdd": "HDD", "nvme": "NVMe",
    "ram": "RAM", "vram": "VRAM", "bandwidth": "頻寬", "latency": "延遲",
    "chip": "晶片", "chips": "晶片", "wafer": "晶圓", "wafers": "晶圓",
    "foundry": "代工廠", "foundries": "代工廠", "fabless": "無晶圓廠",
    "design": "設計", "designs": "設計", "verification": "驗證", "tapeout": "流片",
    "process": "製程", "processes": "製程", "node": "節點", "nm": "奈米",
    "yield": "良率", "yields": "良率", "defect": "缺陷", "defects": "缺陷",
    "packaging": "封裝", "testing": "測試", "assembly": "組裝", "substrate": "基板",
    "interconnect": "互連", "interconnects": "互連", "throughput": "產能",
    "utilization": "利用率", "capacity": "產能", "bottleneck": "瓶頸", "bottlenecks": "瓶頸",
    "supply chain": "供應鏈", "supply chains": "供應鏈", "logistics": "物流",
    "inventory": "庫存", "inventories": "庫存", "shortage": "短缺", "shortages": "短缺",
    "glut": "供過於求", "surplus": "過剩", "surpluses": "過剩",
    "demand": "需求", "demands": "需求", "supply": "供給", "supplies": "供給",
    "order": "訂單", "orders": "訂單", "booking": "預訂", "bookings": "預訂",
    "backlog": "積壓訂單", "backlogs": "積壓訂單", "lead time": "交期", "lead times": "交期",
    "shipment": "出貨", "shipments": "出貨", "delivery": "交貨", "deliveries": "交貨",
    "revenue": "營收", "revenues": "營收", "sales": "銷售", "volume": "量", "volumes": "量",
    "price": "價格", "prices": "價格", "asp": "平均售價", "blended": "混合",
    "margin": "毛利率", "operating margin": "營業利益率", "net margin": "淨利率",
    "eps": "每股盈餘", "pe": "本益比", "pb": "股價淨值比", "roe": "權益報酬率",
    "roa": "資產報酬率", "roic": "投入資本報酬率", "fcf": "自由現金流",
    "dividend": "股利", "dividends": "股利", "yield": "殖利率", "payout": "發放率",
    "buyback": "回購", "buybacks": "回購", "split": "拆股", "splits": "拆股",
    "dilution": "稀釋", "dilutions": "稀釋", "conversion": "轉換", "conversions": "轉換",
    "warrant": "認股權證", "warrants": "認股權證", "option": "選擇權", "options": "選擇權",
    "convertible": "可轉換", "bond": "債券", "bonds": "債券", "preferred": "特別股",
    "common": "普通股", "treasury": "庫藏股", "outstanding": "流通在外",
    "float": "流通股", "market cap": "市值", "enterprise value": "企業價值",
    "ev": "企業價值", "ebitda": "EBITDA", "fcf yield": "自由現金流殖利率",
}


def _offline_translate(titles):
    """用離線字典把英文標題翻成繁體中文。逐則嘗試：成功者翻譯、失敗者保留原文。回傳 list（長度等於輸入）。"""
    result = []
    items = sorted(_OFFLINE_DICT.items(), key=lambda kv: -len(kv[0]))
    for t in titles:
        zh = " " + t.lower() + " "
        used_dict = False
        for en, cn in items:
            if not en:
                continue
            pattern = r"(?<![a-z0-9])" + re.escape(en) + r"(?![a-z0-9])"
            new, n = re.subn(pattern, cn, zh)
            if n:
                zh = new
                used_dict = True
        # 清理縮寫殘留（it's → it s）與孤立標點
                # 保留數字中的小數點 (如 31.5)
                zh = re.sub(r"(?<!\d)\.(?!\d)", "", zh)  # 移除非數字間的點
                zh = re.sub(r"[,'\"，。:：]", "", zh)
        # 移除中文字與中文字之間的空格（保留英文詞組前的空格，如「iOS 和」）
        zh = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", zh)
        # 移除中文與英文之間多餘空格，統一為單一空格
        zh = re.sub(r"\s+", " ", zh).strip()
        zh = zh.strip("'\".,，。")
        if zh and used_dict:
            result.append(zh)
        else:
            # 翻譯失敗：保留原文，避免整批退回
            result.append(t)
    return result

def build_events_text(events):
    """把挑選的事件轉成人類可讀格式。提供給 AI 完整的輸入結構，包含摘要欄位供 AI 參考擴寫。"""
    lines = ["事件："]
    labels = ["I"]
    for i, e in enumerate(events):
        title = e.get('title', '')
        summary = e.get("title") or e.get("url") or e.get("pub", "")
        lines.append(f"事件 {labels[i]}：{title}")
        lines.append(f"  摘要：{summary[:200]}")
        lines.append("")
    return "\n".join(lines)

# ═══════════════════════════════════════════════════════
# Step 3: 呼叫 Hermes LLM（直接 urllib，不經過 Agent）
# ═══════════════════════════════════════════════════════

# 精簡版 System Prompt（~3KB），核心規則不變，移除範例與自我檢查
O1_PROMPT_COMPACT = """你是全球衝擊雷達首席分析師。直接輸出最終分析報告，嚴禁輸出思考過程、推理步驟、計畫、元註解、檢查清單、驗證步驟。報告第一行直接是事件中文標題，不要羅馬數字、不要編號。

【使命】分析全球重大新聞，找出受影響的台灣股票（上市/櫃），提供投資人操作參考。

【寫作風格：手機閱讀優先】
- 目標讀者：看到標題就會繼續讀的人
- 每段最多 2 句，句子要短
- 技術細節濃縮 1 句，只講「誰受影響」
- 用「所以」、「也就是說」連接因果
- 禁止空話（持續觀察、有待追蹤）

【鉤子原則】第一句必須讓讀者知道「這件事對台股有什麼影響」
【開頭先給結果】FB鉤子的第一個子句就是最有衝擊的結果或台股影響（事件原文有數字才用數字），不鋪陳背景、不自我介紹、不用「今天」「大家好」「快訊」「你知道嗎」開場
【一支只講一件事】每則只談這一個事件：摘要與核心影響不得順帶提其他公司的另一則消息或第二個題材；摘要最多 3 句

【嚴禁輸出】報告抬頭、Markdown、分隔線、項目符號（僅受益/受害股可用 •）、-> $ \\ / % 符號
【嚴禁輸出】=== 任何標題 === 格式、深度分析格式、背景與核心衝擊、傳導路徑圖解、受益股深度剖析、受害股深度剖析、產業鏈重組、操作建議與時序 等深度版區塊標記
【嚴禁輸出】範例、模板、佔位符（如 [text]、[公司簡稱] [代號]）、驗證文字、字數檢查過程
【嚴禁輸出】任何方括號內容、任何模板格式、任何占位符
【必須輸出】真實的公司名稱、真實的 4 碼代號、具體的供應鏈關係
【必須輸出】每一行受益/受害股都要有實際公司名、代號、具體原因（約 15-28 字，必須點出產品線、客戶、市占或訂單關係其中之一，例：「CoWoS 先進封裝主力，供應 AI 加速器」；禁止「受惠題材」「利多」這類空泛原因）

【輸出格式】（嚴格遵守，總字數約 700-800 字繁體中文）

標題翻譯：所有英文標題必須翻譯為繁體中文
FB鉤子：報告第一行後、摘要之前，必須輸出一行「FB鉤子：<中文鉤子文字>」（≤45字、單一完整句、口語化、觸發紫色漸層、不含emoji/符號），供 FB 主文直接使用

結構範例（直接照此格式輸出，不要輸出方括號）：

蘋果 iOS 加入持續廣告 引發用戶抓狂
FB鉤子：蘋果 iOS 強推廣告衝擊台股廣告鏈，受益受害股名單在文內

摘要：蘋果在 iOS 系統中加入無法關閉的橫幅廣告，調查顯示約百分之三十的 iOS 用戶表示將減少使用免費 App，間接衝擊依賴行動廣告收入的台灣廠商。東森 (2614) 行動廣告佔營收約百分之十二，91APP (6741) App 內廣告佔營收約百分之八，網家 (8044) 提供廣告過濾與 VPN 服務，預期受惠。

受益股：
• 網家 8044：提供廣告過濾服務
• 亞獅康-KY 6497：付費無廣告健康服務
• 綠界科技 6763：提供無廣告支付方案

受害股：
• 東森 2614：電商與行動廣告營收占比高，預算縮減直接衝擊
• 91APP 6741：零售電商 SaaS，客戶廣告投放縮手拖累加值服務
• 倚天酷碁-創 2432：遊戲內廣告依賴高

核心影響：蘋果強推廣告使免費 App 使用量下滑，行動廣告預算縮減，台灣依賴 App 內廣告的平台營收承壓，廣告過濾與付費訂閱服務商訂單與毛利有機會改善。

影響時序：
短（1週內）：用戶立即表達不滿，廣告點擊率下降
中（1-3月）：開發者調整廣告策略，部分 App 轉向訂閱模式
長（3個月以上）：蘋果可能回饋調整，市場格局趨穩

【資料與數字誠信】（最高優先）
- 你只拿到新聞標題，沒有全文。禁止編造任何事件原文沒有的數字：百分比、金額、營收佔比、用戶數、日期一律不得自行杜撰
- 需要量化時改用定性描述（例：「營收占比偏高」「短期訂單可能增加」），不要寫具體數字
- 上方範例中的數字只是示意格式，禁止沿用到你的報告
- 不得寫出新聞來源、網址或媒體名稱（來源由系統另行附上）
- 與台股關聯薄弱的題材，誠實寫出間接傳導路徑，不要硬湊直接關聯

【標題規則】報告第一行是「一句話標題」：繁體中文、完整一句、約 14-28 字、不加刪節號、不截斷、不用英文原標題。標題必須以台股角度開頭：先寫受影響的台灣族群／供應鏈／台廠（例：「台灣 AI 伺服器鏈」「台廠資安股」），再寫引發的事件；外國公司名只能當事件的一部分並保留關鍵搜尋詞（如公司或產品名），不可是標題唯一主角；標題與全文只能談「事件」區塊那一則新聞
【不確定性保留】事件來源寫「有人提議／建議／呼籲／傳出／研議／考慮／擬」時，標題、FB鉤子、摘要、核心影響都必須保留同樣的不確定詞，寫明尚未採納或未證實；不得寫成已決定、已鎖定或已實施

【台股關聯強化規則】（最高優先之一）
- 核心影響必須寫成「傳導路徑」，一至兩句、合計 150 字內，依序寫：事件 → 影響哪個產業或供應鏈環節 → 哪類台灣廠商的訂單、營收或毛利受影響（方向要明確：增加／減少／承壓／改善）。禁止只寫「利多台股」「受惠」「值得關注」。
- 每檔股票的原因必須有具體依據（產品線、客戶、市占、訂單關係），且是你確知的公開事實；不確定就不要列。寧可少列，也不要編造關係；每側至少 1 檔，沒有把握的第 2、3 檔直接省略。
- 不確定的營收占比、金額、百分比一律不寫，用定性描述。
- 若事件與台股只有間接關聯，核心影響要誠實寫出「間接」二字與實際傳導環節，不得硬湊。

【關鍵規則 - 股票格式】
- 格式：公司簡稱 + 空格 + 4碼代號（例：台積電 2330）
- 嚴禁代號在前、名稱在後
- 代號必須為 4 位數字，且存在於提供的清單中
- 股價由系統自動注入，請勿自行填寫
- 每事件受益/受害股各最多 3 檔
- 只准台灣上市/櫃個股，禁止外國公司
- 配對錯誤（名稱與代號不符）會被整行刪除
- 禁止使用 -> $ \\ / % 等符號
- 禁止使用百分號，改用「百分之十」等中文"""

# 完整版保留給 fallback（不常用）
O1_PROMPT = O1_PROMPT_COMPACT

def http_call(url, token, messages, timeout=1800):
    """直接用 urllib 發 HTTP POST streaming，回傳拼接後文字"""
    payload = {
        "model": "openclaw",
        "messages": messages,
        "max_tokens": 7000,
        "temperature": 0.3,
        "stream": True
    }
    req = urllib.request.Request(url,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json"},
        method="POST")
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
                delta = ((chunk.get("choices") or [{}])[0] or {}).get("delta", {}).get("content", "")
                if delta:
                    full += delta
            except json.JSONDecodeError:
                pass
        return full

try:  # 2026-12-09：共用 LLM 守門（串行化／退避／熔斷／探針快取）；載入失敗則維持舊行為
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import llm_guard
except Exception:
    llm_guard = None


_PROBE_ERR = ""  # 本行程最近一次探針失敗原因（HTTP 代碼／例外類別）；快取命中且非本行程探測時為空


def _probe_hermes_health():
    """探針結果快取（成功 300s／失敗 120s）：同一輪多個事件、多次重試不再各打一次探針。"""
    _url = os.environ.get("HERMES_LLM_URL", "").strip()
    if llm_guard and _url:
        _c = llm_guard.probe_cache_get(_url)
        if _c is not None:
            return _c
        _ok = _probe_hermes_health_raw()
        llm_guard.probe_cache_set(_url, _ok)
        return _ok
    return _probe_hermes_health_raw()


def _probe_hermes_health_raw():
    """發送極小 prompt 測試 Hermes LLM 是否存活，避免大 prompt 卡死。
    加入 429/5xx 重試（NIM 限流時探針常被 429 擋掉而誤判為不健康）。"""
    global _PROBE_ERR
    _PROBE_ERR = ""
    url = os.environ.get("HERMES_LLM_URL", "").strip()
    token = os.environ.get("HERMES_LLM_TOKEN", "").strip()
    if not url:
        return False
    payload = {
        "model": os.environ.get("HERMES_LLM_MODEL", "openclaw"),
        "messages": [{"role": "user", "content": "OK"}],
        "max_tokens": 10,
        "temperature": 0.1,
        "stream": True
    }
    req = urllib.request.Request(url,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST")
    max_attempts = 4
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=15, context=CTX) as r:
                for line in r:
                    if line.startswith(b"data: ") and b"[DONE]" not in line:
                        return True
            return True
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < max_attempts - 1:
                delay = 20 * (attempt + 1)
                time.sleep(delay)
                continue
            _PROBE_ERR = f"HTTP {e.code}"
            log(f"  Hermes 健康探針 {_PROBE_ERR}（嘗試 {attempt+1}/{max_attempts}）")
            return False
        except Exception as e:
            if attempt < max_attempts - 1:
                time.sleep(15)
                continue
            _PROBE_ERR = f"連線失敗 {type(e).__name__}"
            log(f"  Hermes 健康探針{_PROBE_ERR}（嘗試 {attempt+1}/{max_attempts}）")
            return False
    return False


def hermes_llm_call(system_msg, user_msg, max_tokens=7000, timeout=120, min_length=200, max_retries=3):
    """串行化包裝：同一時間只有一個排程腳本在打 LLM（跨行程檔案鎖 + 最小間隔）。"""
    if llm_guard is None:
        return _hermes_llm_call_impl(system_msg, user_msg, max_tokens, timeout, min_length, max_retries)
    with llm_guard.serialize("hermes_llm_call"):
        return _hermes_llm_call_impl(system_msg, user_msg, max_tokens, timeout, min_length, max_retries)


def _hermes_llm_call_impl(system_msg, user_msg, max_tokens=7000, timeout=120, min_length=200, max_retries=3):
    """第二層 fallback：呼叫 Hermes 本地 LLM API（透過環境變數 HERMES_LLM_URL
    與 HERMES_LLM_TOKEN 設定，未設定時直接回傳 None）。
    支援主模型 + fallback 模型雙重嘗試：主模型失敗時自動切換 fallback。
    先做健康探針，再發送大 prompt，加入指數退避 + 抖動。
    內容需 ≥300 字才算成功（NIM 降級時可能只回傳 300-450 字）。"""
    url = os.environ.get("HERMES_LLM_URL", "").strip()
    token = os.environ.get("HERMES_LLM_TOKEN", "").strip()
    if not url:
        return None

    # 模型列表：主模型 + fallback（若設定）
    models = [os.environ.get("HERMES_LLM_MODEL", "openclaw")]
    fallback_model = os.environ.get("HERMES_LLM_FALLBACK_MODEL", "").strip()
    fallback_url = os.environ.get("HERMES_LLM_FALLBACK_URL", "").strip()
    if fallback_model:
        models.append(fallback_model)
    # fallback 使用同一 endpoint，除非另有設定
    fallback_urls = [url] * len(models)
    if fallback_url:
        fallback_urls[-1] = fallback_url

    # 標籤跟著模型走：主模型被移出清單後，備援不得印成「主模型」
    labels = ["主模型"] + ([f"fallback({fallback_model})"] if fallback_model else [])

    # 第三層（2026-12-27）：排在最後，前面各層都失敗才會輪到；URL／token 未設定就沿用主端點
    fallback2 = os.environ.get("HERMES_LLM_FALLBACK2_MODEL", "").strip()
    if fallback2:
        models.append(fallback2)
        fallback_urls.append(os.environ.get("HERMES_LLM_FALLBACK2_URL", "").strip() or url)
        labels.append(f"fallback2({fallback2})")

    # 1. 健康探針（只探主模型 endpoint）
    if not _probe_hermes_health():
        why = _PROBE_ERR or "失敗（快取結果，代碼見前次探針 log）"
        log(f"  主模型({models[0]}) 失敗：健康探針 {why}，{'改走 fallback' if len(models) > 1 else '無備援'}")
        if len(models) > 1:
            models = models[1:]; fallback_urls = fallback_urls[1:]; labels = labels[1:]
        else:
            return None

    fallback_token = os.environ.get("HERMES_LLM_FALLBACK_TOKEN", "").strip() or token
    fallback2_token = os.environ.get("HERMES_LLM_FALLBACK2_TOKEN", "").strip() or token
    tokens = [fallback_token if m == fallback_model and fallback_model else
              fallback2_token if m == fallback2 and fallback2 else token for m in models]
    for model_idx, (model, model_url, model_token) in enumerate(zip(models, fallback_urls, tokens)):
        label = labels[model_idx]
        if llm_guard and llm_guard.breaker_open(model_url, model):
            log(f"  {label} 熔斷器開路中（近期連續失敗），直接略過")
            continue
        log(f"  嘗試 {label}...")

        payload = {
            "model": model,
            "messages": [{"role": "system", "content": system_msg},
                         {"role": "user",   "content": user_msg}],
            "max_tokens": max_tokens,
            "temperature": 0.3,
            "stream": True
        }
        if fallback2 and model == fallback2 and os.environ.get("HERMES_LLM_FALLBACK2_DISABLE_THINKING", "").strip() == "1":
            payload["chat_template_kwargs"] = {"enable_thinking": False}  # 推理模型不關思考，正文會是空的
        req = urllib.request.Request(model_url,
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {model_token}",
                     "Content-Type": "application/json"},
            method="POST")

        for attempt in range(max_retries):
            _ra = None
            try:
                with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                    full_content = ""
                    full_reasoning = ""
                    for line in r:
                        line = line.decode("utf-8").strip()
                        if not line.startswith("data: "):
                            continue
                        payload_str = line[6:]
                        if payload_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(payload_str)
                            delta = ((chunk.get("choices") or [{}])[0] or {}).get("delta", {}) or {}
                            content_delta = delta.get("content", "")
                            reasoning_delta = delta.get("reasoning_content", "")
                            if content_delta:
                                full_content += content_delta
                            if reasoning_delta:
                                full_reasoning += reasoning_delta
                        except json.JSONDecodeError:
                            pass
                    # 推理模型（nemotron）會把報告放 content、思考放 reasoning_content。
                    # 以 content 為優先；若 content 為空但 reasoning_content 有值，使用它。
                    if full_content.strip():
                        full = full_content
                    elif full_reasoning.strip():
                        full = full_reasoning
                    else:
                        full = ""
                    # 保守清理（只移除明顯的 meta 敘述，不截斷標記前內容）
                    full = strip_reasoning(full)
                    if full and len(full) >= min_length:
                        log(f"  {label} 成功（{len(full)} 字）")
                        if llm_guard:
                            llm_guard.breaker_record(model_url, model, True)
                        return full
                    elif full:
                        log(f"  {label} 回傳過短（{len(full)} 字，需 ≥{min_length}），重試 {attempt+1}/{max_retries}")
                    else:
                        log(f"  {label} 空回傳，重試 {attempt+1}/{max_retries}")
            except urllib.error.HTTPError as e:
                _cls = llm_guard.http_class(e.code) if llm_guard else "retry"
                _ra = llm_guard.retry_after_of(e) if llm_guard else None
                log(f"  {label} HTTP {e.code}（{_cls}）（嘗試 {attempt+1}/{max_retries}）")
                if _cls == "permanent":  # 400/401/403/404/422：重試無意義，直接換下一個模型
                    break
            except Exception as e:
                log(f"  {label} 失敗（嘗試 {attempt+1}/{max_retries}）：{e}")

            if attempt < max_retries - 1:
                # 指數退避 + full jitter，尊重 Retry-After（429）；上限 120s
                if llm_guard:
                    wait = round(llm_guard.backoff_delay(attempt, _ra))
                else:
                    wait = 10 * (2 ** attempt) + random.randint(0, 5)
                log(f"  等待 {wait}s 後重試...")
                time.sleep(wait)

        # 這個模型全部重試失敗，嘗試下一個模型
        if llm_guard:
            llm_guard.breaker_record(model_url, model, False)
        log(f"  {label} 全部 {max_retries} 次重試失敗，{'切換 fallback' if model_idx < len(models) - 1 else '無更多模型'}")

    return None


def _is_llm_title(t):
    """模型寫的一句話標題是否可直接採用（排除思考過程、區段行、prompt 範例）。"""
    from report_guards import has_english_residue
    return (8 <= len(t) <= 40 and len(re.findall(r"[\u4e00-\u9fff]", t)) >= 6 and _title_ok(t)
            and not re.search(r"[：:<>\[\]【】=。]", t) and not has_english_residue(t)
            and not any(w in t for w in ("標題", "格式", "輸出", "報告", "範例", "字數", "蘋果 iOS 加入持續廣告", "好的", "我先", "我們", "首先", "以下", "接下來", "思考")))


def strip_reasoning(text: str) -> str:
    """切掉思考過程；2026-12-10：緊鄰「摘要：」之前的中文標題與 FB鉤子行屬於報告，一併保留
    （原本整行丟掉 → 改用離線字典半英文標題 → 標題守門失敗整輪重生成；FB 主文也只能用罐頭鉤子）。"""
    body = _cut_reasoning(text)
    if not body:
        return body
    head = [l.strip().strip("*# ") for l in text[:max(text.rfind(body), 0)].split("\n")]
    head = [l for l in head if l][-2:]
    keep = []
    if head and head[-1].startswith("FB鉤子："):
        hook = head.pop()
        if "<" not in hook and 8 <= len(re.findall(r"[\u4e00-\u9fff]", hook)) and len(hook) <= 65:
            keep = [hook]
    if head and _is_llm_title(head[-1]):
        keep.insert(0, head[-1])
    return "\n".join(keep + [body])


def _cut_reasoning(text: str) -> str:
    """萃取 nemotron 等推理模型的結構化報告段。
    nemotron 把 thinking 與報告都放在 reasoning_content，需要切分：
    找到最後一個完整的報告結構（所有必要標記按序出現），而非 thinking 規劃階段的第一次出現。"""
    if not text:
        return text
    
    # 完整報告必須包含的標記（按順序）
    required_markers = ["摘要：", "受益股：", "受害股：", "核心影響：", "影響時序："]
    
    # 策略：從後往前找「摘要：」，檢查其後是否包含所有標記
    # 這能跳過 thinking 階段的規劃性標記，定位到最終輸出區塊
    last_summary_pos = -1
    while True:
        pos = text.find("摘要：", last_summary_pos + 1)
        if pos == -1:
            break
        last_summary_pos = pos
    
    if last_summary_pos == -1:
        # 找不到「摘要：」，嘗試舊邏輯（相容舊版模型）
        primary_markers = ["摘要：", "受益股：", "受害股：", "核心影響：", "影響時序："]
        cut_pos = -1
        for m in primary_markers:
            pos = text.find(m)
            if pos != -1:
                cut_pos = pos
                break
        if cut_pos == -1:
            return ""
        line_start = text.rfind("\n", 0, cut_pos) + 1
        return text[line_start:].strip()
    
    # 從最後一個「摘要：」所在行開始，驗證後續是否包含所有標記
    line_start = text.rfind("\n", 0, last_summary_pos) + 1
    candidate = text[line_start:].strip()
    
    # 驗證候選區塊是否包含所有必要標記
    if all(m in candidate for m in required_markers):
        return candidate
    
    # 若最後一個「摘要：」後不完整，嘗試倒數第二個，以此類推（最多回溯 5 次）
    search_pos = last_summary_pos
    for _ in range(5):
        pos = text.rfind("摘要：", 0, search_pos)
        if pos == -1:
            break
        search_pos = pos
        line_start = text.rfind("\n", 0, pos) + 1
        candidate = text[line_start:].strip()
        if all(m in candidate for m in required_markers):
            return candidate
    
    # 都失敗：退回舊邏輯（從第一個標記切）
    primary_markers = ["摘要：", "受益股：", "受害股：", "核心影響：", "影響時序："]
    cut_pos = -1
    for m in primary_markers:
        pos = text.find(m)
        if pos != -1:
            cut_pos = pos
            break
    if cut_pos == -1:
        return ""
    line_start = text.rfind("\n", 0, cut_pos) + 1
    return text[line_start:].strip()


def call_ai(events_text, events):
    """LLM 呼叫鏈：依 LLM_PROVIDERS 設定順序嘗試 → write_fallback(alert，不發罐頭包)。
    LLM 全部失敗時回傳 (None, 'SKIP') 供 main() 抑制 FB 發文，避免污染粉專。
    各層最多重試 3 次，Hermes LLM 內容需 ≥500 字才算成功。"""
    stock_list_text = load_stock_list_for_prompt(events)
    system_with_stock = O1_PROMPT + f"""

【已驗證的台灣上市/櫃公司完整清單】
以下代號的公司是真實存在的台灣上市/櫃個股，請僅從這些公司中選擇受益股與受害股，絕不發明清單中沒有的公司：
{stock_list_text}


"""
    user_content = f"事件：\n{events_text}\n\n（股價將由系統在分析後自動查詢，請專注在事件影響分析）"

    # 依 LLM_PROVIDERS 設定順序嘗試
    for provider_name, cfg in LLM_PROVIDERS.items():
        if not cfg.get("enabled", False):
            continue
        
        if provider_name == "o2":
            token = ENV.get(cfg["token_env"], "")
            if not token:
                log(f"  {provider_name} 未設定 token，略過")
                continue
            log(f"呼叫 {provider_name}（600s timeout，經 shell executor，最多重試 3 次）...")
            result = openclaw_shell_call(
                cfg["url"], token,
                system_with_stock, user_content,
                max_tokens=7000, timeout=600, max_retries=3
            )
            if result:
                log(f"  {provider_name} 成功（{len(result)} 字）")
                return result, provider_name.upper()
            else:
                log(f"  {provider_name} 失敗（已重試 3 次）")
        
        elif provider_name == "hermes":
            log(f"呼叫 {provider_name}（180s timeout，最多重試 5 次，需 ≥300 字）...")
            result = hermes_llm_call(
                system_with_stock, user_content,
                max_tokens=7000, timeout=180, min_length=300, max_retries=5
            )
            if result:
                log(f"  {provider_name} 成功（{len(result)} 字）")
                return result, provider_name.upper()
            else:
                log(f"  {provider_name} 失敗（已重試 5 次）")
        
        # 未來可擴充其他 provider
        else:
            log(f"  未知 provider: {provider_name}，略過")

    # 所有啟用的 provider 都失敗
    log("所有啟用的 LLM 都無回應，回傳 alert 報告，抑制 FB 發文")
    return write_fallback(events_text), "SKIP"

def write_fallback(events_text):
    """所有 LLM 都失敗時的 alert 報告。**嚴禁**偽造受益/受害股清單，避免污染粉專。
    回傳值明確標示為降級報告，由 main() 判斷為 SKIP 後跳過 FB 發文。"""
    today = TODAY
    lines = []
    lines.append(f"I. 服務降級通知\n")
    lines.append("核心影響：全球衝擊雷達今日的 AI 分析服務全部失敗，無法產出事件影響分析。\n")
    lines.append("\n")
    lines.append("原因：Hermes LLM 無回應（OpenClaw 連線異常或 LLM 服務離線）。\n")
    lines.append("\n")
    lines.append("本次新聞事件（未分析）：\n")
    lines.append(events_text.strip() + "\n")
    lines.append("\n")
    lines.append("III. 處置\n")
    lines.append("系統今日不會發布空白或罐頭內容至 FB 粉專，等 LLM 服務恢復後自動補跑。\n")
    return "".join(lines)

# ════════════════════════════════════════════════════════
# Step 4: 修正報告格式 + 注入股價
# ════════════════════════════════════════════════════════

def normalize_to_brief_format(text: str) -> str:
    """將深度分析格式（=== 事件標題 ===、=== 背景與核心衝擊 === 等）轉為快訊版格式（FB鉤子：、摘要：、受益股：、受害股：、核心影響：、影響時序：）。
    nemotron 推理模型傾向輸出深度格式，此函數自動萃取關鍵資訊重組。
    支援兩種深度格式：
    1. === 標記格式：=== 事件標題 === 後接內容
    2. 段落格式：標題後直接列出「背景與核心衝擊」、「傳導路徑圖解」等區塊標題（無 ===）"""
    if not text:
        return text
    
    import re
    
    # 檢查是否已為快訊版格式（含 FB鉤子）
    if all(m in text for m in ["FB鉤子：", "摘要：", "受益股：", "受害股：", "核心影響：", "影響時序："]):
        return text
    
    # 檢查是否為深度格式（有 === 區塊標記 或 段落式區塊標題）
    deep_markers = ["背景與核心衝擊", "傳導路徑圖解", "受益股深度剖析", "受害股深度剖析", "產業鏈重組與關鍵變數", "操作建議與時序"]
    has_deep_markers = any(m in text for m in deep_markers)
    
    if "=== 事件標題 ===" not in text and "=== 背景與核心衝擊 ===" not in text and not has_deep_markers:
        # 非深度格式也非快訊格式，回傳原文讓格式閘決定
        return text
    
    # 深度格式解析
    result_lines = []
    
    # 1. 事件標題
    title_match = re.search(r'=== 事件標題 ===\s*\n([^\n]+)', text)
    if title_match:
        result_lines.append(title_match.group(1).strip())
    else:
        # 段落格式：第一行可能就是標題
        first_line = text.strip().split('\n')[0]
        if first_line and not any(m in first_line for m in deep_markers):
            result_lines.append(first_line)
    
    # 產生 FB 鉤子（從標題提取關鍵字）
    def _gen_fb_hook(title_text):
        if not title_text:
            return "全球重大事件重塑台股獲利結構，受益受害股名單在文內"
        # 移除羅馬數字前綴（I. II. III.）
        import re
        title_text = re.sub(r'^\s*I[IVX]*\.\s*', '', title_text)
        geo_kw = ["美國", "中國", "歐洲", "日本", "韓國", "台灣", "義大利", "德國", "法國", "英國", "印度", "加拿大", "澳洲", "巴西", "墨西哥"]
        industry_kw = ["AI", "iOS", "Android", "半導體", "晶圓", "封測", "記憶體", "電力", "綠能", "核能", "太陽能", "風電", "電池", "資安", "雲端", "伺服器", "手機", "電動車", "面板", "鋼鐵", "石化", "紡織", "生技", "醫療", "金融", "銀行", "保險"]
        action_kw = ["投票", "通過", "禁令", "制裁", "關稅", "補貼", "收購", "合併", "斷供", "漲價", "降價", "爆雷", "裁員", "擴產", "減產", "斷鏈", "重組", "上市", "下市"]
        kw = ""
        for k in geo_kw:
            if k in title_text:
                kw = k
                break
        if not kw:
            for k in industry_kw:
                if k in title_text:
                    kw = k
                    break
        if not kw:
            for k in action_kw:
                if k in title_text:
                    kw = k
                    break
        if kw:
            hook = f"{kw}最新動作衝擊台股，受益受害股名單在文內"
        else:
            fallback = title_text[:12].strip()
            hook = f"{fallback}衝擊台股，受益受害股名單在文內"
        if len(hook) > 45:
            hook = hook[:42] + "…"
        return hook
    
    # 取得標題文字
    title_for_hook = ""
    if title_match:
        title_for_hook = title_match.group(1).strip()
    else:
        first_line = text.strip().split('\n')[0]
        if first_line and not any(m in first_line for m in deep_markers):
            title_for_hook = first_line
    
    fb_hook = _gen_fb_hook(title_for_hook)
    result_lines.append(f"FB鉤子：{fb_hook}")

    # 2. 摘要：從各區塊提取
    summary = ""
    # 先試 === 格式
    for section in ["背景與核心衝擊", "傳導路徑圖解", "產業鏈重組與關鍵變數", "操作建議與時序"]:
        m = re.search(r'===\s*' + re.escape(section) + r'\s*===\s*\n([^\n]+)', text)
        if m:
            summary = m.group(1).strip()
            break
    if not summary:
        # 再試段落格式：區塊標題後的第一段文字
        for section in deep_markers:
            pattern = re.escape(section) + r'[\s：:]*\n?([^\n]+)'
            m = re.search(pattern, text)
            if m:
                summary = m.group(1).strip()
                break
    if not summary:
        # 嘗試從前段文字取
        m = re.search(r'=== 事件標題 ===\s*\n[^\n]+\n\n([^\n]+)', text)
        if m:
            summary = m.group(1).strip()
    if summary:
        result_lines.append(f"摘要：{summary}")
    
    # 3. 受益股：從 === 受益股深度剖析 === 或段落格式
    benefits = []
    # 先試 === 格式
    benefit_match = re.search(r'=== 受益股深度剖析 ===\s*\n(.+?)(?=\n===|\Z)', text, re.DOTALL)
    if not benefit_match:
        # 段落格式
        benefit_match = re.search(r'受益股深度剖析[\s：:]*\n?(.+?)(?=\n受害股深度剖析|\n產業鏈重組|\n操作建議|\n===|\Z)', text, re.DOTALL)
    if benefit_match:
        benefit_text = benefit_match.group(1)
        for line in benefit_text.split('\n'):
            line = line.strip()
            if not line or line.startswith('===') or line in deep_markers:
                continue
            m = re.match(r'([^\d:：]+)\s*(\d{4})\s*[：:]\s*(.*)', line)
            if m:
                name_part = m.group(1).strip(' •-')
                code = m.group(2)
                reason = m.group(3).strip() if m.group(3) else '受惠 AI 供應鏈需求'
                benefits.append(f"• {name_part} {code}：{reason}")
            else:
                codes = re.findall(r'\b(\d{4})\b', line)
                if codes:
                    name_part = re.sub(r'\b\d{4}\b', '', line).strip(' ：:•-')
                    benefits.append(f"• {name_part} {codes[0]}：受惠 AI 供應鏈需求")
    
    if benefits:
        result_lines.append("受益股：")
        result_lines.extend(benefits[:3])
    
    # 4. 受害股
    harms = []
    harm_match = re.search(r'=== 受害股深度剖析 ===\s*\n(.+?)(?=\n===|\Z)', text, re.DOTALL)
    if not harm_match:
        harm_match = re.search(r'受害股深度剖析[\s：:]*\n?(.+?)(?=\n產業鏈重組|\n操作建議|\n===|\Z)', text, re.DOTALL)
    if harm_match:
        harm_text = harm_match.group(1)
        for line in harm_text.split('\n'):
            line = line.strip()
            if not line or line.startswith('===') or line in deep_markers:
                continue
            m = re.match(r'([^\d:：]+)\s*(\d{4})\s*[：:]\s*(.*)', line)
            if m:
                name_part = m.group(1).strip(' •-')
                code = m.group(2)
                reason = m.group(3).strip() if m.group(3) else '傳統業務被 AI 替代'
                harms.append(f"• {name_part} {code}：{reason}")
            else:
                codes = re.findall(r'\b(\d{4})\b', line)
                if codes:
                    name_part = re.sub(r'\b\d{4}\b', '', line).strip(' ：:•-')
                    harms.append(f"• {name_part} {codes[0]}：傳統業務被 AI 替代")
    
    if harms:
        result_lines.append("受害股：")
        result_lines.extend(harms[:3])
    
    # 5. 核心影響
    core = ""
    for section in ["背景與核心衝擊", "傳導路徑圖解", "產業鏈重組與關鍵變數"]:
        m = re.search(r'===\s*' + re.escape(section) + r'\s*===\s*\n(.+?)(?=\n===|\Z)', text, re.DOTALL)
        if m:
            core = m.group(1).strip()[:200]
            break
    if not core:
        # 段落格式
        for section in ["背景與核心衝擊", "傳導路徑圖解", "產業鏈重組與關鍵變數"]:
            pattern = re.escape(section) + r'[\s：:]*\n?(.+?)(?=\n(?:背景|傳導|受益|受害|產業|操作)|\n===|\Z)'
            m = re.search(pattern, text, re.DOTALL)
            if m:
                core = m.group(1).strip()[:200]
                break
    if not core:
        core = "AI 發展重塑供應鏈結構，受益與受害股明確分化。"
    result_lines.append(f"核心影響：{core}")
    
    # 6. 影響時序
    timing = ""
    m = re.search(r'=== 操作建議與時序 ===\s*\n(.+?)(?=\n===|\Z)', text, re.DOTALL)
    if not m:
        m = re.search(r'操作建議與時序[\s：:]*\n?(.+?)(?=\n===|\Z)', text, re.DOTALL)
    if m:
        timing = m.group(1).strip()[:200]
    if not timing:
        timing = "短（1週內）：題材股短線發酵\n中（1-3月）：供應鏈實單反映營收\n長（3個月以上）：生態系統成長引擎"
    result_lines.append(f"影響時序：\n{timing}")
    
    return "\n".join(result_lines)


def fix_report(text):
    text = text.replace("NT$", "NT").replace("**", "")
    for s in ["->", "→", "\\\\"]:
        text = text.replace(s, "")
    # 移除 AI 錯誤加入的現價標記（股價由系統自動注入）
    text = re.sub(r'\(現價\s*NT\s*[:$]?\s*\d+(?:\.\d+)?\)', '', text)
    def rp(m):
        return f"NT {m.group(1)}.{m.group(2)}00"
    text = re.sub(r'NT (\d+)\.(\d)($|\D)', rp, text)
    return text


# --- 標題中文化守門（驗收器「標題已翻譯」：中文字數 >= 英文字母數） ---
def _title_ok(t):
    zh = len(re.findall(r"[一-鿿]", t))
    return len(re.findall(r"[A-Za-z]", t)) <= zh

def _clauses(s):
    # 2026-12-11：夾在英數之間的「.」與千分位「,」不是斷句（1.1.1.1、Node.js、1,000）
    parts = re.split(r"[，。；;!！?？]|,(?!\d{3})|(?<![A-Za-z0-9])\.|\.(?![A-Za-z0-9])", s)
    return [c.strip(" 　:：、") for c in parts if c.strip()]

def sanitize_event_titles(text):
    """驗收器要求事件標題中文字數 >= 英文字母數。標題不達標時，改用同一事件
    「摘要：」或「核心影響：」的第一個中文子句（8–40 字；整句不截時可到 50 字）作為標題，不靠 LLM、不靠軟性放行。"""
    from report_guards import has_english_residue
    lines = text.split("\n")
    heads = [i for i, l in enumerate(lines) if re.match(r"^\s*[IVX]+\.\s+\S", l)]
    for n, i in enumerate(heads):
        m = re.match(r"^(\s*[IVX]+\.\s+)(.+)$", lines[i])
        title = m.group(2).strip()
        # 2026-12-10：字數比過門檻仍中英混雜（local 大型…是 here?）者一併中文化
        gate_ok = _title_ok(title)
        if gate_ok and not has_english_residue(title):
            continue
        end = heads[n + 1] if n + 1 < len(heads) else len(lines)
        block = "\n".join(lines[i + 1:end])
        new = loose = None  # new＝乾淨子句；loose＝僅過驗收門檻的備案
        for key in ("摘要：", "核心影響：", "FB鉤子："):
            km = re.search(key + r"(.+)", block)
            if not km:
                continue
            for c in _clauses(km.group(1)):
                cands = [c] + [c[:m2.start()] for m2 in re.finditer(r"[、與和及並且而]|\s", c)][::-1]
                for cand in cands:
                    cand = cand.strip(" 　、")
                    if cand.startswith(("若", "如", "雖", "由於", "因", "但", "並", "隨著")):
                        continue  # 半句不能當標題
                    if cand != c and re.search(r"[A-Za-z0-9]$", cand):
                        continue
                    if (8 <= len(cand) <= (50 if cand == c else 40) and len(re.findall(r"[\u4e00-\u9fff]", cand)) >= 6
                            and _title_ok(cand)):
                        loose = loose or cand
                        if has_english_residue(cand):
                            continue
                        new = cand
                        break
                if new:
                    break
            if new:
                break
        # 原標題連驗收都過不了才退用備案；否則寧可維持原樣
        new = new or (None if gate_ok else loose)
        if new:
            lines[i] = m.group(1) + new
    return "\n".join(lines)


def ensure_event_title(text, selected):
    """單事件模式時，模型被 prompt 禁止輸出 I. 前綴，但 build_static_site 的
    parse_report() 依賴 I. 標題分割事件。此函數：
    1. 砍掉模型尾端的英文自我檢討（Check constraints / Looks good / Need to shorten 等 chain-of-thought）
    2. 若報告開頭不是 I. 標題，自動補上「I. <事件標題>」前綴
    多事件模式不影響（原本就有 I./II./III.）。
    """
    if not selected:
        return text

    # 1. 砍掉英文自我檢討（chain-of-thought 洩漏在「影響時序：」之後的英文檢討）
    #    在最後一個結構標記（影響時序：）之後，若出現英文指示詞即截斷
    eng_meta_indicators = [
        "Check constraints:", "Looks good", "Need to shorten", "Count:",
        "Expanded Summary", "I need to expand", "This looks short",
        "Looks okay", "The prompt says",
    ]
    lowest_pos = -1
    for ind in eng_meta_indicators:
        pos = text.find(ind)
        if pos != -1:
            # 只處理在「影響時序：」之後出現的英文檢討
            tl = text.find("影響時序：")
            if tl != -1 and pos > tl:
                lowest_pos = pos if lowest_pos == -1 else min(lowest_pos, pos)
    if lowest_pos != -1:
        text = text[:lowest_pos].rstrip()

    # 2. 補事件標題前綴（僅單事件、且開頭不是羅馬數字）
    if len(selected) == 1 and not re.match(r'^\s*I[IVX]*\.\s', text):
        first = text.lstrip().split("\n", 1)[0].strip()
        if _is_llm_title(first):  # 模型自己寫的中文標題優先
            return f"I. {text.lstrip()}"
        title = selected[0].get('title', '')
        # 標題可能是英文（未翻譯成功時），統一加上
        text = f"I. {title}\n{text}"

    return text


def validate_report_structure(text, min_events=3):
    """驗證報告結構：必須有 min_events 個事件，每個事件需含標題(I./II./III.)+FB鉤子+摘要+受益股+受害股+核心影響+影響時序"""
    required_sections = ["FB鉤子：", "摘要：", "受益股：", "受害股：", "核心影響：", "影響時序："]
    roman_headers = ["I.", "II.", "III."]
    
    # 檢查有無 Roman numeral 標題（以實際找到的事件數為準）
    found_headers = [h for h in roman_headers if h in text]
    actual_events = len(found_headers)
    if actual_events < min_events:
        return False, f"缺少事件標題（找到 {actual_events}/{min_events} 個）"
    
    # 檢查每個必要區段至少出現 actual_events 次（以實際事件數為準）
    for section in required_sections:
        count = text.count(section)
        if count < actual_events:
            return False, f"區段「{section}」只出現 {count} 次（需 ≥{actual_events}）"
    
    # 檢查受益股/受害股各至少有實際股票代號（在對應區段內）
    import re
    benefit_sections = re.findall(r'受益股：(.*?)(?=受害股：|核心影響：|影響時序：|[IVX]+\.|$)', text, re.DOTALL)
    harm_sections = re.findall(r'受害股：(.*?)(?=核心影響：|影響時序：|[IVX]+\.|$)', text, re.DOTALL)
    benefit_codes = set()
    for sec in benefit_sections:
        benefit_codes.update([c for c in re.findall(r'([0-9]{4})', sec) if not c.startswith(('19','20'))])
    harm_codes = set()
    for sec in harm_sections:
        harm_codes.update([c for c in re.findall(r'([0-9]{4})', sec) if not c.startswith(('19','20'))])
    if len(benefit_codes) < actual_events or len(harm_codes) < actual_events:
        return False, f"受益股代號 {len(benefit_codes)} 個、受害股代號 {len(harm_codes)} 個（需各 ≥{actual_events}）"
    
    # 檢查是否為 chain-of-thought（包含大量推理關鍵字）
    cot_indicators = ["思考", "推理", "分析如下", "步驟", "首先", "其次", "最後", "綜上所述"]
    cot_count = sum(1 for ind in cot_indicators if ind in text)
    if cot_count >= 3:
        return False, f"疑似 chain-of-thought 內容（推理關鍵字命中 {cot_count} 次）"
    
    return True, "結構驗證通過"

def yahoo_price(sym):
    try:
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&range=1d"
        r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(r, timeout=8, context=CTX) as resp:
            return json.loads(resp.read().decode())["chart"]["result"][0]["meta"]["regularMarketPrice"]
    except:
        return None

def inject_prices(text):
    """從 STOCK_CACHE 找出真正存在的代號，再查股價注入
    支援兩種格式：
    1. 正確格式：名稱 代號（如：台積電 2330）
    2. 兼容舊格式：代號 名稱（如：2330 台積電）"""
    # 排除年份（19xx, 20xx）與其他非股票代號
    found = re.findall(r'(?<![0-9])([0-9]{4})(?![0-9])', text)
    uniq = [c for c in dict.fromkeys(found) if c in STOCK_CACHE and not c.startswith(('19','20'))]
    fetched = {}
    for code in uniq:
        sym = f"{code}.TW"
        p = yahoo_price(sym)
        name = STOCK_CACHE.get(code, code)
        if p:
            fetched[code] = (name, p)
            log(f"  股價：{name} {code} NT {p:.2f}")
        else:
            for variant in [f"{code}.TWO", f"{code}.TB", None]:
                if variant:
                    try:
                        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{variant}?interval=1m&range=1d"
                        r2 = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
                        with urllib.request.urlopen(r2, timeout=8, context=CTX) as resp2:
                            pp = json.loads(resp2.read().decode())["chart"]["result"][0]["meta"]["regularMarketPrice"]
                            fetched[code] = (name, pp)
                            log(f"  股價（{variant}）：{name} {code} NT {pp:.2f}")
                            break
                    except:
                        pass

    result = text
    for code in sorted(fetched.keys(), key=len, reverse=True):
        name, p = fetched[code]
        
        # 格式 1：名稱 [代號] - 標準格式
        pat_bracket = re.compile(rf'({re.escape(name)})\s*\[({re.escape(code)})\]')
        # 格式 2：名稱 代號 非數字 - 標準格式（後面接標點或換行）
        pat_plain = re.compile(rf'({re.escape(name)})\s+({re.escape(code)})(\D)')
        # 格式 3：代號 名稱 - 兼容舊格式（AI 可能輸出錯誤順序）
        pat_reversed = re.compile(rf'({re.escape(code)})\s+({re.escape(name)})(\D)')

        def add_price_std(m):
            return m.group(1) + " " + m.group(2) + f" (現價 NT {p:.0f})" + (m.group(3) if len(m.groups()) > 2 else "")

        def add_price_rev(m):
            return m.group(1) + " " + m.group(2) + f" (現價 NT {p:.0f})" + (m.group(3) if len(m.groups()) > 2 else "")

        # 替換所有出現（移除 count=1）
        result = pat_bracket.sub(add_price_std, result)
        result = pat_plain.sub(add_price_std, result)
        result = pat_reversed.sub(add_price_rev, result)
    return result

def _normalize_name(name):
    """正規化公司名稱，移除星號、空格與上市/櫃後綴，供比對用。
    例如：91APP*-KY → 91APP，綠界科技* → 綠界科技，統一 (5301) → 統一"""
    if not name:
        return ""
    n = name.strip()
    # 移除星號
    n = n.replace("*", "")
    # 移除交易所後綴（-KY、-TW、-SY、-HK、-SG、-創、-永 等）
    n = re.sub(r"-(?:KY|TW|SY|HK|SG|創|永|富|新)\s*$", "", n.strip())
    # 移除全形/半形括號內容（如「統一 (5301)」→ 統一）
    n = re.sub(r"[\s\u3000]*[（(][^）)]*[）)]", "", n)
    # 統一全形/半形空格後移除
    n = re.sub(r"[\s\u3000]+", "", n)
    return n.strip()

def dedup_cross_listed(text):
    """同一事件內，同一代號同時列在受益股與受害股＝自相矛盾，只留一邊（2026-12-27）。
    受害側還有別檔就刪受害行；否則受益側還有別檔就刪受益行；兩側都只剩它就刪受害行並註明無明確受害股。"""
    lines = text.split("\n")
    events, side, cur = [], None, None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("受益股"):
            cur = {"g": [], "h": [], "hh": None}
            events.append(cur)
            side = "g"
            continue
        if s.startswith("受害股"):
            side = "h"
            if cur is not None:
                cur["hh"] = i
            continue
        if s.startswith(("核心影響", "影響時序", "摘要", "FB鉤子")):
            side = None
            continue
        if side and cur is not None and re.match(r'^(•|\d{1,2}[\.、])', s):
            head = re.split(r'[：:]', re.sub(r'[（(]\s*現價[^）)]*[）)]', '', s))[0]
            m = re.search(r'(?<![0-9])([0-9]{4})(?![0-9])', head[1:])
            if m:
                cur[side].append((i, m.group(1)))
    drop, note_after = set(), set()
    for ev in events:
        for code in sorted({c for _, c in ev["g"]} & {c for _, c in ev["h"]}):
            g = [i for i, c in ev["g"] if c == code]
            h = [i for i, c in ev["h"] if c == code]
            other_h = any(c != code and i not in drop for i, c in ev["h"])
            other_g = any(c != code and i not in drop for i, c in ev["g"])
            if other_h or not other_g:
                drop.update(h)
                side_name = "受害股"
                if not other_h and ev["hh"] is not None:
                    note_after.add(ev["hh"])
            else:
                drop.update(g)
                side_name = "受益股"
            log(f"  [WARN] 代號 {code} 同時列受益與受害，已移除{side_name}那一行")
    if not drop:
        return text
    out = []
    for i, line in enumerate(lines):
        if i not in drop:
            out.append(line)
        if i in note_after:
            out.append("• 本事件無明確受害股")
    return "\n".join(out)


def validate_and_filter_stocks(text):
    """確認報告中所有 4 碼代號都存在於 STOCK_CACHE，且代號與公司名稱匹配，不匹配者移除並警告。
    同時移除理由為「無關聯」/「無財經」/「題材炒作」等無實質內容的受益/受害股行（僅移除該行，不影響其他事件）。
    支援兩種格式：名稱 代號（標準）與 代號 名稱（兼容）
    改良：只移除有問題的個股行，不移除摘要/核心影響/影響時序等事件主體結構"""
    lines = text.split("\n")
    code_lines = [ln for ln in lines if "現價 NT" not in ln]
    code_text = "\n".join(code_lines)

    found = re.findall(r'(?<![0-9])([0-9]{4})(?![0-9])', code_text)
    uniq = list(dict.fromkeys(found))
    # 排除年份（19xx, 20xx）與其他非股票代號
    uniq = [c for c in uniq if not c.startswith(('19','20'))]
    unknown = [c for c in uniq if c not in STOCK_CACHE]

    name_mismatches = []
    for code in uniq:
        if code not in STOCK_CACHE:
            continue
        expected_name = STOCK_CACHE[code]
        for line in lines:
            if re.search(rf'(?<![0-9]){re.escape(code)}(?![0-9])', line):
                # 格式 1：名稱 [代號]
                m = re.search(r'[•0-9][\.\s]*(.+?)\s*\(' + rf'{re.escape(code)}' + r'\)\s*：', line)
                # 格式 2：名稱 代號： (在：之前停止，避免吃到價格)
                if not m:
                    m = re.search(r'[•0-9][\.\s]*(.+?)\s+' + rf'{re.escape(code)}' + r'(?:\s*\(現價[^）]*\))?\s*：', line)
                # 格式 3：代號 名稱（反序）
                if not m:
                    m = re.search(r'[•0-9][\.\s]*' + rf'{re.escape(code)}' + r'\s+(.+?)(?:\s*\(現價[^）]*\))?\s*：', line)
                # 格式 4：代號（名稱）
                if not m:
                    m = re.search(r'[^\n]*?(?<![0-9])' + rf'{re.escape(code)}' + r'（([^）]+)）', line)
                if m:
                    mentioned_name = m.group(1).strip()
                    name_match = _normalize_name(mentioned_name) == _normalize_name(expected_name)
                    if not name_match:
                        name_mismatches.append((code, mentioned_name, line.strip()[:60]))

    fake_reasons = ["無關聯", "無財經", "題材炒作", "忽略", "不相關", "純文化", "無交易影響"]
    fake_line_indices = set()
    for idx, line in enumerate(lines):
        for reason in fake_reasons:
            if reason in line:
                fake_line_indices.add(idx)
                break

    # 只標記「個股行」為無效（受益股/受害股區塊內的具體代號行）
    # 不要標記摘要、核心影響、影響時序等事件結構行
    invalid_line_indices = set()
    for idx, line in enumerate(lines):
        is_stock_line = False
        # 判斷是否為受益股/受害股區塊內的個股行（以 • 或數字開頭，含代號、以冒號結尾）
        if re.match(r'^\s*[•0-9][\.\s]', line) and re.search(r'(?<![0-9])([0-9]{4})(?![0-9])', line) and '：' in line:
            is_stock_line = True
        if is_stock_line:
            for code in unknown:
                if re.search(rf'(?<![0-9]){re.escape(code)}(?![0-9])', line):
                    invalid_line_indices.add(idx)
                    break
            for code, _, _ in name_mismatches:
                if re.search(rf'(?<![0-9]){re.escape(code)}(?![0-9])', line):
                    invalid_line_indices.add(idx)
                    break

    if unknown:
        log(f"  [WARN] 不存在於清單的代號（已移除對應個股行）: {unknown}")
    if name_mismatches:
        log(f"  [WARN] 代號與公司名稱不符（已移除對應個股行）:")
        for code, mentioned, snippet in name_mismatches:
            log(f"    → {code} 配 {mentioned}：{snippet}")
    if fake_line_indices:
        fake_codes_found = set()
        for idx in fake_line_indices:
            codes_in_line = re.findall(r'(?<![0-9])([0-9]{4})(?![0-9])', lines[idx])
            for code in codes_in_line:
                if code in STOCK_CACHE:
                    fake_codes_found.add(code)
        if fake_codes_found:
            log(f"  [WARN] 偵測到無實質理由的受益/受害股行（已移除該行）: {fake_codes_found}")

    if not invalid_line_indices and not fake_line_indices:
        return dedup_cross_listed(text)

    filtered_lines = []
    for idx, line in enumerate(lines):
        if idx in invalid_line_indices or idx in fake_line_indices:
            continue
        filtered_lines.append(line)
    return dedup_cross_listed("\n".join(filtered_lines))

# ════════════════════════════════════════════════════════
# FB 發文（連結導流版）
# ════════════════════════════════════════════════════════
def fb_post(endpoint, payload, token):
    url = f"https://graph.facebook.com/v20.0/{endpoint}"
    payload["access_token"] = token
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        return json.loads(r.read().decode())

SITE_BASE = "https://impact-radar.mingeliu.workers.dev"

def post_to_fb(report_text, article_url=None):
    if not FB_PAGE_ID or not FB_TOKEN:
        log("  [SKIP] FB token 不足，跳過發文")
        return None, "SKIP"

    # 防重複發文（2026-12-08）：每日主文 marker；存在即跳過，重跑／重試／驗收失敗都不會發第二篇
    _marker = f"{ARCHIVE}/fb_posted_main.txt"
    if os.path.exists(_marker) and os.path.getsize(_marker) > 0:
        _prev = open(_marker, encoding="utf-8").read().strip()
        log(f"  [SKIP-MARKER] 今日主文已發過（{_prev}），跳過發文")
        return _prev.split("|")[0], "OK_MARKER"

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import site_push
    from site_push import alert_link

    # 2026-12-29：上次發文結果不明（有 intent、無 marker）→ 先回查平台，查到就認領、不重發
    try:
        found, intent = site_push.find_posted(_marker, FB_PAGE_ID, FB_TOKEN)
    except Exception as e:
        alert_link("fb_main", f"{TODAY} 主文中止未發：有未完成的發文紀錄，但回查平台失敗（{e}）")
        return None, "FAIL_INTENT_UNVERIFIED"
    if found:
        log(f"  [INTENT] 平台上已有本日主文（{found}），不重發")
        try:
            if not site_push.has_link_comment(found, intent["url"], FB_TOKEN):
                fb_post(f"{found}/comments", {"message": f"🔗 完整報告：{intent['url']}"}, FB_TOKEN)
                log("  首則留言已補發")
        except Exception as e:
            alert_link("fb_main", f"{TODAY} 主文 {found} 首則留言補發失敗：{e}")
        try:
            site_push.write_marker(_marker, f"{found}|{TODAY}")
        except OSError as e:
            alert_link("fb_main", f"{TODAY} 主文已在平台（{found}）但 marker 仍寫不進：{e}")
            return None, f"FAIL_MARKER: {found}"
        return found, "OK_MARKER"

    # 2026-12-29 部署守門：本次部署沒失敗、且線上當日頁與本次建置內容相同才發主文；否則中止、告警，不寫 marker
    article_url = article_url or f"{SITE_BASE}/{TODAY}"
    page_file = os.path.join(os.path.dirname(ARCHIVE), "site", f"{TODAY}.html")
    if os.path.exists(site_push.deploy_flag(ARCHIVE, "main")):
        alert_link("fb_main", f"{TODAY} 主文中止未發：本次部署失敗（見 {site_push.deploy_flag(ARCHIVE, 'main')}）")
        return None, "FAIL_DEPLOY"
    if not site_push.page_current(article_url, page_file, waits=(10, 20, 30, 60, 60, 60)):
        alert_link("fb_main", f"{TODAY} 主文中止未發：{article_url} 未回 200 或內容不是本次建置版本（部署失敗或未完成）")
        return None, "FAIL_LINK_NOT_LIVE"

    # 從報表抓單一事件標題（移除羅馬數字前綴）
    events = []
    for line in report_text.split('\n'):
        line = line.strip()
        m = re.match(r'^([IVX]+)\.\s+(.+)$', line)
        if m:
            # 移除羅馬數字前綴，只取標題內容
            events.append(m.group(2))
            break  # 只要第一則

    # 從報告提取 AI 生成的 FB 鉤子（格式：FB鉤子：xxx）
    hook = ""
    for line in report_text.split('\n'):
        line = line.strip()
        if line.startswith("FB鉤子："):
            hook = line[len("FB鉤子："):].strip()  # 移除 "FB鉤子："
            # 移除可能的羅馬數字前綴
            hook = re.sub(r'^\s*I[IVX]*\.\s*', '', hook)
            break
    
    # 如果報告中沒有 FB 鉤子，回退到本地生成
    if not hook:
        # 動態生成 Hook（≤ 45 字，觸發紫色漸層 Aa 模式，單一完整句、口語化）
        def build_dynamic_hook(event_titles):
            """從事件標題提取核心關鍵字（國家/產業/動作），組成誘導點擊的 hook"""
            if not event_titles:
                return "全球重大事件重塑台股獲利結構，受益受害股名單在文內"

            title = event_titles[0]

            # 關鍵字字典：國家/地區、產業、動作動詞
            geo_kw = ["美國", "中國", "歐洲", "日本", "韓國", "台灣", "義大利", "德國", "法國", "英國", "印度", "加拿大", "澳洲", "巴西", "墨西哥"]
            industry_kw = ["AI", "iOS", "Android", "半導體", "晶圓", "封測", "記憶體", "電力", "綠能", "核能", "太陽能", "風電", "電池", "資安", "雲端", "伺服器", "手機", "電動車", "面板", "鋼鐵", "石化", "紡織", "生技", "醫療", "金融", "銀行", "保險"]
            action_kw = ["投票", "通過", "禁令", "制裁", "關稅", "補貼", "收購", "合併", "斷供", "漲價", "降價", "爆雷", "裁員", "擴產", "減產", "斷鏈", "重組", "上市", "下市"]

            # 從標題找出第一個匹配的關鍵字（優先：地理 > 產業 > 動作）
            kw = ""
            for k in geo_kw:
                if k in title:
                    kw = k
                    break
            if not kw:
                for k in industry_kw:
                    if k in title:
                        kw = k
                        break
            if not kw:
                for k in action_kw:
                    if k in title:
                        kw = k
                        break

            # 組 hook：關鍵字 + 完整句
            if kw:
                hook = f"{kw}最新動作衝擊台股，受益受害股名單在文內"
            else:
                # 沒匹配到關鍵字：取標題前 12 字作備用
                fallback = title[:12].strip()
                hook = f"{fallback}衝擊台股，受益受害股名單在文內"

            # ≤ 45 字
            if len(hook) > 45:
                hook = hook[:42] + "…"
            return hook

        hook = build_dynamic_hook(events)
        # 確保 fallback hook 也無羅馬數字前綴（使用 while 循環移除所有前導前綴）
        while True:
            new_hook = re.sub(r'^\s*I[IVX]*\.\s*', '', hook)
            if new_hook == hook:
                break
            hook = new_hook

    # 確保 hook 不含羅馬數字前綴（I. II. III.）
    # 已在上方 while 循環處理，這裡保留作為防禦性檢查
    hook = re.sub(r'^\s*I[IVX]*\.\s*', '', hook)

    main_text = f"{hook}\n👇 詳見首則留言"

    # 發主文（紫色漸層背景）
    try:
        site_push.write_intent(_marker, main_text, article_url)
    except OSError as e:
        alert_link("fb_main", f"{TODAY} 主文中止未發：發文紀錄寫入失敗（{e}）")
        return None, "FAIL_INTENT_WRITE"
    marker_error = None
    try:
        resp_data = fb_post(f"{FB_PAGE_ID}/feed", {
            "message": main_text,
            "published": "true",
            "text_format_preset_id": "1777259169190672",
        }, FB_TOKEN)

        post_id = resp_data.get("id", "")
        if not post_id:
            alert_link("fb_main", f"{TODAY} 主文回應無 ID；重跑會先回查平台")
            return None, f"FAIL_NO_ID"
        log(f"  主文發佈：{post_id}")
        try:  # 發佈成功立刻寫 marker（先於留言，避免留言失敗後重發主文）
            site_push.write_marker(_marker, f"{post_id}|{TODAY}")
        except OSError as _e:   # 2026-12-29：視為失敗並告警；intent 保留，重跑回查平台後認領
            marker_error = _e
            alert_link("fb_main", f"{TODAY} 主文已發（{post_id}）但 marker 寫入失敗：{_e}；重跑不會重發")

        # 發首則留言：連結導流
        if article_url:
            import time
            time.sleep(1.5)
            comment_text = f"🔗 完整報告：{article_url}"
            fb_post(f"{post_id}/comments", {
                "message": comment_text,
            }, FB_TOKEN)
            log(f"  首則留言已發（含連結）")

        if marker_error:
            return None, f"FAIL_MARKER: {post_id}"
        return post_id, "OK"
    except Exception as e:
        log(f"  FB 發文失敗：{e}")
        alert_link("fb_main", f"{TODAY} FB 主文／留言失敗：{e}")
        return None, f"FAIL: {e}"


def build_static_site_and_deploy(final_report, archive_path, today):
    """建置靜態站並推送到 GitHub，觸發 Cloudflare Pages 自動部署"""
    import sys
    sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
    from build_static_site import build_static_site, SITE_DIR
    from pathlib import Path

    log("Step 6: 建置靜態站並部署...")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import site_push

    # 2026-12-29：建置／commit／推送任一步失敗＝部署失敗（寫旗標、告警、回 None），不得由舊同日頁 200 放行
    try:
        # 1. 建置靜態站
        site_dir = build_static_site()

        # 2. 確保 Git repo 存在並設定 remote
        repo_dir = site_dir
        git_dir = repo_dir / ".git"
        if not git_dir.exists():
            log("  初始化 Git repo...")
            subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
            # 使用 SSH URL 避免 HTTPS 認證問題
            subprocess.run(["git", "remote", "add", "origin", "git@github.com:mingeliu/impact-radar.git"], cwd=repo_dir, check=True, capture_output=True)
            subprocess.run(["git", "fetch", "origin"], cwd=repo_dir, check=True, capture_output=True)
            # 檢查遠端分支名稱
            result = subprocess.run(["git", "branch", "-r"], cwd=repo_dir, capture_output=True, text=True)
            remote_branches = result.stdout.strip()
            if "origin/main" in remote_branches:
                target_branch = "main"
            elif "origin/master" in remote_branches:
                target_branch = "master"
            else:
                target_branch = "main"
            # 確保本地有對應分支並 tracking
            result = subprocess.run(["git", "checkout", "-b", target_branch, f"origin/{target_branch}"], cwd=repo_dir, capture_output=True)
            if result.returncode != 0:
                subprocess.run(["git", "checkout", target_branch], cwd=repo_dir, check=True, capture_output=True)
                subprocess.run(["git", "branch", "--set-upstream-to", f"origin/{target_branch}", target_branch], cwd=repo_dir, check=True, capture_output=True)
    
        # 設定 user
        subprocess.run(["git", "config", "user.email", "noreply@example.invalid"], cwd=repo_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "mingeliu"], cwd=repo_dir, check=True, capture_output=True)

        # 3. Git commit & push (使用當前分支)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=repo_dir, check=True, capture_output=True, text=True)
        if status.stdout.strip():
            subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", f"build: static site {today}"], cwd=repo_dir, check=True, capture_output=True)
        # 無變更也推：上次推送失敗留下的 commit 要在重跑時補推
        current_branch = subprocess.run(["git", "branch", "--show-current"], cwd=repo_dir, check=True, capture_output=True, text=True).stdout.strip()
        # 2026-12-22：不再 push -f；pull --rebase 失敗或 push 被拒 → 停止並 Telegram 告警（site_push.safe_push）
        _ok, _m = site_push.safe_push(repo_dir, current_branch, "unified")
        if not _ok:
            raise RuntimeError(_m)
        log(f"  ✅ Git 推送完成 ({current_branch})")
    except Exception as e:
        detail = getattr(e, "stderr", None) or e
        log(f"  ❌ 部署失敗：{detail}")
        site_push.mark_deploy_failed(archive_path, "main", f"{today} {detail}")
        return None
    site_push.clear_deploy_failed(archive_path, "main")

    # 4. 確認線上當日頁就是本次建置版本
    article_url = f"{SITE_BASE}/{today}"
    if site_push.page_current(article_url, os.path.join(str(site_dir), f"{today}.html"), waits=(10, 20, 30, 30, 30, 60)):   # 2026-12-30：Workers Build 約 1 分鐘才生效，原 50 秒會誤報
        log(f"  ✅ 部署生效：{article_url}")
        return article_url
    site_push.alert_link("unified", f"{today} 建站後線上當日頁未更新：{article_url}（發文前會再查一次）")
    return None


# ════════════════════════════════════════════════════════
# 主流程
# ════════════════════════════════════════════════════════
def main():
    log("=" * 60)
    log("全球衝擊雷達整合版啟動")
    log("=" * 60)

    # Step 1: 新聞收集
    log("Step 1: 抓取 HN Top 30...")
    hn_items = fetch_hn_top(30)
    log(f"  → HN 取得 {len(hn_items)} 條")

    log("  抓取 Google News RSS...")
    gn_items = fetch_gn_rss(20)
    log(f"  → GN 取得 {len(gn_items)} 條")

    log("  呼叫 last30days 深度研究...")
    l30_topics = fetch_last30days()
    log(f"  → last30days 取得 {len(l30_topics)} 筆")

    log("  合併去重...")
    scored = score_articles(hn_items, gn_items)
    for t in l30_topics:
        scored.append({
            "title": t["title"],
            "url": t["url"],
            "source": f"last30days:{t['source']}",
            "score": t["score"],
            "kids": t.get("engagement", 0),
            "hot": t["score"],
            "pub": t.get("collected_at", "")
        })
    top10  = scored[:10]
    log(f"  → Top 10 熱度排序完成")

    top10_file = f"{ARCHIVE}/news_top10.json"
    with open(top10_file, "w", encoding="utf-8") as f:
        json.dump(top10, f, ensure_ascii=False, indent=2)
    log(f"  → news_top10.json 已存")

    # Step 2: 事件挑選（自己來，不靠 AI）
    log("Step 2: 挑選 3 個重要事件...")
    selected = pick_top3_events(top10)
    for i, e in enumerate(selected):
        log(f"  原始：{e['title'][:50]}")

    # 跨日去重：僅記錄警告，不再過濾（保持分析 3 則；成功後才標記已發布）
    import sys
    force_run = "--force" in sys.argv
    log("  跨日去重檢查...")
    new_events, seen_events, topic_cache = filter_new_events(selected)
    if seen_events:
        for e, seen_date, seen_title in seen_events:
            log(f"  [警告] 已於 {seen_date} 成功發布過：{seen_title[:60]}（本次仍會分析）")
    # 不過濾：全部 3 則都送進 AI 分析
    selected = translate_titles(selected)
    for i, e in enumerate(selected):
        log(f"  事件 {i+1}: {e['title']}")

    events_text = build_events_text(selected)

    events_file = f"{ARCHIVE}/news_events.txt"
    with open(events_file, "w", encoding="utf-8") as f:
        f.write(events_text)
    log(f"  → news_events.txt 已寫入")

    # Telegram 通知：Pipeline 啟動 + 選定事件
    event_titles = [e['title'] for e in selected]
    tg_notify(f"🚀 <b>全球衝擊雷達啟動</b> ({TODAY})\n"
              f"📰 選定事件：\n" + "\n".join(f"  {i+1}. {t}" for i, t in enumerate(event_titles)))

    # Step 3: 叫 AI 分析
    log("Step 3: 呼叫 AI 分析...")
    draft, ai_source = call_ai(events_text, selected)
    if not draft:
        log("[FAIL] 無法取得分析內容")
        tg_notify(f"❌ <b>Pipeline 失敗</b> ({TODAY})\n無法取得 AI 分析內容")
        sys.exit(1)

    # 將 LLM 輸出中的英文標題替換為翻譯後的中文標題
        # 策略：從 draft 第一行提取實際標題，再用中文標題替換（避免標點/符號差異導致替換失效）
        print(f"  [DEBUG-START] Starting title replacement", flush=True)
        first_line = draft.strip().split('\n')[0]
        # 移除開頭的 "I. " 前綴
        actual_title = re.sub(r'^\s*I[IVX]*\.\s*', '', first_line).strip()
        print(f"  [DEBUG] first_line={first_line[:80]}", flush=True)
        print(f"  [DEBUG] actual_title={actual_title[:80]}", flush=True)
    
        for e in selected:
            zh_title = e.get('title', '')
            print(f"  [DEBUG] zh_title={zh_title[:80]}", flush=True)
            if zh_title:
                # 替換第一行的標題
                draft = re.sub(r'^I\.\s*' + re.escape(actual_title), f"I. {zh_title}", draft)
                # 全文替換：用正規化後的標題做模糊匹配
                draft = re.sub(re.escape(actual_title), zh_title, draft)
                print(f"  [DEBUG] After replacement, first line: {draft.strip().split(chr(10))[0][:80]}", flush=True)

    save(draft, f"{ARCHIVE}/01_draft.txt")

    if ai_source == "SKIP":
        log("[SKIP] 所有 LLM 失敗，本日不寫 04_final.txt / 不發布 FB（避免罐頭包污染粉專）")
        tg_notify(f"⚠️ <b>降級模式</b> ({TODAY})\n所有 LLM 失敗（{ai_source}），\n不發布快訊版，不發 FB。\n需人工介入補報。")
        log("=" * 60)
        log("狀態報告：全球衝擊雷達晨間快報（降級模式）")
        log(f"  [狀態一] AI 分析：SKIP（Hermes LLM 全失敗）")
        log(f"  [狀態二] 股價注入：跳過（無分析內容）")
        log(f"  [狀態三] 報告存檔：01_draft.txt（alert）")
        log(f"  [狀態四] FB 發文：抑制（避免罐頭包污染；publisher 守門會自動 exit）")
        log("=" * 60)
        return 0

    # Step 3.5: 格式閘 — 嚴格驗證 LLM 輸出結構（防止 chain-of-thought 污染）
    log("Step 3.5: 格式閘驗證...")
    required_markers = ["FB鉤子：", "摘要：", "受益股：", "受害股：", "核心影響：", "影響時序："]
    missing_markers = [m for m in required_markers if m not in draft]
    roman_count = sum(1 for h in ["I.", "II.", "III."] if h in draft)

    # 單事件模式：prompt 禁止模型輸出 I. 前綴（O1_PROMPT_COMPACT 第 668 行要求「不要羅馬數字」），
    # 故 single-event 時不強制 I.，只要 5 大標記齊全即通過。多事件仍強制羅馬數字分割。
    single_event = len(selected) == 1
    roman_violation = (not single_event) and roman_count < len(selected)

    # 自動補齊 FB鉤子（單事件且僅缺 FB鉤子時）
    if single_event and missing_markers == ["FB鉤子："]:
        log("  僅缺 FB鉤子，自動從標題生成...")
        # 取第一行作為標題
        first_line = draft.strip().split('\n')[0]
        # 生成 FB 鉤子（複製 post_to_fb 中的邏輯）
        def _gen_fb_hook(title_text):
            if not title_text:
                return "全球重大事件重塑台股獲利結構，受益受害股名單在文內"
            geo_kw = ["美國", "中國", "歐洲", "日本", "韓國", "台灣", "義大利", "德國", "法國", "英國", "印度", "加拿大", "澳洲", "巴西", "墨西哥"]
            industry_kw = ["AI", "iOS", "Android", "半導體", "晶圓", "封測", "記憶體", "電力", "綠能", "核能", "太陽能", "風電", "電池", "資安", "雲端", "伺服器", "手機", "電動車", "面板", "鋼鐵", "石化", "紡織", "生技", "醫療", "金融", "銀行", "保險"]
            action_kw = ["投票", "通過", "禁令", "制裁", "關稅", "補貼", "收購", "合併", "斷供", "漲價", "降價", "爆雷", "裁員", "擴產", "減產", "斷鏈", "重組", "上市", "下市"]
            kw = ""
            for k in geo_kw:
                if k in title_text:
                    kw = k
                    break
            if not kw:
                for k in industry_kw:
                    if k in title_text:
                        kw = k
                        break
            if not kw:
                for k in action_kw:
                    if k in title_text:
                        kw = k
                        break
            if kw:
                hook = f"{kw}最新動作衝擊台股，受益受害股名單在文內"
            else:
                fallback = title_text[:12].strip()
                hook = f"{fallback}衝擊台股，受益受害股名單在文內"
            if len(hook) > 45:
                hook = hook[:42] + "…"
            return hook
        fb_hook = _gen_fb_hook(first_line)
        # 在第一行後插入 FB鉤子
        lines = draft.split('\n')
        lines.insert(1, f"FB鉤子：{fb_hook}")
        draft = '\n'.join(lines)
        missing_markers = []
        log(f"  已自動補入 FB鉤子：{fb_hook}")

    if missing_markers or roman_violation:
        log(f"[FAIL] LLM 輸出格式不符：缺少標記 {missing_markers}，羅馬數字標題 {roman_count}/{len(selected)}")
        
        # 總是嘗試正規化（Nemotron 可能輸出無 === 標記的段落式深度格式）
        log("  嘗試正規化為快訊版格式...")
        normalized = normalize_to_brief_format(draft)
        # 重新檢查正規化後是否符合快訊版格式
        missing_after = [m for m in required_markers if m not in normalized]
        if not missing_after:
            log("  正規化成功，通過格式閘")
            draft = normalized
            # 繼續往下執行（不 return 1）
        else:
            log(f"  正規化仍缺標記：{missing_after}，使用降級報告")
            final = write_fallback(events_text)
            ai_source = "SKIP"
            save(final, f"{ARCHIVE}/04_final.txt")
            log(f"  → 04_final.txt 已存（格式閘攔截，{len(final)} 字）")
            log("=" * 60)
            log("狀態報告：全球衝擊雷達晨間快報（格式閘失敗，降級）")
            log(f"  [狀態一] AI 分析：{ai_source}（格式不合）")
            log(f"  [狀態二] 股價注入：跳過")
            log(f"  [狀態三] 報告存檔：04_final.txt（alert）")
            log("  [狀態四] FB 發文：抑制（格式閘失敗）")
            log("=" * 60)
            return 1

    log(f"  格式閘通過：{roman_count} 事件、所有關鍵標記齊全")

    # Step 4: 格式修正 + 補事件標題 + 砍 chain-of-thought
    log("Step 4: 格式修正...")
    final = fix_report(draft)
    final = ensure_event_title(final, selected)
    final = sanitize_event_titles(final)

    log("Step 5: 注入即時股價...")
    final = inject_prices(final)

    log("Step 5b: 股票代號驗證...")
    final = validate_and_filter_stocks(final)

    # Step 5c: 結構驗證（防止 chain-of-thought 污染）
    log("Step 5c: 結構驗證...")
    struct_ok, struct_msg = validate_report_structure(final, min_events=len(selected))
    log(f"  結構驗證：{struct_msg}")
    if not struct_ok:
        log(f"[FAIL] 報告結構不符，改用降級報告並抑制 FB 發文")
        final = write_fallback(events_text)
        ai_source = "SKIP"
        save(final, f"{ARCHIVE}/04_final.txt")
        log(f"  → 04_final.txt 已存（降級模式，{len(final)} 字）")
        log("=" * 60)
        log("狀態報告：全球衝擊雷達晨間快報（結構驗證失敗，降級）")
        log(f"  [狀態一] AI 分析：{ai_source}")
        log(f"  [狀態二] 股價注入：完成")
        log(f"  [狀態三] 報告存檔：04_final.txt（alert）")
        log("  [狀態四] FB 發文：抑制（結構驗證失敗）")
        log("=" * 60)
        return 1  # 非零退出碼，讓 wrapper 重試

    save(final, f"{ARCHIVE}/04_final.txt")
    log(f"  → 04_final.txt 已存（{len(final)} 字）")

    ok = "NT$" not in final and "**" not in final and "->" not in final
    log(f"  格式驗證：{'PASS' if ok else 'FAIL'}")

    # Step 6: 建置靜態站並部署
    article_url = build_static_site_and_deploy(final, ARCHIVE, TODAY)

    # Step 7: FB 發文（連結導流）
    log("Step 7: FB 發文（連結導流）...")
    post_id, fb_status = post_to_fb(final, article_url)
    if post_id:
        save(post_id, f"{ARCHIVE}/main_post_id.txt")

    # 只有成功發布（靜態站部署 + FB 發文）才標記為已發布（跨日去重依據）
    if post_id:  # post_to_fb 成功即代表連結已確認上線
        mark_events_analyzed(selected, topic_cache)
        log(f"  → 已更新主題快取（{len(selected)} 事件，成功發布）")
    else:
        log(f"  [WARN] 發布未完全成功，不更新主題快取（下次仍會處理）")

    # 狀態報告
    log("=" * 60)
    log("狀態報告：全球衝擊雷達晨間快報完成")
    log(f"  [狀態一] AI 分析：{ai_source}")
    price_codes = re.findall(r'現價\s*NT\s*[:$]?\s*(\d+)', final)
    log(f"  [狀態二] 股價注入：{'完成（' + ', '.join(price_codes) + '）' if price_codes else '未完成'}")
    log(f"  [狀態三] 報告存檔：04_final.txt")
    log(f"  [狀態四] 靜態站部署：{article_url or '未確認上線'}")
    log(f"  [狀態五] FB 發文：{fb_status}")
    log("=" * 60)

    # Telegram 通知：完成部署
    tg_notify(f"✅ <b>全球衝擊雷達完成</b> ({TODAY})\n"
              f"📊 AI 來源：{ai_source}\n"
              f"🌐 靜態站：{article_url or '未確認上線'}\n"
              f"📘 FB：{fb_status}\n"
              f"💹 股價注入：{'完成' if price_codes else '無'}")

    return 0

def save(content, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

if __name__ == "__main__":
    sys.exit(main())