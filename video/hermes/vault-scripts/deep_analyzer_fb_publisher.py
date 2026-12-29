#!/usr/bin/env python3
"""
全球衝擊雷達深度版 Facebook 發文 Script
由 cron job 03:45 觸發，發佈主文 + 首則留言含深度版連結（不上傳完整內容）
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 1))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, sys, json, re, urllib.request, urllib.error, ssl
from datetime import datetime

# 手動觸發標記
MANUAL_RUN = os.environ.get("MANUAL_RUN", "") == "1"
RUN_TAG = "[手動觸發] " if MANUAL_RUN else ""

CTX = ssl.create_default_context()

# 讀取 .env
ENV = {}
try:
    with open(os.path.expanduser("~/.env")) as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                ENV[k] = v.strip()
except OSError as e:
    print(f"{RUN_TAG}  [WARN] 無法讀取 ~/.env（{e}），將使用空值")

PAGE_ID = ENV.get("FB_PAGE_ID")
TOKEN   = ENV.get("FB_ACCESS_TOKEN") or ENV.get("FB_PAGE_ACCESS_TOKEN")
TODAY   = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
ARCHIVE = f"/home/HERMES_USER/my_knowledge_vault/global_impact_radar/{TODAY}"
DEEP_HTML = f"{ARCHIVE}/{TODAY}-deep.html"
DEEP_TXT  = f"{ARCHIVE}/{TODAY}-deep.txt"
MAIN_POST = f"{ARCHIVE}/deep_main_post_id.txt"
DEEP_URL = f"https://impact-radar.mingeliu.workers.dev/deep/{TODAY}.html"

def api_post(endpoint, payload, token):
    url = f"https://graph.facebook.com/v20.0/{endpoint}"
    payload["access_token"] = token
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
            return json.loads(r.read().decode())
    except json.JSONDecodeError as e:
        print(f"{RUN_TAG}  [WARN] FB API 回應並非 JSON（{e}）")
        return {}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        print(f"{RUN_TAG}   [WARN] FB HTTP {e.code}：{body[:200]}")
        return {}
    except Exception as e:
        print(f"{RUN_TAG}   [WARN] FB API 未知錯誤（{e}）")
        return {}

print(f"{RUN_TAG}[{datetime.now().strftime('%H:%M:%S')}] 全球衝擊雷達深度版 FB 發文啟動")
print(f"{RUN_TAG}  日期：{TODAY}")

# 檢查深度版報告是否存在
has_deep = os.path.exists(DEEP_HTML) or os.path.exists(DEEP_TXT)
if not has_deep:
    print(f"{RUN_TAG}  [SKIP] 深度版報告不存在：{DEEP_HTML} / {DEEP_TXT}")
    sys.exit(0)

# 檢查今日是否已發過（marker 存在即跳過，防重複）
if os.path.exists(MAIN_POST):
    with open(MAIN_POST) as f:
        stored = f.read().strip()
    if stored:
        parts = stored.rsplit("|", 1)
        existing_id = parts[0]
        post_date = parts[1] if len(parts) > 1 else ""
        if post_date == TODAY and os.environ.get("FORCE_REPOST", "") != "1":
            print(f"{RUN_TAG}  [SKIP-MARKER] 今日已發過深度版 FB（{post_date}）：{existing_id}，跳過（FORCE_REPOST=1 可強制）")
            sys.exit(0)
        elif post_date == TODAY:
            print(f"{RUN_TAG}  [INFO] 今日已發過深度版 FB（{post_date}）：{existing_id}，FORCE_REPOST=1 重新發文")
        else:
            print(f"{RUN_TAG}  [INFO] 昨日 post（{post_date}）已過期，將重新發文")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_push
from site_push import alert_link

# 2026-12-29：上次發文結果不明（有 intent、無 marker）→ 先回查平台，查到就認領、不重發
if os.environ.get("FORCE_REPOST", "") != "1":
    try:
        found, intent = site_push.find_posted(MAIN_POST, PAGE_ID, TOKEN)
    except Exception as e:
        alert_link("deep_fb", f"{TODAY} 深度版主文中止未發：有未完成的發文紀錄，但回查平台失敗（{e}）")
        sys.exit(1)
    if found:
        print(f"{RUN_TAG}  [INTENT] 平台上已有本日深度版主文（{found}），不重發")
        try:
            if not site_push.has_link_comment(found, intent["url"], TOKEN):
                if not api_post(f"{found}/comments", {"message": f"📖 深度版完整報告：\n{intent['url']}"}, TOKEN).get("id"):
                    raise RuntimeError("回應無 ID")
        except Exception as e:
            alert_link("deep_fb", f"{TODAY} 深度版主文 {found} 首則留言補發失敗：{e}")
        try:
            site_push.write_marker(MAIN_POST, f"{found}|{TODAY}")
        except OSError as e:
            alert_link("deep_fb", f"{TODAY} 深度版主文已在平台（{found}）但 marker 仍寫不進：{e}")
            sys.exit(1)
        sys.exit(0)

# 2026-12-29 部署守門：部署沒失敗、且線上深度頁與本次建置內容相同才發主文；否則中止、告警（不寫 marker）
if os.path.exists(site_push.deploy_flag(ARCHIVE, "deep")):
    alert_link("deep_fb", f"{TODAY} 深度版主文中止未發：本次部署失敗（見 {site_push.deploy_flag(ARCHIVE, 'deep')}）")
    sys.exit(1)
page_file = os.path.join(os.path.dirname(ARCHIVE), "site", "deep", f"{TODAY}.html")
if not site_push.page_current(DEEP_URL, page_file, waits=(10, 20, 30, 60, 60, 60)):
    alert_link("deep_fb", f"{TODAY} 深度版主文中止未發：{DEEP_URL} 未回 200 或內容不是本次建置版本（部署失敗或未完成）")
    sys.exit(1)

# === Step 1: 主文（Aa 紫色漸層） ===
date_str = datetime.now().strftime("%Y年%m月%d日")
main_text = f"""{date_str}
【全球衝擊雷達 深度版】
👇 詳細完整內容請看首則留言"""
marker_error = None

print(f"{RUN_TAG}  主文：{len(main_text)} 字")

try:
    site_push.write_intent(MAIN_POST, main_text, DEEP_URL)
except OSError as e:
    alert_link("deep_fb", f"{TODAY} 深度版主文中止未發：發文紀錄寫入失敗（{e}）")
    sys.exit(1)

try:
    resp = api_post(f"{PAGE_ID}/feed", {
        "message": main_text,
        "published": "true",
        "text_format_preset_id": "1777259169190672",  # Aa 紫色漸層背景
    }, TOKEN)
    post_id = resp.get("id", "")
    if not post_id:
        alert_link("deep_fb", f"{TODAY} 深度版主文發佈失敗（回應無 ID）；重跑會先回查平台")
        sys.exit(1)
    print(f"{RUN_TAG}   [OK] 主文發佈：{post_id}")
except Exception as e:
    alert_link("deep_fb", f"{TODAY} 深度版主文發佈例外：{e}；重跑會先回查平台")
    sys.exit(1)
try:
    site_push.write_marker(MAIN_POST, f"{post_id}|{TODAY}")
except OSError as e:   # 2026-12-29：視為失敗並告警（首則留言照發）；intent 保留，重跑回查平台後認領
    marker_error = e
    alert_link("deep_fb", f"{TODAY} 深度版主文已發（{post_id}）但 marker 寫入失敗：{e}；重跑不會重發")

# === Step 2: 首則留言 - 只放深度版連結 ===
comment_text = f"📖 深度版完整報告：\n{DEEP_URL}"
print(f"{RUN_TAG}  首則留言：{len(comment_text)} 字")

try:
    resp2 = api_post(f"{post_id}/comments", {
        "message": comment_text,
    }, TOKEN)
    comment_id = resp2.get("id", "")
    if not comment_id:
        print(f"{RUN_TAG}     [FAIL] 首則留言發佈失敗（無 ID）：{resp2}")
        sys.exit(1)
    print(f"{RUN_TAG}     [OK] 首則留言：{comment_id}")
except Exception as e:
    print(f"{RUN_TAG}     [FAIL] 首則留言：{e}")
    sys.exit(1)

if marker_error:
    sys.exit(1)

print(f"{RUN_TAG}[{datetime.now().strftime('%H:%M:%S')}] 完成！")
print(f"{RUN_TAG}  Post ID: {post_id}")
print(f"{RUN_TAG}  深度版連結：{DEEP_URL}")