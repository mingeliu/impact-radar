#!/usr/bin/env python3
"""新趨勢選題評分＋品質門檻（影子模式）。規則式、無 LLM、無網路。
total = 0.35*台灣相關 + 0.35*鉤子 + 0.30*熱度（各 0-100）。
選題：依 total 由高到低取第一個未分析者（取代 random.choice）。
門檻：passed = total>=GATE_MIN 且 鉤子>=30；目前為「影子模式」——只寫紀錄，絕不擋分析或發布。
紀錄：~/.hermes/gate_log/DATE.jsonl（dry-run 寫 DATE.dry.jsonl）。
開關：~/.hermes/gate_pick_off 或 GATE_PICK=0 → 回到隨機選題；~/.hermes/gate_off 或 GATE=0 → 完全不評分、不記錄。"""
import os, re, json, math
from datetime import datetime, date
GATE_MIN = 50; HOOK_MIN = 30; W = (0.35, 0.35, 0.30)
HOME = os.path.expanduser("~")
LOGDIR = f"{HOME}/.hermes/gate_log"

TW = {  # 小寫比對；值=權重（台灣供應鏈／市場／政策）
 "tsmc":40,"台積電":40,"taiwan":40,"台灣":30,"foxconn":35,"鴻海":35,"聯發科":35,"mediatek":35,"廣達":30,"緯創":30,"緯穎":30,"技嘉":22,"華碩":22,"日月光":30,
 "nvidia":30,"輝達":30,"黃仁勳":25,"semiconductor":30,"半導體":30,"晶圓":28,"先進封裝":30,"cowos":30,"hbm":28,"矽光子":28,"玻璃基板":32,"glass substrate":32,
 "chip":20,"晶片":22,"gpu":20,"ai server":30,"ai 伺服器":30,"伺服器":18,"data center":20,"資料中心":20,"export control":28,"出口管制":28,"tariff":26,"關稅":26,
 "apple":16,"iphone":16,"蘋果":16,"samsung":20,"三星":20,"intel":20,"英特爾":20,"amd":18,"supply chain":22,"供應鏈":25,"robot":14,"機器人":16,"humanoid":18,"人形":18,
 "battery":16,"電池":14,"電動車":14,"ev ":12,"nasdaq":12,"ipo":12,"earnings":12,"財報":14,"法說":16,"股價":12,"概念股":22,"deepseek":14,"openai":12,"anthropic":12,"minimax":8,"china":16,"中國":14,"美中":18,
}
TENS_EN = ["violate","ban","breach","leak","hits","freak","fail","lawsuit","exposed","vulnerab","shutdown","cuts","surge","crash","record","first","secret","doesn't tell","why isn","vs ","alternative","free","open-source","launch","introducing","now available","$"]
TENS_ZH = ["首度","首次","最大","暴增","暴跌","大漲","大跌","衝擊","重挫","創新高","創高","突破","禁令","禁售","曝","洩漏","漏洞","罰","訴訟","停產","缺貨","漲價","砍單","擴產","結盟","併購","收購","獨家","警告","隱憂","危機","關鍵","搶","悄悄","為何","為什麼"]

def _cjk(s): return len(re.findall(r"[一-鿿]", s))

def tw_score(t):
    s = (t.get("name", "") + " " + t.get("desc", "")).lower()
    v = sum(w for k, w in TW.items() if k in s)
    if t.get("tw_source"): v += 15   # 台灣科技媒體／台灣區新聞檢索本身即具在地性
    return min(100, v)

def hook_score(t):
    n = t.get("name", ""); s = n.lower(); v = 30
    if re.fullmatch(r"[\w.-]+/[\w.-]+", n): v -= 15
    if s.startswith("show hn"): v -= 5
    L = len(n)
    if _cjk(n) > L * 0.3: v += 15 if 14 <= L <= 40 else (5 if L > 40 else 0)
    else: v += 15 if 20 <= L <= 70 else (0 if L < 12 else 5)
    v += min(30, 12 * (sum(1 for k in TENS_EN if k in s) + sum(1 for k in TENS_ZH if k in n)))
    if re.search(r"\d|\$|％|%", n): v += 8
    if "?" in n or "？" in n: v += 8
    return max(0, min(100, v))

def _grams(s): 
    s = re.sub(r"[^\w一-鿿]", "", s.lower()); return {s[i:i+2] for i in range(len(s)-1)}
def _dups(topics):
    """跨來源報導同一件事的數量（2-gram Jaccard>=0.22）→ 熱度訊號"""
    g = [_grams(t.get("name", "")) for t in topics]; d = [0]*len(topics)
    for i in range(len(topics)):
        for j in range(i+1, len(topics)):
            a, b = g[i], g[j]
            if a and b and len(a & b) / len(a | b) >= 0.22: d[i] += 1; d[j] += 1
    return d

