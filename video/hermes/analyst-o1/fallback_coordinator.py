#!/usr/bin/env python3
"""多層 Fallback 分析師協調器（P1：接上真實 LLM 呼叫）
流程：讀 news_events.txt → 逐事件呼叫 LLM（單事件模式） → 合併加上 I./II./III. 標題 → 清洗
複用 unified.py 的 LLM 呼叫邏輯，確保行為一致。
2026-12-08 修正（根因＋守門）：
  1. 根因：原本每個事件都把「整份 news_events（3 個事件）」塞給 LLM，單事件陣列只用來查股票清單，
     LLM 並不知道這次該寫哪一則，三次都挑同一則（TeamViewer）寫，再被 ensure_event_title 硬貼上各自標題
     → 標題與內容錯置、三則同一新聞。現在每次呼叫只提供該事件自己的區塊，並明確要求只寫這一則。
  2. 生成後逐事件一致性檢查（標題關鍵詞須出現在內文＋與已通過事件不得內容重複）；
     不一致只重生該事件（上限 MAX_REGEN 次），仍失敗就捨棄該事件、保留通過者，並告警記錄。
2026-12-18：(a) 無事件（寧缺勿濫）時以 exit 3 結束、不寫 04_final；(b) NUMBER-GUARD 改以數值比對（兩成＝20%、10億美元＝$1B）並擴及事件標題
  （來源同類只有一個數值時自動換成來源寫法，否則只記錄）；(c) 寫檔前做截斷句檢查（段末、影響時序、股票說明），可修者退到最後完整子句，
  全部軟性記錄到 {ARCHIVE}/guards.log，不擋發文。
支援測試模式：GIR_TEST_MODE=1 時輸出到 {date}-TEST 目錄（影子驗證用，絕不碰正式目錄）。
"""
import sys, os, re
from datetime import datetime

TODAY = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
# 支援測試模式：GIR_TEST_MODE=1 時輸出到 {date}-TEST 目錄（影子驗證用，絕不碰正式目錄）
TEST_MODE = os.environ.get("GIR_TEST_MODE", "0") == "1"
BASE_DIR = os.environ.get("GIR_BASE_DIR", "/home/HERMES_USER/my_knowledge_vault/global_impact_radar")  # 離線驗證可覆寫
if TEST_MODE:
    ARCHIVE = f"{BASE_DIR}/{TODAY}-TEST"
else:
    ARCHIVE = f"{BASE_DIR}/{TODAY}"
os.makedirs(ARCHIVE, exist_ok=True)
D_ES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "event-selection", "harness", "scripts")  # trends_boost 所在
EVENTS_FILE = f"{ARCHIVE}/news_events.txt"
OUTPUT_FILE = f"{ARCHIVE}/04_final.txt"

# 載入 .env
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

# 複用 unified.py 的 LLM 函數
sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
import global_impact_radar_unified as unified

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def replace_english_title_with_chinese(report_text, en_title, zh_title):
    """將報告中的英文標題替換為中文標題（容忍標點/符號差異）"""
    # 無論是否替換標題，都要先移除 ensure_event_title 強制加上的 "I." 前綴
    # 使用 while 循環移除所有前導的羅馬數字前綴（防止 LLM 輸出已帶 I. 且 ensure_event_title 再加一次）
    while True:
        new_text = re.sub(r'^\s*I[IVX]*\.\s*', '', report_text)
        if new_text == report_text:
            break
        report_text = new_text
    
    if not en_title or not zh_title or en_title == zh_title:
        return report_text
    
    # 正規化去標點後匹配位置，再對原文切片替換
    en_norm = re.sub(r'[^\w\s]', '', en_title).lower()
    report_prefix = report_text[:200]
    report_norm = re.sub(r'[^\w\s]', '', report_prefix).lower()
    match_pos = report_norm.find(en_norm)
    
    if match_pos < 0:
        return report_text
    
    # 回溯原文位置做切片替換
    norm_idx = 0
    orig_idx = 0
    start_orig = 0
    end_orig = 0
    report_prefix = report_text[:200]
    en_norm_clean = re.sub(r'[^\w\s]', '', en_title).lower()
    
    while orig_idx < len(report_prefix):
        c = report_prefix[orig_idx]
        if re.match(r'[\w\s]', c):
            if norm_idx == match_pos and start_orig == 0:
                start_orig = orig_idx
            if norm_idx == match_pos + len(en_norm) - 1:
                end_orig = orig_idx + 1
            norm_idx += 1
        orig_idx += 1
    
    if start_orig < end_orig:
        report_text = report_text[:start_orig] + zh_title + report_text[start_orig + (end_orig - start_orig):]
    
    return report_text

