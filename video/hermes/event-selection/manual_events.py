#!/usr/bin/env python3
"""人工注入事件（晨報）。資料檔：$GIR_BASE_DIR/manual_events.json（list，欄位見 REQUIRED）。
- date_from～date_to（含）以外一律忽略：過期條目不會殘留到之後的選題；同 id 只取第一筆；近幾天已入選過同標題者不重複。
- report＝審過的定稿（首行為標題、不含 I.），分析階段原樣採用、不呼叫 LLM（避免自行生出未查證個股）。
- 移除方式：刪掉該條目（或整個檔案）。
用法（唯讀檢查）：manual_events.py [YYYY-MM-DD]"""
import json, os, re, sys
from datetime import datetime

DEFAULT_BASE = "/home/HERMES_USER/my_knowledge_vault/global_impact_radar"
MARK = "【人工定稿事件】"
REQUIRED = ("id", "date_from", "date_to", "title", "source_name", "source_url", "summary", "notes", "report")


def path():
    return os.path.join(os.environ.get("GIR_BASE_DIR", DEFAULT_BASE), "manual_events.json")


def load_active(today, history=()):
    """回傳當日生效的條目；檔案不存在＝[]；格式錯誤的條目略過並印警告。"""
    try:
        with open(path(), encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:
        print(f"[manual] 無法讀取 {path()}：{e}")
        return []
    seen, out = set(), []
    done = {h.get("title") for h in history}
    for e in raw if isinstance(raw, list) else []:
        miss = [k for k in REQUIRED if not (isinstance(e, dict) and e.get(k))]
        if miss:
            print(f"[manual] 條目缺欄位略過：{miss}")
            continue
        if not (e["date_from"] <= today <= e["date_to"]) or e["id"] in seen or e["title"] in done:
            continue
        seen.add(e["id"])
        out.append(e)
    return out[:3]


def filter_candidates(items, entries):
    """自動候選中與人工事件同一則新聞者（exclude_regex 命中或同標題）剔除。"""
    def hit(t):
        return any(t == e["title"] or (e.get("exclude_regex") and re.search(e["exclude_regex"], t)) for e in entries)
    return [a for a in items if not hit(a.get("title", ""))]


def candidate(e):
    return {"title": e["title"], "url": e["source_url"], "source": "MANUAL", "score": 0, "topics": [],
            "manual_id": e["id"], "summary": e["summary"], "notes": e["notes"]}


def match(title, today):
    return next((e for e in load_active(today) if e["title"] == (title or "").strip()), None)


def strip_reviewed(content, today):
    """深度版用：拿掉人工定稿事件區塊（深度版會用 LLM 擴寫個股）。其餘事件重新由 I. 編號；全是人工事件回 ""。"""
    titles = {e["title"] for e in load_active(today)}
    if not titles:
        return content
    parts = [p.strip() for p in re.split(r"\n(?=[IVX]+\.\s)", content.strip())]
    keep = [p for p in parts if re.sub(r"^[IVX]+\.\s+", "", p.split("\n", 1)[0]).strip() not in titles]
    if len(keep) == len(parts):
        return content
    return "\n\n".join(re.sub(r"^[IVX]+\.\s+", f"{['I', 'II', 'III'][i]}. ", p) for i, p in enumerate(keep[:3]))


if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        sys.exit(0)
    d = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
    for x in load_active(d):
        print(x["id"], x["date_from"], x["date_to"], x["title"])