def heat_score(t, dup=0):
    p = t.get("points")
    if p: return min(100, int(26 * math.log10(p + 1)))        # HN：100pt≈52、500pt≈70、1000pt≈78
    if t.get("tw_source"): return min(100, 40 + 15 * min(dup, 3))
    if t.get("engagement") or t.get("score"):
        e = (t.get("engagement") or 0) + (t.get("score") or 0)
        return min(100, int(22 * math.log10(e + 1)))
    if str(t.get("source", "")).startswith("GitHub"):          # stars 是累計值，不代表當日熱度 → 以近期更新度近似
        try: age = (date.today() - date.fromisoformat(t.get("updated", ""))).days
        except Exception: age = 99
        return 45 if age <= 7 else 35
    return None                                                # 無資料 → 中性 50


# ---- 2026-12-26 熱門話題加權（Google Trends 台灣每日熱搜 RSS）＋事實查證守門；全部 fail-open：取不到資料＝不加權、不報錯 ----
HOT_TTL = 3 * 3600; HOT_FILE = f"{HOME}/.hermes/gate_log/hot_tw.json"
UNVERIFIED = ["傳聞", "據傳", "爆料", "疑似", "rumor", "allegedly", "unconfirmed", "reportedly", "未經證實", "網傳"]
def hot_terms():
    """台灣當日熱搜詞（含相關新聞標題）；快取 3 小時；失敗回空清單。"""
    try:
        import time, urllib.request, xml.etree.ElementTree as ET
        if os.path.exists(HOT_FILE) and time.time() - os.path.getmtime(HOT_FILE) < HOT_TTL: return json.load(open(HOT_FILE, encoding="utf-8"))
        r = urllib.request.urlopen(urllib.request.Request("https://trends.google.com/trending/rss?geo=TW", headers={"User-Agent": "Mozilla/5.0"}), timeout=10).read()
        root = ET.fromstring(r); ns = {"ht": "https://trends.google.com/trending/rss"}; out = []
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip().lower()
            if t: out.append(t)
            for n in it.findall("ht:news_item", ns):
                x = (n.findtext("ht:news_item_title", namespaces=ns) or "").strip().lower()
                if x: out.append(x)
        os.makedirs(os.path.dirname(HOT_FILE), exist_ok=True); json.dump(out, open(HOT_FILE, "w", encoding="utf-8"), ensure_ascii=False); return out
    except Exception:
        return []
def hot_hits(t, terms):
    """題目／描述與熱搜詞（或其相關新聞標題）的重疊：英文詞需 >=4 字元完整出現；中文以 2-gram 重疊 >=3 個視為命中。回傳命中數（上限 3）。"""
    s = (t.get("name", "") + " " + t.get("desc", "")).lower(); g = _grams(s); hits = 0
    for w in terms:
        if len(w) < 4 and not _cjk(w): continue
        if _cjk(w):
            gw = _grams(w)
            if len(gw) >= 3 and len(g & gw) >= 3: hits += 1
        elif w in s: hits += 1
        if hits >= 3: break
    return hits

def score(t, dup=0, terms=None):
    a, b, h = tw_score(t), hook_score(t), heat_score(t, dup)
    tot = round(W[0]*a + W[1]*b + W[2]*(50 if h is None else h), 1)
    veto = ["HOOK<30"] if b < HOOK_MIN else []
    hh = hot_hits(t, terms) if (terms and a >= 15) else 0   # 只對有台灣關聯（tw>=15）的題目加權，避免蹭無關熱搜
    tot = round(tot + min(12, 6 * hh), 1)                       # 熱門話題加權：最多 +12
    txt = (t.get("name", "") + " " + t.get("desc", "")).lower()
    if any(k in txt for k in UNVERIFIED) and dup < 2:           # 事實查證守門：傳聞類且只有單一來源 → 扣 25、標記
        tot = round(tot - 25, 1); veto.append("UNVERIFIED")
    return {"name": t.get("name", ""), "source": t.get("source", ""), "tw": a, "hook": b, "heat": h, "hot": hh, "total": tot, "veto": veto, "passed": (not veto and tot >= GATE_MIN)}

def off(flag):  # flag: 'gate' | 'gate_pick'
    return os.path.exists(f"{HOME}/.hermes/{flag}_off") or os.environ.get(flag.upper()) == "0"

def rank(candidates):
    d = _dups(candidates); terms = hot_terms()
    rows = [(score(t, d[i], terms), t) for i, t in enumerate(candidates)]
    rows.sort(key=lambda x: -x[0]["total"])
    return rows

def shadow_log(rows, chosen, dry=False):
    try:
        os.makedirs(LOGDIR, exist_ok=True)
        today = datetime.now().strftime("%Y-%m-%d")
        rec = {"ts": datetime.now().isoformat(timespec="seconds"), "mode": "shadow", "n": len(rows),
               "chosen": chosen, "chosen_score": next((r for r, t in rows if t.get("name") == chosen), None),
               "would_block": not next((r["passed"] for r, t in rows if t.get("name") == chosen), True),
               "top": [r for r, _ in rows[:10]], "pass_count": sum(1 for r, _ in rows if r["passed"])}
        with open(f"{LOGDIR}/{today}{'.dry' if dry else ''}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"[gate] 紀錄失敗（不影響流程）: {e}")