MAX_REGEN = 2      # 單一事件不一致時最多重生次數（不重跑整批）
DUP_SIM = 0.5      # 摘要 bigram Jaccard ≥ 此值視為重複（歷史資料：不同事件多在 0.1–0.3，逐字重複為 1.0）

_STOP = {
    "the", "and", "for", "with", "from", "that", "this", "are", "was", "were", "has", "have", "had",
    "its", "into", "over", "after", "before", "about", "than", "then", "will", "can", "not", "but",
    "all", "new", "now", "how", "why", "what", "who", "you", "your", "our", "out", "off", "end",
    "ends", "says", "said", "amid", "more", "most", "just", "ask", "show", "via", "per", "may",
    "could", "would", "should", "get", "gets", "one", "two", "use", "uses", "using", "make", "makes",
}
_ALIAS = {"tesla": "特斯拉", "spacex": "太空探索", "google": "谷歌", "amazon": "亞馬遜", "samsung": "三星",
          "intel": "英特爾", "amd": "超微", "qualcomm": "高通", "meta": "Meta", "anthropic": "Anthropic"}


def split_event_blocks(events_text):
    """把 news_events.txt 依 I./II./III. 切成各事件區塊（含摘要、為何重要）。"""
    blocks, cur = [], None
    for line in events_text.split("\n"):
        if re.match(r'^\s*(?:I|II|III)\.\s', line):
            if cur is not None:
                blocks.append("\n".join(cur).rstrip())
            cur = [line.strip()]
        elif cur is not None:
            cur.append(line)
    if cur is not None:
        blocks.append("\n".join(cur).rstrip())
    return blocks


def build_single_event_text(block, title, hint=""):
    """單事件 prompt 內容：只含該事件自己的區塊（標記為 I.），並明確要求只寫這一則。"""
    body = re.sub(r'^\s*(?:I|II|III)\.\s*', 'I. ', block, count=1) if block else f"I. {title}"
    s = body + "\n\n【重要】本次只分析上面這「一個」事件。報告標題與全部內文都必須是這個事件本身，不得改寫成其他新聞。"
    if hint:
        s += "\n" + hint
    return s


def event_concepts(event):
    """事件標題的關鍵概念：每個概念是一組可接受的字面（英文原詞＋離線字典／別名的中文）。
    strong = 專有名詞型（CamelCase、含數字、全大寫），命中任一個即視為相符。"""
    en = event.get("title_en") or event.get("title", "")
    concepts = []
    seen = set()
    for tok in re.findall(r"[A-Za-z0-9]+(?:[-\.][A-Za-z0-9]+)*", en):
        tl = tok.lower()
        if len(tl) < 3 or tl in _STOP or tl in seen:
            continue
        seen.add(tl)
        forms = {tl, tl.replace("-", " ")}
        forms.update(p for p in re.split(r"[-\.]", tl) if len(p) >= 4)
        zh = _ALIAS.get(tl) or unified._OFFLINE_DICT.get(tl)
        if zh and len(zh) >= 2:
            forms.add(zh.lower())
        strong = bool(re.search(r"\d", tok) or re.search(r"[a-z][A-Z]", tok) or (tok.isupper() and len(tok) >= 3))
        concepts.append({"forms": forms, "strong": strong})
    if not concepts:  # 標題本身是中文：用中文雙字詞
        z = "".join(re.findall(r"[\u4e00-\u9fff]", en))
        for g in sorted({z[i:i + 2] for i in range(len(z) - 1)}):
            concepts.append({"forms": {g}, "strong": False})
    return concepts


