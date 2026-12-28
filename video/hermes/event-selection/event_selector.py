#!/usr/bin/env python3
"""事件選擇器：從 news_top10.json 選 3 個高相關事件，輸出 AI 可用的格式
- 相關性過濾：關鍵字白名單（台股產業鏈相關）
- 不足 3 則時，依熱度補齊
- 2026-12-08：同主題去重前移到挑選階段（見 same_topic）；同主題只取 1 則，
  不足 3 則回候選池補下一則不同主題；候選真的不足就維持較少事件，不硬湊
- GIR_TEST_MODE=1 時輸出到 {date}-TEST 目錄
- 2026-12-18：相關性改為「強關鍵字（台股產業鏈）或 弱關鍵字＋事件訊號」兩級門檻，純技術文不再入選；
  新增跨日同題材去重（比對近 HISTORY_DAYS 天已入選事件）；沒有合格事件時回 0 則（寧缺勿濫，不再退用非相關題）。
  GIR_BASE_DIR 可改資料根目錄（離線驗證用，預設為正式目錄）。
"""
import sys, json, os
from datetime import datetime

TODAY = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
TEST_MODE = os.environ.get("GIR_TEST_MODE", "0") == "1"
BASE_DIR = os.environ.get("GIR_BASE_DIR", "/home/HERMES_USER/my_knowledge_vault/global_impact_radar")
ARCHIVE = f"{BASE_DIR}/{TODAY}-TEST" if TEST_MODE else f"{BASE_DIR}/{TODAY}"
TOP10_FILE = f"{ARCHIVE}/news_top10.json"
EVENTS_FILE = f"{ARCHIVE}/news_events.txt"

# 台股產業鏈相關關鍵字（英文小寫比對 + 中文直接比對）
# 強：與台股供應鏈／權值股直接掛鉤，單獨命中即算相關
STRONG_KEYWORDS = [
    "chip", "semiconductor", "nvidia", "tsmc", "amd", "intel", "gpu", "hbm", "foundry", "wafer",
    "asml", "micron", "sk hynix", "dram", "nand", "foxconn", "quanta", "mediatek", "qualcomm", "broadcom",
    "iphone", "apple", "samsung", "huawei", "tesla", "jensen huang", "data center", "datacenter", "supply chain",
    "export control", "export curb*", "tariff", "sanction", "rare earth", "asic", "fpga", "memory chip",
    "electric vehicle", "battery",
    "晶片", "晶圓", "半導體", "封測", "記憶體", "伺服器", "資料中心", "電動車", "電池", "機器人", "面板",
    "輝達", "台積電", "聯發科", "鴻海", "廣達", "緯創", "蘋果", "三星", "華為", "特斯拉", "供應鏈",
    "關稅", "制裁", "出口管制", "稀土", "費半", "那斯達克", "台股", "台灣",
]
# 弱：泛科技詞（ai、model、security…），單獨命中不夠，必須同時帶「事件訊號」才算相關
WEAK_KEYWORDS = [
    "ai", "artificial intelligence", "llm", "gpt", "model", "cloud", "server", "aws", "azure", "gcp",
    "google", "microsoft", "meta", "amazon", "openai", "anthropic", "arm", "pc", "laptop", "display",
    "robot", "drone", "iot", "security", "cyber", "ransomware", "malware", "vulnerability", "exploit",
    "quantum", "storage", "database", "人工智慧", "雲端", "資安",
]
# 事件訊號：商業／政策／市場事件（財報、併購、禁令、訴訟和解、罰款、漲價、投資…）
EVENT_SIGNALS = [
    "earnings", "revenue", "profit", "ipo", "acquisition", "acquire*", "merger", "layoff", "regulation",
    "antitrust", "lawsuit", "sue*", "settle*", "fine", "ftc", "doj", "probe*", "investigat*", "ban",
    "banned", "block", "restrict*", "shortage", "price hike", "invest*", "billion", "trillion", "deal",
    "partnership", "expand*", "market cap", "valuation", "stock", "shares", "outage", "breach", "recall",
    "財報", "營收", "獲利", "併購", "裁員", "禁令", "和解", "罰款", "調查", "漲價", "投資", "億", "兆", "市值", "股價",
]


