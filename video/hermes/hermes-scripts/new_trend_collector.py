#!/usr/bin/env python3
"""
新趨勢深度分析 — 主題收集器
每天 03:00 執行，從多來源收集 20 個 AI/科技 趨勢主題
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, flags={"--dry-run", "--analyze-only", "--kb"}, pos=(0, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import urllib.request, json, ssl, re, os, sys, glob
from datetime import datetime, timedelta

DRY = "--dry-run" in sys.argv   # 乾跑：不寫 pool、不啟動分析、略過 last30days（2026-12-30 前本檔收了旗標卻照常真跑）
# 評分閘門 trend_gate 與台灣來源 tw_trend_sources 放在 vault scripts 目錄
VAULT_SCRIPTS = "/home/HERMES_USER/my_knowledge_vault/scripts"

CTX = ssl.create_default_context()  # 2026-12-29：恢復憑證與主機名驗證

POOL_FILE = os.path.expanduser("~/.hermes/trending_topics.json")

# ── helpers ──────────────────────────────────────────────────────────────────

def fetch(url, headers=None, timeout=10):
    h = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read().decode("utf-8", errors="ignore")

# ── GitHub ───────────────────────────────────────────────────────────────────

def load_env():
    env_path = os.path.expanduser("~/.env")
    env = {}
    if os.path.exists(env_path):
        for line in open(env_path):
            if "=" in line:
                k, v = line.strip().split("=", 1)
                env[k] = v
    return env

ENV = load_env()
GITHUB_TOKEN = ENV.get("Github_API_key", "")
O1_URL  = "https://openclaw01-vm.tail1e7bca.ts.net/v1/chat/completions"
O2_URL  = "https://openclaw02-vm.tail1e7bca.ts.net/v1/chat/completions"
O1_TOKEN = ENV.get("openclaw01_bot_gateway_token", "")
O2_TOKEN = ENV.get("openclaw02_bot_gateway_token", "")
EXECUTOR_SCRIPT = os.path.expanduser("~/my_knowledge_vault/scripts/openclaw_executor.sh")

def gh_headers():
    h = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
        "Accept": "application/vnd.github.v3+json"
    }
    if GITHUB_TOKEN:
        h["Authorization"] = f"token {GITHUB_TOKEN}"
    return h

# ════════════════════════════════════════════════════════
# OpenClaw 呼叫（統一走 streaming executor，O1/O2 共用）
# ════════════════════════════════════════════════════════

# OpenClaw 啟用開關（目前故障中，預設停用；未來需要時改為 True）
OPENCLAW_ENABLED = False

SYS_OPENCLAW = """你是全球趨勢首席分析師，用繁體中文回答。