def _title_score(event, text):
    """標題概念在內文（不含第一行，那是系統貼上的標題）的命中情形：(通過?, 命中比例, 命中數, 概念數)。"""
    concepts = event_concepts(event)
    if not concepts:
        return True, 1.0, 0, 0
    lines = text.strip().split("\n")
    low = ("\n".join(lines[1:]) if len(lines) > 1 else text).lower()
    hits = [c for c in concepts if any(f in low for f in c["forms"])]
    need = max(1, (len(concepts) + 1) // 2)
    ok = any(c["strong"] for c in hits) or len(hits) >= need
    return ok, len(hits) / len(concepts), len(hits), len(concepts)


def check_title_content(event, text, all_events=()):
    """標題↔內容一致性。判定「錯置」要有正面證據：本事件標題幾乎沒出現在內文，
    而當日另一個事件的標題反而明顯出現在這段內文（內文在寫別則新聞）→ 不一致。
    （歷史資料實測：只要求「標題關鍵詞必須出現」會誤殺 55% 的正常報告——英文標題與中文內文的跨語言比對太不可靠，
    所以只在有其他事件相符的證據時才判錯置。）"""
    own_ok, own_ratio, hits, n = _title_score(event, text)
    if own_ok:
        return True, f"標題關鍵詞命中 {hits}/{n}"
    for other in all_events:
        if other is event:
            continue
        ok2, r2, h2, n2 = _title_score(other, text)
        if ok2 and r2 > own_ratio:
            return False, f"內容在寫「{other.get('title', '')[:24]}」，與本事件標題不符（本事件關鍵詞命中 {hits}/{n}）"
    return True, f"標題關鍵詞命中偏低（{hits}/{n}），但無其他事件相符，放行"


def _grams(t):
    z = "".join(re.findall(r"[\u4e00-\u9fff]", t))
    return {z[i:i + 2] for i in range(len(z) - 1)}


def _summary(text):
    m = re.search(r"摘要：(.*?)(?=受益股|$)", text, re.S)
    return m.group(1) if m else text


def check_duplicate(text, accepted_texts):
    """與已通過事件的摘要比對；相似度 ≥ DUP_SIM 視為重複。回傳 (有重複?, 說明)。"""
    g = _grams(_summary(text))
    for k, other in enumerate(accepted_texts, 1):
        o = _grams(_summary(other))
        if g and o:
            sim = len(g & o) / len(g | o)
            if sim >= DUP_SIM:
                return True, f"與已通過的第 {k} 則內容重複（相似度 {sim:.2f}）"
    return False, ""


def check_event_consistency(event, text, accepted_texts, all_events=()):
    ok, why = check_title_content(event, text, all_events)
    if not ok:
        return False, "標題與內容不一致：" + why
    dup, why = check_duplicate(text, accepted_texts)
    if dup:
        return False, why
    return True, ""


def _clean_report(report_text, event):
    """沿用原有清洗：移除羅馬數字前綴、把英文標題換成中文標題。"""
    while True:
        new_text = re.sub(r'^\s*I[IVX]*\.\s*', '', report_text)
        if new_text == report_text:
            break
        report_text = new_text
    return replace_english_title_with_chinese(report_text, event.get('title_en', ''), event['title'])


def alert(msg):
    log(msg)
    try:
        unified.tg_notify(f"⚠️ <b>全球衝擊雷達分析階段</b> ({TODAY})\n{msg}")
    except Exception as e:
        log(f"[WARN] 告警發送失敗：{e}")


def guard_log(msg):
    """守門紀錄（軟性）：同時印出並寫入 {ARCHIVE}/guards.log。"""
    log(msg)
    try:
        with open(f"{ARCHIVE}/guards.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat()} {msg}\n")
    except Exception:
        pass


def guard_event_title(text, source_block):
    """事件標題（報告第一行）的數字必須與來源一致；回傳新文字。永不擲例外。"""
    try:
        from report_guards import fix_title_figures
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            if ln.strip():
                if re.match(r"^(FB鉤子|摘要|受益股|受害股|核心影響|影響時序)：", ln.strip()):
                    return text
                new, fixed, unresolved = fix_title_figures(ln, source_block)
                for x in fixed:
                    guard_log(f"  [NUMBER-GUARD/標題] 已修正數字 {x}：{new.strip()[:50]}")
                for x in unresolved:
                    guard_log(f"  [NUMBER-GUARD/標題] 無法修復（保留原標題）{x}：{ln.strip()[:50]}")
                lines[i] = new
                return "\n".join(lines)
    except Exception as e:
        guard_log(f"  [NUMBER-GUARD/標題] 執行失敗（略過）：{e}")
    return text


def call_llm_for_single_event(event_title, events_text, stock_list_text, event_idx, total_events,
                              event_block=None, hint=""):
    """對單一事件呼叫 LLM，回傳分析文字。
    只把該事件自己的區塊交給 LLM（2026-12-08 根因修正：原本傳整份 events_text，LLM 不知道該寫哪一則）。"""
    system_with_stock = unified.O1_PROMPT + f"""

【已驗證的台灣上市/櫃公司完整清單】
以下代號的公司是真實存在的台灣上市/櫃個股，請僅從這些公司中選擇受益股與受害股，絕不發明清單中沒有的公司：
{stock_list_text}


"""
    user_content = f"事件：\n{events_text}\n\n（股價將由系統在分析後自動查詢，請專注在事件影響分析）"
    
    # 呼叫單事件模式（傳入單一事件陣列）
    single_event = [{"title": event_title, "url": ""}]
    result, provider = unified.call_ai(build_single_event_text(event_block, event_title, hint), single_event)
    
    if provider == "SKIP":
        return None, "SKIP"
    
    # 清洗格式
    text = unified.normalize_to_brief_format(result)
    text = unified.ensure_event_title(text, single_event)
    text = unified.fix_report(text)
    text = unified.validate_and_filter_stocks(text)
    
    return text, provider

def main():
    if not os.path.exists(EVENTS_FILE):
        log(f"找不到 {EVENTS_FILE}")
        sys.exit(1)

    with open(EVENTS_FILE, "r", encoding="utf-8") as f:
        events_text = f.read()

    # 解析事件
    events = []
    for line in events_text.split("\n"):
        line = line.strip()
        if line.startswith(("I.", "II.", "III.")):
            events.append({"title": line.split(". ", 1)[-1], "url": ""})

    if not events:
        log("[NO-EVENT] 無合格事件可分析（事件挑選階段寧缺勿濫，本日不發文）")
        sys.exit(3)

    # 翻譯標題為中文（與主流程一致）
    events = unified.translate_titles(events)

    stock_list_text = unified.load_stock_list_for_prompt(events)
    
    # 逐事件呼叫 LLM（單事件模式，符合 O1_PROMPT 設計）
    log(f"開始分析 {len(events)} 個事件（逐事件模式）...")
    all_reports = []
    last_provider = "UNKNOWN"
    
    blocks = split_event_blocks(events_text)
    if len(blocks) != len(events):
        log(f"[WARN] 事件區塊數（{len(blocks)}）與事件數（{len(events)}）不符，改以標題單獨提示")
        blocks = [""] * len(events)

    accepted = []   # [(event, 清洗後報告)]
    dropped = []    # [(idx, 標題, 原因)]
    for idx, event in enumerate(events, 1):
        log(f"  分析事件 {idx}/{len(events)}：{event['title'][:50]}...")
        try:  # 2026-12-20 Google Trends 標題埋詞提示（事件挑選階段寫入 trends_hints.json）；無資料/失敗＝空字串
            sys.path.insert(0, f"{D_ES}"); import trends_boost; trends_hint = trends_boost.get_hint(ARCHIVE, idx - 1)
        except Exception:
            trends_hint = ""
        hint, final, reason = trends_hint, None, ""
        # 2026-12-27 人工定稿事件：原樣採用審過的 report，不呼叫 LLM（LLM 會生出未查證個股）。
        # 區塊帶定稿標記卻查不到定稿＝捨棄該事件（寧缺勿錯），不退回 LLM。
        attempts = range(MAX_REGEN + 1)
        if "【人工定稿事件】" in blocks[idx - 1]:
            attempts = range(0)
            try:
                sys.path.insert(0, D_ES); import manual_events
                entry = manual_events.match(event.get('title_en') or event['title'], TODAY)
            except Exception as e:
                entry = None; log(f"  [manual] 讀取失敗：{e}")
            if entry:
                event['title'] = entry['title']
                final, last_provider = entry['report'], "MANUAL"
                log(f"  [manual] 採用定稿 {entry['id']}")
            else:
                reason = "找不到人工定稿"
        for attempt in attempts:
            if attempt:
                log(f"  [CONSISTENCY] 事件 {idx} 重生 #{attempt}/{MAX_REGEN}（僅此事件）：{reason}")
            report_text, provider = call_llm_for_single_event(
                event['title'], events_text, stock_list_text, idx, len(events),
                event_block=blocks[idx - 1], hint=hint
            )
            if report_text is None:
                log(f"  事件 {idx} LLM 全部失敗，跳過")
                reason = "LLM 全部失敗"
                break
            last_provider = provider
            cleaned = guard_event_title(_clean_report(report_text, event), blocks[idx - 1])
            ok, reason = check_event_consistency(event, cleaned, [x[1] for x in accepted], events)
            if ok:
                final = cleaned
                break
            log(f"  [CONSISTENCY] 事件 {idx} 未通過：{reason}")
            hint = f"【上一次輸出與此事件不符（{reason}）。這次請嚴格只針對上面這個事件寫，標題關鍵詞必須出現在內文。】" + ("\n" + trends_hint if trends_hint else "")
        if final is None:
            dropped.append((idx, event['title'], reason))
        else:
            if "【人工定稿事件】" not in blocks[idx - 1]:   # 2026-12-31 未證實提議守門（人工定稿已審過，不動）
                try:
                    from report_guards import mark_unverified
                    final, marks = mark_unverified(final, blocks[idx - 1])
                    for n in marks:
                        guard_log(f"  [UNVERIFIED-GUARD] {n}")
                except Exception as e:
                    guard_log(f"  [UNVERIFIED-GUARD] 執行失敗（略過）：{e}")
            accepted.append((event, final))

    if dropped:
        alert("已捨棄 %d 則事件（重生 %d 次仍不一致或生成失敗），保留 %d 則：%s" % (
            len(dropped), MAX_REGEN, len(accepted),
            "；".join(f"第{i}則「{ti[:30]}」{why}" for i, ti, why in dropped)))
        try:
            with open(f"{ARCHIVE}/analyst_consistency.log", "a", encoding="utf-8") as f:
                for i, ti, why in dropped:
                    f.write(f"{datetime.now().isoformat()} DROP event{i} {ti} | {why}\n")
        except Exception:
            pass

    # 羅馬數字依「保留者」順序編號（捨棄後不留空號）；僅原本多事件時才加
    all_reports = []
    for pos, (ev, txt) in enumerate(accepted):
        all_reports.append(f"{['I', 'II', 'III'][pos]}. {txt}")   # 2026-12-22：單事件也要編 I.（下游 validate／建站／影片都以 I. 辨識事件；原僅多事件才加，單事件日會誤判事件數 0）

    if not all_reports:
        log("所有事件分析失敗，產出降級報告")
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write("服務降級通知：所有 LLM 均無法回應，抑制 FB 發文")
        sys.exit(1)

    # 合併報告
    combined = "\n\n".join(all_reports)
    
    log(f"分析師完成（{last_provider}），合併 {len(all_reports)} 事件報告...")
    
    # 2026-12-10：來源新聞沒有的百分比／金額預測不得出現在摘要與核心影響
    from report_guards import strip_unsourced_figures
    combined, removed = strip_unsourced_figures(combined, events_text)
    for clause in removed:
        log(f"  [NUMBER-GUARD] 移除無來源數字子句：{clause}")

    # 最終清洗（股價注入由 Step 4 負責）
    text = unified.sanitize_event_titles(unified.fix_report(combined))  # 2026-12-10: 實際產線在此寫檔，標題中文化必須接在這裡

    # 2026-12-18：截斷句檢查（軟性；可修者修、不可修者只記錄，不擋發文）
    from report_guards import check_and_repair_truncation
    text, trunc_notes = check_and_repair_truncation(text)
    for n in trunc_notes:
        guard_log(f"  [TRUNC-GUARD] {n}")
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(text)
    
    log(f"04_final.txt 已寫入 {OUTPUT_FILE}（{len(text)} 字元）")
    try:  # 2026-12-20 記錄每日埋詞結果（trends_log/DATE.jsonl，供檢討）
        import trends_boost; trends_boost.log_hooks(ARCHIVE, TODAY, text)
    except Exception:
        pass

if __name__ == "__main__":
    main()