def _hit(t, keywords):
    """英文詞需整詞比對（intel 不命中 intelligence、deal 不命中 ideal；允許複數 s/es）；
    詞尾加 * 代表詞幹（invest* 命中 investment／investors）；中文直接子字串比對。"""
    import re
    for kw in keywords:
        k = kw.lower()
        if k.isascii():
            stem = k.endswith("*")
            k = k.rstrip("*")
            pat = r"\b" + re.escape(k) + ("" if stem else r"(?:s|es)?(?![a-z])")
            if re.search(pat, t):
                return k
        elif k in t:
            return k
    return None


# 個人專案／技術教學／舊文常見字樣：這類標題即使命中強關鍵字，也必須另有事件訊號才算新聞
HOBBY_MARKERS = [
    "open-source", "open source", "clean-room", "rust", "kernel", "font", "webgl", "driver", "compiler",
    "emulator", "tutorial", "password", "error", "bug", "library", "framework", "protocol", "[pdf]", "[video]",
]
_OLD_YEAR = r"\((?:19|20)\d\d\)\s*$"  # HN 舊文標記，如「(2023)」


# 2026-12-28 台股傳導守門：只靠這些通用硬體詞命中、又沒有事件訊號的標題是技術趣聞（反例：「JSON Huang: an algorithm for parsing JSON on GPUs」
# 被寫成緯穎／廣達受惠），原文撐不起台股傳導路徑。
GENERIC_HW = {"gpu", "fpga", "asic"}


def tech_trivia(title):
    """是否為「只有通用硬體詞、沒有事件訊號」的技術趣聞。"""
    t = (title or "").lower()
    hits = {k.rstrip("*") for k in STRONG_KEYWORDS if _hit(t, [k])}
    return bool(hits) and hits <= GENERIC_HW and not _hit(t, EVENT_SIGNALS)


def is_relevant(title):
    """與台股產業鏈相關：命中強關鍵字；或命中弱關鍵字且同時帶事件訊號。通用硬體詞的技術趣聞除外。"""
    if not title:
        return False
    import re
    if tech_trivia(title):
        return False
    t = title.lower()
    signal = _hit(t, EVENT_SIGNALS)
    hobby = _hit(t, HOBBY_MARKERS) or re.search(_OLD_YEAR, t)
    if _hit(t, STRONG_KEYWORDS):
        return bool(signal) if hobby else True
    return bool(_hit(t, WEAK_KEYWORDS) and signal and not hobby)


_STOP = {
    "the", "and", "for", "with", "from", "that", "this", "are", "was", "were", "has", "have",
    "had", "its", "into", "over", "after", "before", "about", "than", "then", "will", "can",
    "not", "but", "all", "new", "now", "how", "why", "what", "who", "you", "your", "our",
    "out", "off", "end", "ends", "says", "said", "amid", "more", "most", "just", "up", "down",
    "ask", "show", "hn", "vs", "via", "per", "may", "could", "would", "should", "get", "gets",
}


def _tokens(title):
    """主題關鍵詞：英文詞（≥3 字、去停用詞、去尾 s）＋中文雙字詞。"""
    import re
    t = (title or "").lower()
    words = set()
    for w in re.findall(r"[a-z0-9][a-z0-9\-\.]*", t):
        w = w.strip("-.")
        if len(w) < 3 or w in _STOP:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        words.add(w)
    zh = "".join(re.findall(r"[\u4e00-\u9fff]", t))
    words.update(zh[i:i + 2] for i in range(len(zh) - 1))
    return words