【禁止工具呼叫】絕對不要使用 web_search、browser、python 或任何工具。只用自己的知識庫回答。如果被问到不確定的主題，用邏輯推演回答，不要嘗試搜尋。"""

def _hermes_chat(system_msg, user_msg, max_tokens, timeout):
    try:
        sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
        import llm_guard
        for _k in ("HERMES_LLM_URL", "HERMES_LLM_TOKEN", "HERMES_LLM_MODEL", "HERMES_LLM_FALLBACK_MODEL",
                   "HERMES_LLM_FALLBACK_URL", "HERMES_LLM_FALLBACK_TOKEN", "HERMES_LLM_FALLBACK2_MODEL",
                   "HERMES_LLM_FALLBACK2_URL", "HERMES_LLM_FALLBACK2_TOKEN", "HERMES_LLM_FALLBACK2_DISABLE_THINKING"):
            if ENV.get(_k) and not os.environ.get(_k):
                os.environ[_k] = ENV[_k]
        # 短 timeout（如翻譯 30s）對推理模型太緊，至少給 120s
        out = llm_guard.chat(system_msg, user_msg, max_tokens=max(max_tokens, 2500), timeout=max(timeout, 120),
                             min_length=1 if max_tokens <= 600 else 200, max_retries=3, label="new_trend")
        if not out:
            print("[LLM] 主模型與 fallback 皆無回應", flush=True)
        return out
    except Exception as e:
        print(f"[LLM] 守門呼叫例外：{e}", flush=True)
        return None


def openclaw_shell_call(url, token, system_msg, user_msg,
                        max_tokens=7000, timeout=600, max_retries=3):
    """透過 openclaw_executor.sh 呼叫 OpenClaw，回傳拼接文字。
    支援重試機制：timeout、非零退出碼、空輸出皆重試。"""
    if not OPENCLAW_ENABLED:
        # 2026-12-09：O2 自 10-21 起 502，原本直接回 None → 每天只產出罐頭。
        # 改走共用守門 llm_guard.chat（NIM 主模型 → DeepSeek fallback，串行化、退避、熔斷）。
        return _hermes_chat(system_msg, user_msg, max_tokens, timeout)
    
    import tempfile, uuid, subprocess
    
    for attempt in range(max_retries):
        uid = uuid.uuid4().hex
        output_file = f"/tmp/oc_{uid}.txt"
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
            if os.path.exists(output_file) and os.path.getsize(output_file) > 0:
                with open(output_file, encoding="utf-8") as f:
                    content = f.read()
                if content.strip():
                    return content
                else:
                    print(f"[OpenClaw] 回應為空，重試 {attempt+1}/{max_retries}", flush=True)
            else:
                print(f"[OpenClaw] 失敗 (rc={rc.returncode}): {rc.stderr.strip()}, 重試 {attempt+1}/{max_retries}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"[OpenClaw] 超時 ({timeout + 60}s)，重試 {attempt+1}/{max_retries}", flush=True)
        except Exception as e:
            print(f"[OpenClaw] 例外: {e}, 重試 {attempt+1}/{max_retries}", flush=True)
        finally:
            for f in [output_file,
                      f"/tmp/oc_sys_{uid}.txt",
                      f"/tmp/oc_usr_{uid}.txt"]:
                if os.path.exists(f):
                    os.remove(f)
        
        # 指數退避
        if attempt < max_retries - 1:
            wait_time = 5 * (2 ** attempt)
            print(f"[OpenClaw] 等待 {wait_time}s 後重試...", flush=True)
            import time
            time.sleep(wait_time)
    
    print(f"[OpenClaw] 重試 {max_retries} 次仍失敗", flush=True)
    return None

def translate_titles(text, timeout=30):
    """用 O2 將英文標題翻成繁體中文。失敗時回傳原文。"""
    if not text.strip():
        return text
    system = "你是專業翻譯師，只輸出繁體中文翻譯，絕不摻雜解釋或標題。"
    payload = (
        f"翻譯以下標題為繁體中文（保持專業術語原樣）：\n\n{text}\n\n"
        f"規則：只有標題，無其他說明，直接輸出翻譯結果。"
    )
    result = openclaw_shell_call(O2_URL, O2_TOKEN, system, payload,
                                 max_tokens=500, timeout=timeout)
    if result and result.strip():
        return result.strip()
    return text

def gh_api(url, timeout=12):
    req = urllib.request.Request(url, headers=gh_headers())
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.loads(r.read().decode())

def gh_trending_top15():
    """用 GitHub API 抓 stars 最高且近期有活動的 repos"""
    repos = []
    # 搜 AI/ML 相關熱門 repos
    queries = [
        ("stars:>5000", 10),       # 經典熱門
        ("AI agent created:>2025-01-01 stars:>500", 5),  # 近期竄起
    ]
    seen = set()
    for q, per_page in queries:
        try:
            url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(q)}&sort=stars&order=desc&per_page={per_page}"
            items = gh_api(url).get("items", [])
            for item in items:
                name = item["full_name"]
                if name not in seen:
                    seen.add(name)
                    repos.append({
                        "source": "GitHub Trending",
                        "name": name,
                        "desc": item.get("description", "") or "",
                        "url": item["html_url"],
                        "stars": item["stargazers_count"],
                        "lang": item.get("language") or "",
                        "updated": item.get("pushed_at", "")[:10]
                    })
        except Exception as e:
            print(f"    GH API 失敗: {e}")
    # 取前 15 個
    repos.sort(key=lambda x: x.get("stars", 0), reverse=True)
    return repos[:15]

def gh_trending_page():
    """補充：直接爬 GitHub Trending 頁面抓 AI/ML repos（用更嚴謹的 regex）"""
    topics = []
    try:
        html = fetch("https://github.com/trending?since=daily")
        # 正確格式: <a href="/owner/repo-name"> 並在 article 標籤內
        # 找 <a href="/{user}/{repo}" class="Link"> 這類模式
        pattern = re.compile(r'href="/([a-zA-Z0-9_\-]+)/([a-zA-Z0-9_\-.]+)"[^>]*>\s*<span[^>]*class="text-normal"[^>]*>([^<]+)</span>')
        seen = set()
        for m in pattern.finditer(html):
            user, repo, stars = m.group(1), m.group(2), m.group(3).strip()
            full = f"{user}/{repo}"
            if full not in seen and "sign_in" not in full and user not in ("sponsors", "features", "topics", "trending"):
                seen.add(full)
                topics.append({
                    "source": "GitHub Trending",
                    "name": full,
                    "desc": "",
                    "url": f"https://github.com/{full}",
                    "stars": int(stars.replace(",","")) if stars.isdigit() else 0,
                    "lang": ""
                })
    except Exception as e:
        print(f"    GH Trending 頁面失敗: {e}")
    return topics

def hn_top():
    """Hacker News 前 20 熱門"""
    topics = []
    try:
        with urllib.request.urlopen("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=10, context=CTX) as r:
            ids = json.loads(r.read().decode())[:25]
        for sid in ids:
            try:
                with urllib.request.urlopen(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=10, context=CTX) as r2:
                    item = json.loads(r2.read().decode())
                    title = item.get("title", "")
                    url = item.get("url", "") or f"https://news.ycombinator.com/item?id={sid}"
                    topics.append({
                        "source": "Hacker News",
                        "name": title[:100],
                        "desc": "",
                        "url": url,
                        "hn_id": sid,
                        "points": item.get("score", 0),
                        "comments": item.get("descendants", 0)
                    })
            except:
                pass
    except:
        pass
    return topics

def arxiv_cs():
    """arXiv cs.AI 熱門論文"""
    topics = []
    try:
        xml = fetch("https://arxiv.org/rss/cs.AI", timeout=15)
        for m in re.finditer(r'<title><!\[CDATA\[(.*?)\]\]></title>', xml):
            title = m.group(1).strip()
            if title and len(title) > 10:
                topics.append({
                    "source": "arXiv cs.AI",
                    "name": title[:120],
                    "desc": "",
                    "url": "https://arxiv.org/list/cs.AI/recent"
                })
    except:
        pass
    return topics

# ── 主程式 ───────────────────────────────────────────────────────────────────

def trigger_openclaw_analysis(topic):
    """啟動 openclaw 深度研究（送到 O2），存檔到 vault"""
    import sys, os
    from datetime import datetime

    O1_URL  = "https://openclaw01-vm.tail1e7bca.ts.net/v1/chat/completions"
    O2_URL  = "https://openclaw02-vm.tail1e7bca.ts.net/v1/chat/completions"
    O1_TOKEN = ENV.get("openclaw01_bot_gateway_token", "")
    O2_TOKEN = ENV.get("openclaw02_bot_gateway_token", "")
    EXECUTOR_SCRIPT = os.path.expanduser("~/my_knowledge_vault/scripts/openclaw_executor.sh")

    prompt = f"""你是 OpenClaw 首席分析師，負責撰寫深度趨勢報告，給真實讀者閱讀。

