#!/usr/bin/env python3
"""FB 發文器（P2：複用 unified 邏輯）
讀 04_final.txt → 清洗 → 發主文（紫色漸層）→ 首則留言（連結導流）。
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, flags={"--defer-post"}, pos=(0, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, re
from datetime import datetime

TODAY = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
ARCHIVE = f"/home/HERMES_USER/my_knowledge_vault/global_impact_radar/{TODAY}"
REPORT = f"{ARCHIVE}/04_final.txt"

# 載入 .env
env_path = os.path.expanduser("~/.env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ[k] = v.strip()

# 複用 unified.py 的 post_to_fb
sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
import global_impact_radar_unified as unified

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

VALIDATE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "..", "..", "quality-validation", "harness", "scripts", "validate.py")
HARD_FAIL = ("報告存在", "非降級", "事件數", "關鍵區段", "字數")  # 這些 FAIL 不發文
MARKER = f"{ARCHIVE}/fb_posted_main.txt"
DEFERRED = f"{ARCHIVE}/fb_main_deferred.json"  # 2026-12-21：03:00 只產文建站（--defer-post），06:30 才發主文
DEFER_POST = "--defer-post" in sys.argv

def run_gate():
    """發文前品質閘門：呼叫 validate.py --pre，回傳 (通過?, 失敗項目清單)"""
    import subprocess
    r = subprocess.run([sys.executable, VALIDATE, TODAY, "--pre"], capture_output=True, text=True)
    fails = [l.split("[FAIL]", 1)[1].strip() for l in r.stdout.splitlines() if "[FAIL]" in l]
    if r.returncode != 0 and not fails:
        fails = ["validate.py 執行異常 rc=%d" % r.returncode]  # 閘門自身壞掉不得靜默放行
    return r.returncode == 0, fails

def dedupe_events(text):
    """同日事件 bigram 相似度 >0.15 視為同一新聞，只留第一則；回傳 (新文字, 移除數)"""
    parts = re.split(r"\n(?=[IVX]+\.\s)", text.strip())
    events = [p for p in parts if re.match(r"[IVX]+\.\s", p.strip())]
    def grams(t):
        z = "".join(re.findall(r"[\u4e00-\u9fff]", t)); return set(z[i:i+2] for i in range(len(z)-1))
    kept = []
    for e in events:
        g = grams(e)
        if g and any(grams(k) and len(g & grams(k)) / max(1, len(g | grams(k))) > 0.15 for k in kept):
            continue
        kept.append(e)
    return "\n\n".join(kept), len(events) - len(kept)

def alert(msg):
    log(msg)
    try:
        unified.tg_notify(f"⚠️ <b>全球衝擊雷達品質閘門</b> ({TODAY})\n{msg}")
    except Exception as e:
        log(f"[WARN] 告警發送失敗：{e}")

def main():
    # 防重複：今日主文已發過就整段跳過（含建站），重跑／重試都不會發第二篇
    if os.path.exists(MARKER) and os.path.getsize(MARKER) > 0:
        log(f"[SKIP-MARKER] 今日主文已發過（{open(MARKER).read().strip()}），跳過建站與發文")
        return

    if not os.path.exists(REPORT):
        log(f"找不到 {REPORT}")
        sys.exit(1)

    # 守門前移：先驗收，再建站／發文
    ok, fails = run_gate()
    if not ok:
        log(f"[GATE] 驗收未過：{fails}")
        if any(f in HARD_FAIL for f in fails):
            alert(f"硬性失敗 {fails}，本次不發文（降級／缺報告／結構不全）")
            sys.exit(1)
        with open(REPORT, "r", encoding="utf-8") as f:
            orig = f.read()
        deduped, removed = dedupe_events(orig)
        if removed > 0:
            import shutil
            shutil.copy(REPORT, f"{REPORT}.pre_dedupe")
            with open(REPORT, "w", encoding="utf-8") as f:
                f.write(deduped)
            log(f"[GATE] 事件重複：移除 {removed} 則（原檔備份 04_final.txt.pre_dedupe）")
            ok, fails = run_gate()
        if not ok:
            alert(f"重試後仍有品質問題 {fails}；依「不停自動發文」發出最佳一版一次（marker 防重複）")

    with open(REPORT, "r", encoding="utf-8") as f:
        report_text = f.read()

    # 靜態站 URL（先嘗試部署，再發文帶連結）
    article_url = None
    import site_push
    reuse = (not DEFER_POST and os.path.exists(DEFERRED)
             and not os.path.exists(site_push.deploy_flag(ARCHIVE, "main"))
             and site_push.page_current(f"{unified.SITE_BASE}/{TODAY}", os.path.join(os.path.dirname(ARCHIVE), "site", f"{TODAY}.html")))
    if reuse:
        # 06:30 發文：沿用 03:00 已建好的站台網址，不重建
        import json
        article_url = json.load(open(DEFERRED)).get("url")
        log(f"沿用 03:00 已建站網址：{article_url}")
    else:
        try:
            article_url = unified.build_static_site_and_deploy(report_text, ARCHIVE, TODAY)
            log(f"靜態站部署：{article_url}")
        except Exception as e:
            site_push.mark_deploy_failed(ARCHIVE, "main", f"{TODAY} {e}")

    if DEFER_POST:
        import json
        json.dump({"url": article_url, "built_at": datetime.now().isoformat(timespec="seconds")}, open(DEFERRED, "w"))
        log("[DEFER] 已產文建站，FB 主文延後至 06:30 發（不發文）")
        return

    # 發 FB 主文 + 首則留言（post_to_fb 內亦有 marker 防線）
    log("發 FB 主文...")
    post_id, status = unified.post_to_fb(report_text, article_url)
    if status == "SKIP":
        log("FB 憑證不足或降級，跳過發文")
        sys.exit(1)
    elif "FAIL" in status:
        log(f"FB 發文失敗：{status}")
        sys.exit(1)
    else:
        log(f"FB 發文成功：post_id={post_id}")

if __name__ == "__main__":
    main()