def same_topic(a, b):
    """判斷兩則新聞是否同一主題：同網址；或標題共享關鍵詞夠多
    （共享 ≥3，或共享 ≥2 且 Jaccard ≥ 0.3）；或 topics 欄位有交集且至少共享 1 個關鍵詞。"""
    ua, ub = a.get("url") or "", b.get("url") or ""
    if ua and ua == ub:
        return True
    ta, tb = _tokens(a.get("title")), _tokens(b.get("title"))
    common = ta & tb
    if len(common) >= 3:
        return True
    if len(common) >= 2 and len(common) / max(1, len(ta | tb)) >= 0.3:
        return True
    pa, pb = a.get("topics") or [], b.get("topics") or []
    if isinstance(pa, list) and isinstance(pb, list) and (set(map(str, pa)) & set(map(str, pb))) and common:
        return True
    return False


HISTORY_DAYS = 5


def same_topic_xday(a, b):
    """跨日同題材。英文詞（含數字型號）：同日規則（same_topic）＋「共享 ≥2 個詞且佔較短標題 ≥60%」——
    同一件事隔天標題常較長／較短（GPT-6.3 Astra ↔ GPT-6.3 Astra is a beast…），Jaccard 會偏低。
    中文雙字詞雜訊大（輝達、晶片、中國 幾乎每天都有），要求共享 ≥5 個且 Jaccard ≥0.3。"""
    ua, ub = a.get("url") or "", b.get("url") or ""
    if ua and ua == ub:
        return True
    ta, tb = _tokens(a.get("title")), _tokens(b.get("title"))
    isz = lambda w: all("\u4e00" <= c <= "\u9fff" for c in w)
    ea, eb = {w for w in ta if not isz(w)}, {w for w in tb if not isz(w)}
    ca, cb = ta - ea, tb - eb
    ce = ea & eb
    if len(ce) >= 3 or (len(ce) >= 2 and len(ce) / max(1, min(len(ea), len(eb))) >= 0.6):
        return True
    cc = ca & cb
    return len(cc) >= 5 and len(cc) / max(1, len(ca | cb)) >= 0.3


def load_history(today=TODAY, days=HISTORY_DAYS):
    """近 days 天（不含今天、不含 -TEST）已入選的事件：[{title, url, date}]。
    來源＝各日 news_events.txt（入選事件原標題）；url 由當日 news_top10.json／news_pool.json 以標題回查。"""
    import re
    from datetime import timedelta
    out = []
    try:
        d0 = datetime.strptime(today, "%Y-%m-%d")
    except ValueError:
        return out
    for n in range(1, days + 1):
        ds = (d0 - timedelta(days=n)).strftime("%Y-%m-%d")
        day_dir = f"{BASE_DIR}/{ds}"
        try:
            with open(f"{day_dir}/news_events.txt", encoding="utf-8") as f:
                titles = [m.group(1).strip() for m in (re.match(r"^\s*(?:I|II|III)\.\s+(.+)$", ln) for ln in f) if m]
        except OSError:
            continue
        urls = {}
        for name in ("news_top10.json", "news_pool.json"):
            try:
                with open(f"{day_dir}/{name}", encoding="utf-8") as f:
                    for a in json.load(f):
                        urls.setdefault((a.get("title") or "").strip(), a.get("url", ""))
            except (OSError, ValueError):
                pass
        for t in titles:
            out.append({"title": t, "url": urls.get(t, ""), "date": ds})
    return out


def drop_seen(cands, history):
    """去掉與近幾天已入選事件同題材者；回傳 (保留, [(被去掉的標題, 對應舊事件, 日期)])。"""
    kept, dropped = [], []
    for a in cands:
        hit = next((h for h in history if same_topic_xday(a, h)), None)
        if hit is None:
            kept.append(a)
        else:
            dropped.append((a.get("title", ""), hit["title"], hit["date"]))
    return kept, dropped