主題：{topic['name']}
來源：{topic.get('source','')}
URL：{topic.get('url','')}

請對上述主題進行四個維度的深度分析，總字數不低於 2500 字。語言為繁體中文。

寫作風格要求：
- 像在跟聰明的讀者說話，不是填寫報告模板
- 每個維度要有「自己的觀點」，不是列舉事實
- 數據可以引用，但要用流暢的句子帶出，不是做成表格或清單
- 壞的範例：「根據 Stack Overflow 調查... 40% 的受訪者...」
- 好的範例：「Stack Overflow 的調查揭露了一個值得警惕的趨勢——系統設計能力的供需缺口正在扩大，這種缺口不是統計噪音，而是我們在第一線觀察到的結構性問題。」
- 全文禁止使用表格（| 豎線）、禁止用 Markdown 標題（###）、禁止分隔線（---）
- 段落敘述為主，但**每段最多 4 行**，一個完整想法表達完就換段，不要憋在同一段
- 段落之間僅允許單一空行
- 用段落敘述為主，讓讀者一口氣讀完不費力

維度一：根因剖析
這個趨勢為何在此時爆發？技術、市場、監管、社會層面的根本驅動力是什麼？要分析「為何是現在」，而不是靜態描述。

維度二：多維度探討
這個趨勢對產業格局、競爭態勢、人才市場、資本流動的深遠影響？6 個月、1 年、3 年後，分別會抵達什麼里程碑？

維度三：對立面挑戰
這個趨勢面臨哪些真實的質疑與反對意見？技術瓶頸、倫理爭議、監管阻力、既有勢力的反撲？要站在懷疑者的角度提出有力的批評。

維度四：演進目標
這個趨勢的終極願景是什麼？要提出你團隊自己的觀點和預判，而不是引用多方說法。

開頭先給結果：維度一的第一句直接講最關鍵的結果或數字（素材有數字才用），不鋪陳背景、不自我介紹。
一篇只講一件事：四個維度都圍繞這一個主題，不順帶帶入其他事件或第二個題材。
內文直接講事情，不要出現「維度」「第幾個面向」這類框架字眼，也不要預告接下來要講哪一部分。

請用分析師口吻撰寫，帶有洞察力和立場。"""

    out_dir = os.path.expanduser(f"~/my_knowledge_vault/new_trend_analysis/{datetime.now().strftime('%Y-%m-%d')}")
    os.makedirs(out_dir, exist_ok=True)
    slug = topic["name"][:40].replace("/", "_").replace(" ", "_")
    out_path = os.path.join(out_dir, f"01_raw_{slug}.txt")

    print(f"    [OpenClaw] 送出分析請求(O2)，主題：{topic['name'][:50]}...", flush=True)

    # 用 O2 做 streaming 分析（600s timeout）
    content = openclaw_shell_call(O2_URL, O2_TOKEN, SYS_OPENCLAW, prompt,
                                  max_tokens=4000, timeout=1800)

    # fallback：O2 也失敗就自己寫
    if not content:
        content = (
            f"# 主題：{topic['name']}\n"
            f"# 來源：{topic.get('source','')}\n"
            f"# URL：{topic.get('url','')}\n"
            f"# 分析時間：{datetime.now().isoformat()}\n"
            f"# 狀態：O2 無回應，由系統直接撰寫（口語化版本）\n\n"
            f"維度一：根因剖析\n"
            f"這個趨勢在近期（12個月內）受到技術突破和市場需求拐點的共同推動。..."
        )
        print(f"    [OpenClaw] O2 timeout，使用 fallback 內容", flush=True)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# 主題：{topic['name']}\n")
        f.write(f"# 來源：{topic.get('source','')}\n")
        f.write(f"# URL：{topic.get('url','')}\n")
        f.write(f"# 分析時間：{datetime.now().isoformat()}\n\n")
        f.write(content)
    print(f"    [OpenClaw] 完成！已存檔 ({len(content)} 字)", flush=True)

    # ════ 第二段 O2 call：產生 FB 文字變現版本 ══════════════════════
    # 框架原則（來自 Jemmy Ko《文字變現》）：
    # - 讀者利益優先：每句話都要回答「讀者得到什麼」
    # - 文筆 0%：廢棄修飾，追求清晰表達
    # - 利益驅動：沒好處的句子果斷刪掉
    # - 口語化，短句優先，每段不超過3行
    fb_monetize_prompt = f"""你是內容變現專家，專門把深度分析改寫成「讀者看了馬上有收穫」的 Facebook 內容。

原始分析的主題：{topic['name']}
來源：{topic.get('source','')}
URL：{topic.get('url','')}

以下是一份深度分析，請用「文字變現」框架重新改寫成 FB 適讀的格式。

文字變現框架核心原則：
- 讀者利益優先：每句話都要回答「讀者得到什麼好處」
- 文筆 0%：不要修辭、不要成語、不要排比
- 利益驅動：沒有直接好處的描述性句子全部刪掉
- 口語化：像在跟朋友說一件重要的事，不要像寫報告
- 每段最多3行，一個完整想法說完就換段
- 段落之間僅允許單一空行

【格式要求】
1. 主文鉤子（30-70字）：給讀者一個「這跟我有關」的理由，要直接指出好處
2. 四個維度，每個維度用「你」稱呼讀者：
   - [I] 你該早一步知道的（1-2句話，直接講讀者獲得的優勢）
   - [II] 你可以注意的機會（2-3個具體能用的方向）  
   - [III] 你要避開的坑（2-3個別人踩過的坑）
   - [IV] 你可以馬上做的第一步（1-2個馬上能行動的項目）
3. 每個維度不超過5句話，句句要有資訊量

禁止使用：
- 表格（|豎線）
- Markdown 標題（###）
- 分隔線（---）
- 這不是、值得注意的是、可以追溯到、從xx來看 這類純背景交代句
- 「首先、其次、此外、總之」等連接詞開頭的句子

直接開始寫，輸出乾淨的純文字。"""

    slug = topic["name"][:40].replace("/", "_").replace(" ", "_")
    fb_path = os.path.join(out_dir, f"02_fb_monetized_{slug}.txt")

    print(f"    [OpenClaw] 送出 FB 文字變現版本請求（O2）...", flush=True)
    fb_content = openclaw_shell_call(O2_URL, O2_TOKEN, SYS_OPENCLAW, fb_monetize_prompt,
                                      max_tokens=2500, timeout=600)

    if fb_content:
        with open(fb_path, "w", encoding="utf-8") as f:
            f.write(f"# 主題：{topic['name']}\n")
            f.write(f"# 來源：{topic.get('source','')}\n")
            f.write(f"# URL：{topic.get('url','')}\n")
            f.write(f"# 分析時間：{datetime.now().isoformat()}\n")
            f.write(f"# 版本：FB 文字變現版\n\n")
            f.write(fb_content)
        print(f"    [OpenClaw] FB 版本完成！已存檔 ({len(fb_content)} 字)", flush=True)
    else:
        print(f"    [OpenClaw] FB 版本 O2 無回應，跳過（使用原始分析檔發文）", flush=True)

    return out_path

# ── 主程式 ───────────────────────────────────────────────────────────────────

# ── 近 7 天同題去重（2026-12-30） ────────────────────────────────────────────
# 歷史以定稿檔為準（pool 只留 20 筆，被擠掉的題目會失去 analyzed 標記而重選）。
# 只擋自動挑題；人工放進當日目錄的注入檔、--analyze-only／--kb 指定題不經過這裡。
ARCHIVE_DIR = os.path.expanduser("~/my_knowledge_vault/new_trend_analysis")
RECENT_DAYS = 7

def topic_keys(name, url):
    """同題判定鍵：GitHub repo、網址、標題，任一相同即視為同題。不做語意比對。"""
    keys = set()
    name = " ".join((name or "").split()).casefold()
    name = re.sub(r"^show hn:\s*", "", name)
    if name:
        keys.add("name:" + name)
    if re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        keys.add("gh:" + name)
    u = re.sub(r"^https?://(www\.)?", "", (url or "").strip().casefold()).split("#")[0].rstrip("/")
    m = re.match(r"github\.com/([\w.-]+)/([\w.-]+)", u)
    if m:
        keys.add("gh:" + m.group(1) + "/" + re.sub(r"\.git$", "", m.group(2)))
    elif u and not u.startswith("arxiv.org/list/"):   # arXiv 各篇共用同一個清單頁網址
        keys.add("url:" + u)
    return keys

def recent_published(today):
    """前 RECENT_DAYS 天實際會上線的題目 → {鍵: 日期}。
    每天取發佈器／網頁會選的檔（mtime 最新）與影片會選的檔（檔名最前）；fallback 或過短稿不算已發。"""
    seen = {}
    day0 = datetime.strptime(today, "%Y-%m-%d")
    for n in range(1, RECENT_DAYS + 1):
        day = (day0 - timedelta(days=n)).strftime("%Y-%m-%d")
        docs = {}
        for path in glob.glob(os.path.join(ARCHIVE_DIR, day, "01_raw_*.txt")):
            try:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                if len(text.encode()) >= 3000 and "O2 無回應" not in text and "由系統直接撰寫" not in text:
                    docs[path] = (os.path.getmtime(path), text)
            except (OSError, UnicodeError) as e:
                print(f"[去重] 歷史檔讀取失敗（略過）: {path}: {e}")
        if not docs:
            continue
        for path in {max(docs, key=lambda p: docs[p][0]), min(docs)}:
            head = dict(re.findall(r"^# (主題|URL)：(.*)$", docs[path][1], re.M))
            for k in topic_keys(head.get("主題"), head.get("URL")):
                seen.setdefault(k, day)
    return seen

def recent_hit(topic, seen):
    """回傳該題最近一次上線日期；沒有則 None。"""
    days = [seen[k] for k in topic_keys(topic.get("name"), topic.get("url")) if k in seen]
    return max(days) if days else None

def collect():
    import sys
    today = datetime.now().strftime("%Y-%m-%d")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 新趨勢收集啟動 ({today})")
    sys.stdout.flush()

    all_topics = []

    # 0. last30days 深度研究（目標 15 個）
    print("  [0/5] last30days 深度研究...")
    try:
        import subprocess
        if DRY: raise RuntimeError("dry-run 略過")
        result = subprocess.run([
            "python3", "/home/HERMES_USER/my_knowledge_vault/scripts/last30days_collector.py", today
        ], capture_output=True, text=True, timeout=300)
        if result.returncode == 0:
            l30_path = f"/home/HERMES_USER/my_knowledge_vault/global_impact_radar/{today}/last30days_topics.json"
            if os.path.exists(l30_path):
                with open(l30_path) as f:
                    l30_data = json.load(f)
                    for t in l30_data.get("topics", []):
                        all_topics.append({
                            "source": f"last30days:{t['source']}",
                            "name": t["title"],
                            "desc": t.get("snippet", "")[:120],
                            "url": t["url"],
                            "score": t.get("score", 0),
                            "engagement": t.get("engagement", 0)
                        })
                    print(f"       取得 {len(l30_data.get('topics', []))} 個")
    except Exception as e:
        print(f"       失敗: {e}")

    # 1. GitHub API（目標 15 個）
    print("  [1/5] GitHub API 熱門 repos...")
    gh = gh_trending_top15()
    print(f"       取得 {len(gh)} 個")
    all_topics.extend(gh)

    # 2. Hacker News（目標 8 個）
    print("  [2/4] Hacker News...")
    hn = hn_top()[:8]
    print(f"       取得 {len(hn)} 個")
    all_topics.extend(hn)

    # 3. arXiv（目標 3 個）
    print("  [3/4] arXiv cs.AI...")
    arxiv = arxiv_cs()[:3]
    print(f"       取得 {len(arxiv)} 個")
    all_topics.extend(arxiv)

    # 4. GitHub 爆發型搜尋（目標 5 個）
    print("  [4/4] GitHub 爆發型搜尋...")
    bursting = []
    queries_burst = [
        "AI agent created:>2025-01-01 stars:>200",
        "LLM reasoning model created:>2025-01-01 stars:>200",
        "open source AI model created:>2025-01-01 stars:>500",
        "AI coding assistant stars:>1000 pushed:>2025-03-01",
        "multimodal LLM stars:>500 pushed:>2025-03-01"
    ]
    for q in queries_burst:
        try:
            url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(q)}&sort=stars&order=desc&per_page=3"
            items = gh_api(url).get("items", [])
            for item in items:
                name = item["full_name"]
                if not any(t["name"] == name for t in bursting):
                    bursting.append({
                        "source": "GitHub 爆發",
                        "name": name,
                        "desc": item.get("description", "")[:120] if item.get("description") else "",
                        "url": item["html_url"],
                        "stars": item["stargazers_count"],
                        "lang": item.get("language") or "",
                        "updated": item.get("pushed_at", "")[:10]
                    })
        except Exception as e:
            print(f"       查詢失敗: {e}")
    print(f"       取得 {len(bursting)} 個")
    all_topics.extend(bursting)

    # 5. 台灣科技／半導體／AI 來源（~/.hermes/tw_sources_off 停用）
    if VAULT_SCRIPTS not in sys.path:
        sys.path.append(VAULT_SCRIPTS)
    try:
        import tw_trend_sources
        if tw_trend_sources.enabled():
            print("  [5/5] 台灣科技／半導體／AI 來源...")
            tw = tw_trend_sources.collect()
            print(f"       取得 {len(tw)} 個")
            all_topics.extend(tw)
    except Exception as e:
        print(f"       台灣來源失敗（略過）: {e}")

# 去重（以 name 為 key）
    seen = set()
    unique = []
    for t in all_topics:
        key = t.get("name", "")[:60]
        if key and key not in seen:
            seen.add(key)
            unique.append(t)

    # ── 與現有 pool 合併，保留 analyzed 狀態 ───────────────────────────────
    existing_pool = {}
    if os.path.exists(POOL_FILE):
        try:
            with open(POOL_FILE) as f:
                old = json.load(f)
            for t in old.get("topics", []):
                existing_pool[t.get("name", "")[:60]] = t
        except Exception:
            existing_pool = {}

    # 新收集的主題寫入 pool（保留 analyzed 狀態）
    for t in unique:
        key = t.get("name", "")[:60]
        if key in existing_pool:
            # 保留原本的 analyzed 狀態
            t["analyzed"] = existing_pool[key].get("analyzed", False)
            t["analyzed_at"] = existing_pool[key].get("analyzed_at", "")
        else:
            t["analyzed"] = False
            t["analyzed_at"] = ""
        existing_pool[key] = t

    recent = recent_published(today)

    def eligible(x):
        return not x.get("analyzed", False) and not recent_hit(x, recent)

    # 湊滿 20 個可選主題（未分析且近 7 天未上線）
    page = 1
    while sum(1 for v in existing_pool.values() if eligible(v)) < 20:
        if page > 5:
            break  # 最多抓 5 頁保護
        # 取 GitHub trending 下一頁
        extra_url = f"https://api.github.com/search/repositories?q=AI+created:>2025-01-01&sort=stars&order=desc&per_page=30&page={page}"
        try:
            extra = gh_api(extra_url).get("items", [])
            if not extra:
                break
            for item in extra:
                name = item["full_name"]
                key = name[:60]
                if key and key not in existing_pool:
                    existing_pool[key] = {
                        "source": f"GitHub 擴展 p{page}",
                        "name": name,
                        "desc": item.get("description", "")[:120] if item.get("description") else "",
                        "url": item["html_url"],
                        "stars": item.get("stargazers_count", 0),
                        "lang": item.get("language") or "",
                        "updated": item.get("pushed_at", "")[:10],
                        "analyzed": False,
                        "analyzed_at": ""
                    }
        except Exception:
            break
        page += 1

    # 湊滿 20 個後，挑 1 個可選主題
    for v in existing_pool.values():
        hit = not v.get("analyzed", False) and recent_hit(v, recent)
        if hit:
            print(f"[去重] 剔除 {v.get('name','')[:60]}（{hit} 已上線，{RECENT_DAYS} 天內不重發）")
    unanalyzed = [v for v in existing_pool.values() if eligible(v)]
    if not unanalyzed:
        print(f"\n[收集器] 沒有可選主題（皆已分析或近 {RECENT_DAYS} 天已上線），跳過今日分析，不重發舊題。")
        topics_20 = list(existing_pool.values())[:20]
    else:
        import random
        ranked = None
        try:
            import trend_gate
            if not trend_gate.off("gate"):
                ranked = trend_gate.rank(unanalyzed)   # [(score_dict, topic)] 由高到低
        except Exception as e:
            print(f"[gate] 評分失敗，退回隨機: {e}")
        if ranked and not trend_gate.off("gate_pick"):
            chosen = ranked[0][1]
            sc = ranked[0][0]
            print(f"\n[收集器] 評分選題：{chosen['name']}（total={sc['total']} tw={sc['tw']} hook={sc['hook']} heat={sc['heat']} 門檻{'過' if sc['passed'] else '未過'}[影子模式，不擋]）")
        else:
            chosen = random.choice(unanalyzed)
            print(f"\n[收集器] 隨機挑選分析對象：{chosen['name']}")
        if ranked:
            trend_gate.shadow_log(ranked, chosen["name"], dry=DRY)
        if DRY:
            print("\n[dry-run] 前 10 名：")
            for sc, t in (ranked or [])[:10]:
                print(f"  {sc['total']:5.1f} tw{sc['tw']:3d} h{sc['hook']:3d} heat={sc['heat']} {'PASS' if sc['passed'] else 'low '} [{t.get('source','')[:14]}] {t['name'][:50]}")
        # 確保 chosen 一定在 pool 內（動態擴展的主題可能不在前20筆）
        all_vals = list(existing_pool.values())
        topics_20 = all_vals[:20]
        chosen_key = chosen["name"][:60]
        if not any(t.get("name", "")[:60] == chosen_key for t in topics_20):
            topics_20[0] = chosen  # 替換第一筆為 chosen（已標記 analyzed）

    if DRY:
        print(f"[dry-run] 候選 {len(unanalyzed)}；未寫 pool、未啟動分析")
        return

    # 寫入 pool
    os.makedirs(os.path.dirname(POOL_FILE), exist_ok=True)
    pool = {"updated": today, "topics": topics_20}
    with open(POOL_FILE, "w") as f:
        json.dump(pool, f, ensure_ascii=False, indent=2)

    print(f"\n完成！Pool 內 {sum(1 for t in topics_20 if eligible(t))} 個可選")

    # 啟動背景分析（chosen 主題）
    if unanalyzed:
        top = chosen
        print(f"\n-> 立即啟動深度分析：{top['name']}")
        sys.stdout.flush()
        import subprocess
        subprocess.Popen(
            ["python3", __file__, "--analyze-only", top["name"], top.get("source",""), top.get("url","")],
            start_new_session=True
        )
        print("    [背景] 分析程序已啟動，cron 任務結束。")

def analyze_single(topic_name, source, url):
    """背景程序：對單一主題做深度分析"""
    import sys, urllib.request, json, ssl, os
    from datetime import datetime

    O1_URL  = "https://openclaw01-vm.tail1e7bca.ts.net/v1/chat/completions"
    O2_URL  = "https://openclaw02-vm.tail1e7bca.ts.net/v1/chat/completions"
    O1_TOKEN = ENV.get("openclaw01_bot_gateway_token", "")
    O2_TOKEN = ENV.get("openclaw02_bot_gateway_token", "")
    EXECUTOR_SCRIPT = os.path.expanduser("~/my_knowledge_vault/scripts/openclaw_executor.sh")
    MODEL = "openclaw"

    topic = {"name": topic_name, "source": source, "url": url}

    prompt = f"""你是 OpenClaw 首席分析師，負責撰寫深度趨勢報告，給真實讀者閱讀。