def pick_top3_events(top10):
    """優先選相關性高的事件，不足 3 則依熱度補齊；
    同主題只取 1 則，被略過的同主題候選不佔名額，由候選池下一則不同主題遞補；
    候選用盡仍不足就維持較少事件（不硬湊）。"""
    relevant = []
    others = []
    for a in top10:
        title = a.get("title", "")
        if is_relevant(title):
            relevant.append(a)
        else:
            others.append(a)

    selected = []
    skipped = []
    dup_log = []
    for a in relevant + others:
        if len(selected) >= 3:
            skipped.append(a)
            continue
        hit = next((s for s in selected if same_topic(a, s)), None)
        if hit is not None:
            dup_log.append((a.get("title", ""), hit.get("title", "")))
            skipped.append(a)
            continue
        selected.append(a)

    for dup, keep in dup_log:
        print(f"同主題略過：「{dup}」≈「{keep}」")
    return selected, len(relevant), skipped


# 2026-12-10：社群求助／個人心得貼文不是新聞事件
_PERSONAL = r"^(ask|show|tell|launch) hn\b|^(i|i'm|i've|my|we) |\bi (asked|am|built|made|rebuilt|wrote)\b|\bask(ed)? hn\b"
# 台灣供應鏈政策／產業事件（Google News 繁中），排除個股行情與股利類
_GN_STRONG = ("聯準會", "Fed", "升息", "降息", "美中", "甲骨文", "財報", "出口管制", "關稅", "制裁", "禁令", "晶片", "半導體", "供應鏈", "輝達", "台積電", "AI伺服器", "記憶體")
_GN_SKIP = ("填息", "股利", "除息", "配息", "行情", "解盤", "漲停", "收盤", "開盤", "台股", "股價", "法人")


def is_personal(title):
    import re
    return bool(re.search(_PERSONAL, (title or "").lower()))


def pick_from_pool(top10, pool, history=()):
    """候選＝Top10＋完整池中的相關新聞；HN 熱度分數遠高於 GN，故另保留第三則給台灣供應鏈要聞。
    相關題一則都沒有時才用非相關題；寧可少於 3 則也不硬湊。"""
    import re
    cands = list(top10)
    known = {a.get("url") for a in cands}
    cands += [a for a in pool if a.get("url") not in known]
    news = [a for a in cands if not is_personal(a.get("title", ""))]
    gn = []
    for a in news:
        t = a.get("title", "")
        if a.get("source") == "GN" and any(k in t for k in _GN_STRONG) and not any(k in t for k in _GN_SKIP):
            gn.append(dict(a, title=re.sub(r"\s+-\s+[^-]{1,20}$", "", t)))  # 去掉「 - 媒體名」
    relevant = [a for a in news if a.get("source") != "GN" and is_relevant(a.get("title", ""))]
    for a in news:
        if a.get("source") != "GN" and tech_trivia(a.get("title", "")):
            print(f"[台股傳導守門] 剔除（通用硬體詞、無事件訊號，原文撐不起台股傳導）：{a.get('title', '')}")
    relevant, seen_dropped = drop_seen(relevant, history)
    try:  # 2026-12-20 Google Trends 選題加權（+20% 上限）；任何失敗/逾時＝維持原順序，不中斷（關閉：GIR_TRENDS=0 或 touch ~/.hermes/trends_off）
        import trends_boost
        relevant = trends_boost.reorder(relevant, ARCHIVE, TODAY)
    except Exception as e:
        print(f"[trends] 加權略過：{type(e).__name__}: {e}")
    gn, gn_dropped = drop_seen(gn, history)
    for dup, old_t, old_d in seen_dropped + gn_dropped:
        print(f"跨日同題材略過：「{dup}」≈ {old_d}「{old_t}」")
    selected, _, skipped = pick_top3_events(relevant)
    if gn:
        extra = next((g for g in gn if not any(same_topic(g, s) for s in selected[:2])), None)
        if extra:
            selected = selected[:2] + [extra]
    # 2026-12-18：沒有合格事件就回 0 則（寧缺勿濫），不再退用非相關題
    return selected, len(relevant) + len(gn), skipped