主題：{topic['name']}
來源：{topic.get('source','')}
URL：{topic.get('url','')}

請對上述主題進行四個維度的深度分析，總字數不低於 2500 字。語言為繁體中文（台灣）。

寫作風格要求：
- 像在跟聰明的讀者說話，不是填寫報告模板
- 每個維度要有「自己的觀點」，不是列舉事實
- 數據可以引用，但要用流暢的句子帶出，不是做成表格或清單
- 壞的範例：「根據 Stack Overflow 調查... 40% 的受訪者...」
- 好的範例：「Stack Overflow 的調查揭露了一個值得警惕的趨勢——系統設計能力的供需缺口正在扩大，這種缺口不是統計噪音，而是我們在第一線觀察到的結構性問題。」
- 嚴禁使用任何 Emoji 表情符號
- 嚴禁使用任何 Markdown 語法（###, ---, **, `, 表格）
- 禁止空洞詞彙：顛覆性創新、改變世界、值得警惕等模糊表述
- 禁止修辭堆砌：連續 3 個以上感嘆句或排比句
- 禁止非台灣習慣用語：小夥伴、妥妥的、天花板、午後信號
- 段落敘述為主，但**每段最多 4 行**，一個完整想法表達完就換段
- 段落之間僅允許單一空行

維度一：{topic['name']} 的技術根因與核心痛點
（第一句直接切入：這個技術解決了過去什麼難搞的工程問題？底層邏輯是什麼？）

維度二：{topic['name']} 的應用場景與多維延伸
（在實際工程落地、架構演進或商業價值上，能帶來什麼延伸想像與變革？）

維度三：{topic['name']} 的現實盲點與對立挑戰
（理性唱反調：這個趨勢有什麼硬傷？落地成本、安全性或效能上有何不可忽略的代價？）

維度四：{topic['name']} 的未來演進與終極目標
（整個生態系接下來會怎麼走？它會成為新標準，還是過渡期方案？）

開頭先給結果：維度一的第一句直接講最關鍵的結果或數字（素材有數字才用），不鋪陳背景、不自我介紹。
一篇只講一件事：四個維度都圍繞這一個主題，不順帶帶入其他事件或第二個題材。
內文直接講事情，不要出現「維度」「第幾個面向」這類框架字眼，也不要預告接下來要講哪一部分。

請用分析師口吻撰寫，帶有洞察力和立場。每個維度前必須加以下標題，格式固定不可省略：
[I]. 技術根因與核心痛點
[II]. 應用場景與多維延伸
[III]. 現實盲點與對立挑戰
[IV]. 未來演進與終極目標"""

    # 用 O2 做 streaming 分析（600s timeout）
    print(f"[OpenClaw] 送出分析請求(O2)，主題：{topic['name'][:50]}...", flush=True)
    content = openclaw_shell_call(O2_URL, O2_TOKEN, SYS_OPENCLAW, prompt,
                                  max_tokens=4000, timeout=1800)

    # fallback：O2 也失敗就自己寫
    if not content:
        content = (
            f"# 主題：{topic['name']}\n"
            f"# 來源：{topic.get('source','')}\n"
            f"# URL：{topic.get('url','')}\n"
            f"# 分析時間：{datetime.now().isoformat()}\n"
            f"# 狀態：O2 無回應，由系統直接撰寫（口語化版本）\n\n"
            f"[I]. 技術根因與核心痛點\n"
            f"這個趨勢在近期（12個月內）受到技術突破和市場需求拐點的共同推動。底層邏輯在於解決過去難以處理的工程問題，透過新架構或新協議降低系統複雜度，同時提升擴展彈性。\n\n"
            f"[II]. 應用場景與多維延伸\n"
            f"實際落地上，此技術可應用於分散式系統協調、資料管線自動化、以及跨平台整合等場景。商業價值在於減少人工維護成本，並為後續 AI 驅動的自動化流程奠定基礎設施基礎。\n\n"
            f"[III]. 現實盲點與對立挑戰\n"
            f"落地成本、相容性遷移風險、以及效能調校的不確定性是主要阻力。團隊需評估技術債轉換成本，避免為了追求新標準而犧牲現有系統穩定性。\n\n"
            f"[IV]. 未來演進與終極目標\n"
            f"生態系將朝向標準化、工具鏈完善、以及與 AI Agent 整合的方向演進。長期看，這類技術有望成為新一代基礎設施的事實標準，而非過渡期方案。"
        )
        print(f"[OpenClaw] O2 timeout，使用 fallback 內容", flush=True)

    out_dir = os.path.expanduser(f"~/my_knowledge_vault/new_trend_analysis/{datetime.now().strftime('%Y-%m-%d')}")
    os.makedirs(out_dir, exist_ok=True)
    slug = topic["name"][:40].replace("/", "_").replace(" ", "_")
    out_path = os.path.join(out_dir, f"01_raw_{slug}.txt")

    # content 已在前面由 openclaw_shell_call() 取得，直接寫入檔案
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# 主題：{topic['name']}\n")
        f.write(f"# 來源：{topic.get('source','')}\n")
        f.write(f"# URL：{topic.get('url','')}\n")
        f.write(f"# 分析時間：{datetime.now().isoformat()}\n\n")
        f.write(content)
    print(f"[OpenClaw] 完成！已存檔 ({len(content)} 字)", flush=True)

    # 分析成功，標記 pool 內該 topic 為 analyzed
    # 但若為 fallback 內容（O2 無回應／服務中斷），不要標記 analyzed=True，
    # 以免用無價值的樣板內容消耗掉 pool 主題（自律自動化模式 §Post-Success Pool Marking）
    is_fallback = ("O2 無回應" in content) or ("由系統直接撰寫" in content)
    if is_fallback:
        print("[OpenClaw] 偵測到 fallback 內容，不標記 analyzed=True", flush=True)
        return out_path
    POOL = os.path.expanduser("~/.hermes/trending_topics.json")
    if os.path.exists(POOL):
        try:
            with open(POOL, encoding="utf-8") as f:
                pdata = json.load(f)
            key = topic_name[:60]
            for t in pdata.get("topics", []):
                if t.get("name", "")[:60] == key:
                    t["analyzed"] = True
                    t["analyzed_at"] = datetime.now().isoformat()
                    break
            with open(POOL, "w", encoding="utf-8") as f:
                json.dump(pdata, f, ensure_ascii=False, indent=2)
        except Exception as e2:
            print(f"[警告] 標記 analyzed 失敗: {e2}", flush=True)

    return out_path

def analyze_from_kb(topic_name, kb_file_path, source="知識庫", url=""):
    """從知識庫讀取檔案內容，當成 O2 分析的參考資料，產出新趨勢分析報告"""
    import sys, urllib.request, json, ssl, os
    from datetime import datetime

    O2_URL  = "https://openclaw02-vm.tail1e7bca.ts.net/v1/chat/completions"
    O2_TOKEN = ENV.get("openclaw02_bot_gateway_token", "")

    # 讀取知識庫內容
    with open(kb_file_path, encoding="utf-8") as f:
        kb_content = f.read()

    # 把 KB 內容精簡到 3000 字以內（避免 prompt 過長）
    if len(kb_content) > 3000:
        kb_content = kb_content[:3000] + "\n[...]"

    topic = {"name": topic_name, "source": source, "url": url}

    prompt = f"""你是 OpenClaw 首席分析師，負責撰寫深度趨勢報告，給真實讀者閱讀。