def build_events_text(events):
    """轉為 AI 可用格式"""
    lines = ["事件："]
    labels = ["I", "II", "III"]
    for i, e in enumerate(events):
        if i >= 3:
            break
        title = e.get("title", "")
        summary = e.get("title", "")
        lines.append(f"{labels[i]}. {title}")
        if e.get("manual_id"):   # 2026-12-27 人工注入事件：查證限制全文寫進事件內文
            lines.append(f"   摘要：{e['summary']}")
            lines.append(f"   為何重要：【人工定稿事件】來源 {e['url']}。不能講錯的地方：" + "".join(e["notes"]))
        else:
            lines.append(f"   摘要：{summary[:200]}")
            lines.append(f"   為何重要：請分析此事件對台灣股市的傳導路徑與影響")
        lines.append("")
    return "\n".join(lines)


def main():
    if not os.path.exists(TOP10_FILE):
        print(f"找不到 {TOP10_FILE}")
        sys.exit(1)

    with open(TOP10_FILE, "r", encoding="utf-8") as f:
        top10 = json.load(f)

    try:
        with open(f"{ARCHIVE}/news_pool.json", "r", encoding="utf-8") as f:
            pool = json.load(f)
    except (OSError, ValueError):
        pool = []
    history = load_history()
    try:  # 2026-12-27 人工注入事件（manual_events.py）：當日生效者排第一；任何失敗＝照舊自動選題
        import manual_events
        manual = manual_events.load_active(TODAY, history)
    except Exception as e:
        print(f"[manual] 略過：{type(e).__name__}: {e}")
        manual = []
    cand10, candp = (manual_events.filter_candidates(x, manual) for x in (top10, pool)) if manual else (top10, pool)
    selected, rel_count, skipped = pick_from_pool(cand10, candp, history)
    if manual:
        selected = ([manual_events.candidate(e) for e in manual] + selected)[:3]
    # 來源連結（build_static_site.attach_sources）以標題比對 news_top10.json，Top10 外的入選題要補進去
    titles = {a.get("title") for a in top10}
    extra = [a for a in selected if a.get("title") not in titles]
    if extra:
        with open(TOP10_FILE, "w", encoding="utf-8") as f:
            json.dump(top10 + extra, f, ensure_ascii=False, indent=2)
    for a in selected:
        print(f"入選 [{a.get('source', '?')}] {a.get('title', '')}")
    try:  # 2026-12-20 埋詞提示（供 fallback_coordinator 注入 FB 鉤子提示）；失敗不影響
        import trends_boost
        trends_boost.write_hints(selected, ARCHIVE, TODAY)
    except Exception as e:
        print(f"[trends] 埋詞提示略過：{type(e).__name__}: {e}")
    events_text = build_events_text(selected)

    with open(EVENTS_FILE, "w", encoding="utf-8") as f:
        f.write(events_text)

    print(f"已輸出 {len(selected)} 個事件到 {EVENTS_FILE}")
    print(f"相關性過濾：{rel_count} 則通過台股相關性門檻，{len(skipped)} 則被略過（歷史比對 {len(history)} 則）")
    marker = f"{ARCHIVE}/no_event_today"  # wrapper 見此檔即跳過當日分析／發文（正常結束，不重試、不報失敗）
    if selected:
        if os.path.exists(marker):
            os.remove(marker)
    else:
        with open(marker, "w", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat()} 無通過台股相關性門檻且未重複的事件\n")
    if not selected:
        print("[NO-EVENT] 今日沒有通過台股相關性門檻且未重複的事件，寧缺勿濫（分析階段將不發文）")


if __name__ == "__main__":
    main()