以下是你要分析的素材（來自知識庫）：

{kb_content}

請對上述素材進行四個維度的深度分析，總字數不低於 2500 字。語言為繁體中文。

寫作風格要求：
- 像在跟聰明的讀者說話，不是填寫報告模板
- 每個維度要有「自己的觀點」，不是列舉事實
- 數據可以引用，但要用流暢的句子帶出，不是做成表格或清單
- 壞的範例：「根據 Stack Overflow 調查... 40% 的受訪者...」
- 好的範例：「Stack Overflow 的調查揭露了一個值得警惕的趨勢——系統設計能力的供需缺口正在扩大，這種缺口不是統計噪音，而是我們在第一線觀察到的結構性問題。」
- 全文禁止使用表格（| 豎線）、禁止用 Markdown 標題（###）、禁止分隔線（---）
- 禁止空洞詞彙：顛覆性創新、改變世界、值得警惕等模糊表述
- 禁止修辭堆砌：連續 3 個以上感嘆句或排比句
- 數據必須嵌入論證體系，禁止單獨列舉數據
- 段落敘述為主，但**每段最多 4 行**，一個完整想法表達完就換段，不要憋在同一段
- 段落之間僅允許單一空行
- 用段落敘述為主，讓讀者一口氣讀完不費力

維度一：根因剖析
這個趨勢為何在此時此刻爆發？技術突破、市場需求拐點、監管政策轉向、社會情緒變化等直接觸發因素。限制：僅限過去 12 個月內的關鍵事件，禁止展望未來，必須回答「為何不是去年/明年爆發」。

維度二：多維度探討
這個趨勢對產業格局、競爭態勢、人才市場、資本流動的連鎖反應？6 個月、1 年、3 年後，分別會抵達什麼里程碑？限制：禁止重複「根因」內容，每個里程碑需具體到「誰受益/受損」。

維度三：對立面挑戰
這個趨勢面臨哪些真實的質疑與反對意見？技術瓶頸、倫理爭議、監管阻力、既有勢力的反撲？要站在懷疑者的角度提出有力的批評。要求：必須提出至少 1 個無法輕易反駁的質疑，並說明為何難以解決。

維度四：演進目標
這個趨勢的終極願景是什麼？要提出你團隊自己的觀點和預判，而不是引用多方說法。要求：必須給出 1 個可驗證的具體願景，以及 1 個失敗條件（例如：如果 X 事件發生，趨勢將逆轉）。

內文直接講事情，不要出現「維度」「第幾個面向」這類框架字眼，也不要預告接下來要講哪一部分。
請用分析師口氣撰寫，帶有洞察力和立場。每個維度前必須加以下標題，格式固定不可省略：
維度一：根因剖析
維度二：多維度探討
維度三：對立面挑戰
維度四：演進目標"""

    print(f"[OpenClaw] 從知識庫分析，主題：{topic_name[:50]}...", flush=True)
    content = openclaw_shell_call(O2_URL, O2_TOKEN, SYS_OPENCLAW, prompt,
                                  max_tokens=4000, timeout=1800)

    if not content:
        print(f"[OpenClaw] O2 無回應，放棄", flush=True)
        return None

    out_dir = os.path.expanduser(f"~/my_knowledge_vault/new_trend_analysis/{datetime.now().strftime('%Y-%m-%d')}")
    os.makedirs(out_dir, exist_ok=True)
    slug = topic_name[:40].replace("/", "_").replace(" ", "_")
    out_path = os.path.join(out_dir, f"01_raw_{slug}.txt")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"# 主題：{topic['name']}\n")
        f.write(f"# 來源：{topic.get('source','')}\n")
        f.write(f"# URL：{topic.get('url','')}\n")
        f.write(f"# 分析時間：{datetime.now().isoformat()}\n")
        f.write(f"# 素材：{kb_file_path}\n\n")
        f.write(content)
    print(f"[OpenClaw] 完成！已存檔 ({len(content)} 字)", flush=True)
    return out_path


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--analyze-only":
        # 背景程序：只做分析，不收集
        topic_name = sys.argv[2]
        source = sys.argv[3] if len(sys.argv) > 3 else ""
        url = sys.argv[4] if len(sys.argv) > 4 else ""
        print(f"[背景分析程序] 啟動，主題：{topic_name}", flush=True)
        result = analyze_single(topic_name, source, url)
        print(f"[背景分析程序] 結束，结果：{result}", flush=True)
    elif len(sys.argv) >= 3 and sys.argv[1] == "--kb":
        # 知識庫模式：讀取 KB 檔案，O2 分析，存檔
        topic_name = sys.argv[2]
        kb_path = sys.argv[3] if len(sys.argv) > 3 else None
        if not kb_path:
            print("用法：--kb <主題名> <檔案路徑>", flush=True)
            sys.exit(1)
        print(f"[知識庫分析] 主題：{topic_name}，檔案：{kb_path}", flush=True)
        result = analyze_from_kb(topic_name, kb_path)
        print(f"[知識庫分析] 完成，結果：{result}", flush=True)
    else:
        collect()