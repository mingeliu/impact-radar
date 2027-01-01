#!/usr/bin/env python3
"""
新趨勢深度分析 — Facebook 發佈腳本
每天 12:30 執行，讀取 03:00 完成的分析結果，發佈至 Facebook
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import os, json, glob, sys, subprocess, re

ARCHIVE_BASE = os.path.expanduser("~/my_knowledge_vault/new_trend_analysis")
TODAY = os.path.basename(os.path.expanduser("~"))  # 會被覆蓋

def find_latest_analysis():
    """找今天或最近的分析檔"""
    today_str = __import__('datetime').datetime.now().strftime("%Y-%m-%d")
    # 找今天目錄
    today_dir = os.path.join(ARCHIVE_BASE, today_str)
    if os.path.isdir(today_dir):
        files = glob.glob(os.path.join(today_dir, "01_raw_*.txt"))
        if files:
            return max(files, key=os.path.getmtime)
    # 找不到就找最新的
    all_dirs = sorted(glob.glob(os.path.join(ARCHIVE_BASE, "*/")), reverse=True)
    for d in all_dirs:
        files = glob.glob(os.path.join(d, "01_raw_*.txt"))
        if files:
            return max(files, key=os.path.getmtime)
    return None

def wrap_chinese_text(text, width=28):
    """
    將中文長段落自動斷行，每行大約 width 個字元。
    遇到已有換行、空白、句號（。！？）或破折號（——）時優先切開。
    """
    import re
    lines = text.split("\n")
    result_lines = []
    for line in lines:
        line = line.rstrip()
        if not line:
            result_lines.append("")
            continue
        # 若行已夠短，直接保留
        if len(line) <= width:
            result_lines.append(line)
            continue
        chunks = []
        i = 0
        while i < len(line):
            if len(line) - i <= width:
                chunks.append(line[i:])
                break
            # 在 width 位置附近找最好的斷點
            best = i + width
            # 優先：句末標點
            for punct in ["。", "！", "？", "——", "；"]:
                pos = line.rfind(punct, i, best + 1)
                if pos > i:
                    best = pos + 1
                    break
            # 次優：空格（避免把英文單字拆開）
            if best == i + width:
                pos = line.rfind(" ", i, best)
                if pos > i:
                    best = pos + 1
            # 再次：逗號、頓號
            if best == i + width:
                for punct in ["，", "、", "：「", "：「"]:
                    pos = line.rfind(punct, i, best + 1)
                    if pos > i:
                        best = pos + 1
                        break
            chunks.append(line[i:best])
            i = best
        result_lines.extend(chunks)
    return "\n".join(result_lines)

def extract_sections(content):
    """把四個維度的內容切開
    
    Accepts BOTH the loose bolded-header format O2 actually emits
    (``**[I]. title**``, with 0..2 leading ``*`` and ``.`` or whitespace after ``]``)
    and the legacy ``維度一：`` form. The earlier anchored pattern
    ``^(\\[I\\]\\.)`` silently dropped 3 of 4 dimensions when O2 ships
    bolded headers — see autonomous-automation-patterns §6 'extract_sections()
    Regex Too Strict'. Python `re` does NOT support POSIX ``[:space:]`` inside
    character classes (it is literal letters), so we use ``\\s`` instead.
    """
    sections = {}
    markers = [
        ("根因剖析", r"^\*{0,2}\[I\][.\s]"),
        ("多維度探討", r"^\*{0,2}\[II\][.\s]"),
        ("對立面挑戰", r"^\*{0,2}\[III\][.\s]"),
        ("演進目標", r"^\*{0,2}\[IV\][.\s]"),
    ]
    
    lines = content.split("\n")
    current = None
    current_lines = []
    
    for line in lines:
        matched = False
        for name, pattern in markers:
            if re.match(pattern, line.strip()):
                if current and current_lines:
                    sections[current] = "\n".join(current_lines)
                current = name
                current_lines = []
                matched = True
                break
        
        if not matched and current is not None:
            current_lines.append(line)
    if current and current_lines:
        sections[current] = "\n".join(current_lines)
        
    # 如果根因剖析仍然是空的（代表第一段是導言，沒有明確header），
    if "根因剖析" not in sections or not sections["根因剖析"].strip():
        first_divider_idx = None
        for idx, line in enumerate(lines):
            if re.match(r"^---+$", line.strip()):
                first_divider_idx = idx
                break
        if first_divider_idx is not None and first_divider_idx > 0:
            sections["根因剖析"] = "\n".join(lines[:first_divider_idx])
            
    return sections

def post_fb_main(token, page_id, text, preset="1777259169190672"):
    """發佈主貼文（紫色漸層 Aa 模式）"""
    import urllib.request, json, ssl
    url = f"https://graph.facebook.com/v21.0/{page_id}/feed"
    data = json.dumps({
        "message": text,
        "text_format_preset_id": preset
    }).encode()
    req = urllib.request.Request(url, data=data,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST")
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        return json.loads(r.read().decode())

def post_fb_comment(token, post_id, text, parent_id=None):
    """發佈留言（支援回覆串）。若 parent_id 為 None，發為頂層留言；否則回覆到指定 comment。"""
    import urllib.request, json, ssl
    url = f"https://graph.facebook.com/v21.0/{post_id}/comments"
    payload = {"message": text}
    if parent_id:
        payload["parent_id"] = parent_id
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST")
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        return json.loads(r.read().decode())


def delete_fb_comments(token, post_id):
    """刪除指定貼文的所有留言（避免重複累積）。"""
    import urllib.request, json, ssl, time
    ctx = ssl.create_default_context()

    def get_comment_ids():
        url = (f"https://graph.facebook.com/v21.0/{post_id}/comments"
               "?fields=id&limit=100&pretty=false")
        req = urllib.request.Request(url,
            headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            data = json.loads(r.read().decode())
        return [c["id"] for c in data.get("data", [])]

    deleted = 0
    for cid in get_comment_ids():
        del_url = f"https://graph.facebook.com/v21.0/{cid}"
        del_req = urllib.request.Request(del_url, data=b"{}",
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json"},
            method="DELETE")
        try:
            with urllib.request.urlopen(del_req, timeout=10, context=ctx) as r:
                r.read()
            deleted += 1
            time.sleep(0.3)
        except Exception:
            pass
    print(f"  已刪除 {deleted} 則舊留言")

def fix_text(t):
    """清理文字：移除 Markdown 格式，確保純文字"""
    # 移除控制字元
    t = t.replace("\x00", "")
    # 移除附錄段落（FB 不需要）
    lines = t.split('\n')
    clean_lines = []
    skip_mode = False
    for line in lines:
        stripped = line.strip()
        # 偵測附錄開頭，全段跳過直到下一個維度標題
        if re.match(r'^附(屬|錄|加)[：:：]', stripped) or stripped.startswith('附錄：') or stripped.startswith('附：'):
            skip_mode = True
            continue
        # 遇到維度標題就停止 skip
        if any(p in stripped for p in ['維度一','維度二','維度三','維度四','I.','II.','III.','IV.']):
            skip_mode = False
        if not skip_mode:
            clean_lines.append(line)
    t = '\n'.join(clean_lines)
    t = re.sub(r'^#{1,6}\s+', '', t, flags=re.MULTILINE)
    # **bold** / __bold__ → bold
    t = re.sub(r'\*\*(.+?)\*\*', r'\1', t)
    t = re.sub(r'__(.+?)__', r'\1', t)
    # *italic* / _italic_ → italic
    t = re.sub(r'\*(.+?)\*', r'\1', t)
    t = re.sub(r'_(.+?)_', r'\1', t)
    # ~~strikethrough~~ → 移除
    t = re.sub(r'~~(.+?)~~', r'\1', t)
    # `code` → 移除反引號
    t = re.sub(r'`(.+?)`', r'\1', t)
    # 移除整個表格（FB 不支援表格呈現）
    lines = t.split('\n')
    clean_lines = []
    in_table = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('|') and stripped.endswith('|'):
            # 整個表格行都跳過
            in_table = True
            continue
        else:
            in_table = False
            clean_lines.append(line)
    t = '\n'.join(clean_lines)
    # 移除多餘空白行（留最多連續2行）
    lines = t.split("\n")
    cleaned = []
    blank_count = 0
    for l in lines:
        l = l.rstrip()
        if l == "":
            blank_count += 1
            if blank_count <= 2:
                cleaned.append(l)
        else:
            blank_count = 0
            cleaned.append(l)
    return "\n".join(cleaned).strip()

def chunk_text(t, max_chars=2000):
    """
    將長文拆成小於 2000 字的片段（FB 留言上限）。
    安全防線：如果任何 chunk 超過 1500 字，強制對半拆分。
    """
    # 安全防線：任何 chunk 超過 1500 字就拆分（不論原始長度）
    # 適用於：段落 join 後仍在 1500-2000 區間的情況（如 sec_content 1970字）
    safe_chunks = []
    if len(t) < max_chars:
        chunks = [t] if len(t) <= 1500 else []
        if len(t) > 1500:
            # 手動觸發 safety split
            mid = len(t) // 2
            for split_pos in [t.rfind('\n\n', 0, mid), t.rfind('。', 0, mid), mid]:
                if split_pos > 100:
                    safe_chunks.append(t[:split_pos])
                    rest = t[split_pos:].lstrip()
                    if len(rest) > 0:
                        safe_chunks.append(rest)
                    break
            return safe_chunks if safe_chunks else [t]
        chunks = [t]
    chunks = []
    paragraphs = t.split("\n\n")
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= max_chars:
            current += ("\n\n" if current else "") + para
        else:
            if current:
                chunks.append(current)
            current = para
    if current:
        chunks.append(current)

    # 安全防線：超過 1500 字的 chunk 強制對半拆
    safe_chunks = []
    for chunk in chunks:
        if len(chunk) > 1500:
            mid = len(chunk) // 2
            # 盡量在句號/換行處切
            for split_pos in [chunk.rfind('\n\n', 0, mid), chunk.rfind('。', 0, mid), mid]:
                if split_pos > 100:
                    safe_chunks.append(chunk[:split_pos])
                    rest = chunk[split_pos:].lstrip()
                    if len(rest) > 0:
                        safe_chunks.append(rest)
                    break
        else:
            safe_chunks.append(chunk)
    return safe_chunks


SITE_BASE = "https://impact-radar.mingeliu.workers.dev"


def publish_trend_page(analysis_file, today):
    """建置並推送新趨勢網頁，輪詢到線上可開才回傳網址；任何失敗回傳 (None, None) 讓呼叫端退回舊的留言流程。"""
    try:
        sys.path.insert(0, "/home/HERMES_USER/my_knowledge_vault/scripts")
        import trend_page
        t = trend_page.parse_trend(analysis_file)
        if not t:
            print("  [WEB] 網頁門檻未過，退回舊流程")
            return None, None
        from build_static_site import build_static_site
        site_dir = str(build_static_site())
        if not os.path.exists(os.path.join(site_dir, "trend", f"{today}.html")):
            print("  [WEB] 建置後找不到 trend 頁，退回舊流程")
            return None, None
        st = subprocess.run(["git", "status", "--porcelain"], cwd=site_dir, capture_output=True, text=True)
        if st.stdout.strip():
            subprocess.run(["git", "add", "."], cwd=site_dir, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", f"build: static site {today} (new trend)"],
                           cwd=site_dir, check=True, capture_output=True)
        # 無變更也推：上次推送失敗留下的 commit 要在重跑時補推
        br = subprocess.run(["git", "branch", "--show-current"], cwd=site_dir, capture_output=True, text=True).stdout.strip()
        # 2026-12-22：不再 push -f（見 site_push.py）
        import site_push
        _ok, _m = site_push.safe_push(site_dir, br, "new_trend")
        if not _ok: print(f"  [WEB] 推送中止：{_m}"); return None, None
        print(f"  [WEB] 已推送 ({br})")
        url = f"{SITE_BASE}/trend/{today}"
        # 2026-12-29：線上內容與本次建置相同才算上線（舊同日頁 200 不算）；最多等約 4 分鐘
        if site_push.page_current(url, os.path.join(site_dir, "trend", f"{today}.html"), waits=(10,) * 23):
            print(f"  [WEB] 線上可開：{url}")
            return url, t
        print("  [WEB] 等不到線上頁面，退回舊流程")
    except Exception as e:
        print(f"  [WEB] 失敗（{type(e).__name__}: {e}），退回舊流程")
    return None, None


def build_summary_caption(t, url):
    import trend_page
    pts = trend_page.summary_points(t, 60)
    lines = [f"🔭 新趨勢｜{t['topic'][:60]}", ""]
    lines += [f"• {txt}" for txt in pts]
    lines += ["", f"👉 完整分析：{url}"]
    return "\n".join(lines)


def gate(analysis_file, body):
    """禁用框架字眼守門（與影片同一套）：網頁與 FB 要用的文字有命中就告警、整篇不發。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import trend_page
    t = trend_page.parse_trend(analysis_file)
    h = trend_page.frame_hits(t) if t else []
    h += trend_page.frame_words.hits(body, build_summary_caption(t, "") if t else "")
    if not h:
        return
    msg = f"新趨勢未發佈：含禁用框架字眼 {'、'.join(dict.fromkeys(h))}（{os.path.basename(analysis_file)}）"
    print("  [守門] " + msg)
    try:
        sys.path.insert(0, os.path.expanduser("~/.hermes/scripts"))
        import fb_token_tool as tk
        tk.tg(tk.load_env(), msg)
    except Exception as e:
        print(f"  告警送出失敗（{type(e).__name__}: {e}）")
    sys.exit(1)


def main():
    import ssl
    from datetime import datetime

    today = datetime.now().strftime("%Y-%m-%d")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 新趨勢發佈啟動 ({today})")

    # 讀取 .env
    env = {}
    for line in open(os.path.expanduser("~/.env")):
        if "=" in line:
            k, v = line.strip().split("=", 1)
            env[k] = v
    FB_TOKEN = env.get("FB_PAGE_ACCESS_TOKEN", "")
    FB_PAGE = env.get("FB_PAGE_ID", "1056878887509833")

    # 找分析檔
    analysis_file = find_latest_analysis()
    if not analysis_file:
        print("  找不到分析檔案")
        sys.exit(1)

    # 防止重複發佈舊分析（2026-08-01 修正）：
    # 當今天目錄沒有新 01_raw 時，find_latest_analysis 會 fallback
    # 到最近一期的舊 raw 檔。直接發佈會產生與「本期深度分析」橫幅不符的重
    # 複貼文。校驗：raw 檔的所在目錄日期必須等於今天，否則 SKIP。
    file_dir = os.path.basename(os.path.dirname(analysis_file))
    if file_dir != today:
        print(f"  SKIP: 今日 ({today}) 無新分析檔，最近 raw 為 {file_dir}，避免重複發佈舊文。")
        sys.exit(0)

    print(f"  讀取：{analysis_file}")

    content = open(analysis_file, encoding="utf-8").read()

    # ── Gate 1: 檔案大小門檻（自律自動化模式 §6） ────────────────────────
    # 預期真實 O2 分析 ≥ 7000 bytes；fallback 模板通常 < 3000 bytes
    file_size = os.path.getsize(analysis_file)
    if file_size < 7000:
        print(f"  SKIP: 檔案過小 ({file_size} bytes < 7000)，疑似 fallback 內容，拒絕發佈")
        sys.exit(0)

    # ── Gate 2: 偵測 fallback 標記 ──────────────────────────────────────
    if "O2 無回應" in content or "由系統直接撰寫" in content:
        print(f"  SKIP: 偵測到 fallback 標記 (O2 無回應/系統直接撰寫)，拒絕發佈")
        sys.exit(0)

    # ── Gate 3: 四維度標記完整性（放鬆正則，支援 ** [I]. 格式） ─────────────
    markers = len(re.findall(r'^\*{0,2}\[(I|II|III|IV)\][.\s]', content, re.M))
    if markers < 4:
        print(f"  SKIP: 維度標記不足 ({markers}/4)，疑似分析被截斷，拒絕發佈")
        sys.exit(0)

    print(f"  通過驗證：size={file_size} bytes, markers={markers}/4, 無 fallback 標記")

    # 讀取 front-matter（標題、來源）
    lines = content.split("\n")
    topic_name = ""
    topic_source = ""
    topic_url = ""
    body_start = 0
    for i, line in enumerate(lines):
        if line.startswith("# 主題："):
            topic_name = line.replace("# 主題：", "").strip()
        elif line.startswith("# 來源："):
            topic_source = line.replace("# 來源：", "").strip()
        elif line.startswith("# URL："):
            topic_url = line.replace("# URL：", "").strip()
        elif line.startswith("# 分析時間"):
            body_start = i + 1
            break

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import trend_page
    body = trend_page.strip_frames("\n".join(lines[body_start:])).strip()   # 退回舊留言流程時用的內文
    gate(analysis_file, body + "\n" + topic_name)

    print(f"  主題：{topic_name}")
    print(f"  總字數：{len(body)}")

    # 產生視覺圖（1200x630 暗色主圖）
    img_path = None
    try:
        import requests
        # 找出分析檔所在的目錄，作為圖片輸出路徑
        img_dir = os.path.dirname(analysis_file)
        img_path = os.path.join(img_dir, "fb_main.png")
        gen_script = "/home/HERMES_USER/my_knowledge_vault/scripts/fb_image_generator.py"
        # 主題過長就先截斷
        display_topic = topic_name[:50] if topic_name else "最新AI趨勢"
        cmd = ["python3", gen_script, "trend_v4", img_path, analysis_file]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and os.path.exists(img_path):
            print(f"  圖片生成成功：{img_path}")
        else:
            print(f"  圖片生成失敗：{res.stderr or res.stdout}")
            img_path = None
    except Exception as e:
        print(f"  圖片生成例外：{e}")
        img_path = None

    # ── 新流程：網頁上線後，FB 只發摘要＋連結；任何失敗都退回下方舊留言流程 ──
    web_url, web_t = publish_trend_page(analysis_file, today)
    if web_url:
        try:
            caption = build_summary_caption(web_t, web_url)
            if img_path and os.path.exists(img_path):
                import requests
                with open(img_path, "rb") as f:
                    resp = requests.post(f"https://graph.facebook.com/v20.0/{FB_PAGE}/photos",
                                         data={"caption": caption, "published": "true"},
                                         files={"source": ("fb_main.png", f, "image/png")},
                                         params={"access_token": FB_TOKEN}, timeout=30)
                result = resp.json()
            else:
                result = post_fb_main(FB_TOKEN, FB_PAGE, caption)
            pid = result.get("id", "")
            if pid:
                print(f"\n完成（摘要＋連結）！URL: https://www.facebook.com/{FB_PAGE}/posts/{pid}")
                return
            print(f"  摘要貼文無 ID 回應：{result}，退回舊流程")
        except Exception as e:
            print(f"  摘要貼文失敗（{e}），退回舊流程")

    # 切分章節
    sections = extract_sections(body)
    section_names = ["根因剖析", "多維度探討", "對立面挑戰", "演進目標"]

    # ── Step 1: 發主貼文（觸發紫色漸層） ─────────────────────────────
    # 動態生成 Hook：從四維度內容提取關鍵洞察，≤ 75 字
    def build_dynamic_trend_hook(topic, sections_dict):
        """從四維度分析內容提取核心關鍵字，組合成誘導點擊的 hook"""
        # 收集四個維度的前 50 字作為關鍵素材
        key_phrases = []
        for sec_name in ["根因剖析", "多維度探討", "對立面挑戰", "演進目標"]:
            if sec_name in sections_dict and sections_dict[sec_name].strip():
                content = sections_dict[sec_name].strip()
                # 取第一句或前 30 字
                first_sentence = content.split('。')[0]
                if len(first_sentence) > 30:
                    first_sentence = first_sentence[:30]
                # 移除 markdown 符號
                import re
                first_sentence = re.sub(r'[*_`#\[\]]', '', first_sentence)
                key_phrases.append(first_sentence)

        if not key_phrases:
            # fallback：用 topic_name
            return f"最新 AI 趨勢深度報告：{topic[:45]}"

        # 組合 hook：取前 2-3 個關鍵短語 + 固定收尾
        if len(key_phrases) >= 3:
            hook = f"{key_phrases[0]}；{key_phrases[1]}；{key_phrases[2]}…深度解析在文內"
        elif len(key_phrases) == 2:
            hook = f"{key_phrases[0]}；{key_phrases[1]}…完整分析見留言"
        else:
            hook = f"{key_phrases[0]}…深度報告見留言"

        # 確保不超過 75 字
        if len(hook) > 75:
            hook = hook[:72] + "…"
        return hook

    hook = build_dynamic_trend_hook(topic_name, sections)

    # 主文最後一行固定文字
    hook = f"{hook}\n\n👇 詳見底下留言"

    print(f"\n  [1/4] 發佈主貼文...")
    try:
        if img_path and os.path.exists(img_path):
            # 發圖片貼文（使用 /photos endpoint）
            with open(img_path, "rb") as f:
                files = {"source": ("fb_main.png", f, "image/png")}
                data = {"caption": hook, "published": "true"}
                resp = requests.post(
                    f"https://graph.facebook.com/v20.0/{FB_PAGE}/photos",
                    data=data, files=files,
                    params={"access_token": FB_TOKEN}, timeout=30
                )
            result = resp.json()
            print(f"  主貼文（圖片）發佈：{result.get('id', '')}")
        else:
            result = post_fb_main(FB_TOKEN, FB_PAGE, hook)
            print(f"  主貼文（文字）發佈：{result.get('id', '')}")
        post_id = result.get("id", "")
        if not post_id:
            print(f"  主貼文無 ID 回應：{result}")
            sys.exit(1)
        print(f"  主貼文發佈成功：{post_id}")
    except Exception as e:
        print(f"  主貼文發佈失敗: {e}")
        sys.exit(1)

    # 等待一下避免 rate limit
    import time; time.sleep(2)

    # ── Step 2: 第一則留言：摘要 ──────────────────────────────────────
    print(f"  [2/4] 發佈摘要留言...")
    summary = f"主題：{topic_name}\n"
    if topic_url:
        summary += f"連結：{topic_url}\n"
    summary += f"\n完整分析如下："
    try:
        post_fb_comment(FB_TOKEN, post_id, summary[:2000])
        print(f"  摘要留言成功")
    except Exception as e:
        print(f"  摘要留言失敗: {e}")

    time.sleep(1.5)

    # ── Step 3: 清理 + 四維度留言（使用回覆串確保順序） ─────────────────
    print(f"  [3/4] 清理並發佈四維度留言...")
    delete_fb_comments(FB_TOKEN, post_id)
    time.sleep(1)

    for idx, sec_name in enumerate(section_names, 1):
        if sec_name in sections:
            raw_content = sections[sec_name]
            if not raw_content or len(raw_content.strip()) < 50:
                print(f"  {sec_name} 無內容，跳過")
                continue

            # 每個 section 分別 fix_text（避免表格被過度移除）
            sec_content = fix_text(raw_content)
            if not sec_content or len(sec_content.strip()) < 50:
                print(f"  {sec_name} fix_text 後無內容，跳過")
                continue

            # wrap_chinese_text 後，每 3 行用 \n\n 分段（讓 chunk_text 有段落邊界可拆）
            sec_content = wrap_chinese_text(sec_content, width=28)
            lines_wrapped = sec_content.split("\n")
            grouped = []
            for i in range(0, len(lines_wrapped), 3):
                chunk = "\n".join(l for l in lines_wrapped[i:i+3] if l)
                if chunk:
                    grouped.append(chunk)
            # 每段最大約 3 * 28 = 84 字，再由 chunk_text 按 max_chars=2000 決定是否拆分
            sec_content = "\n\n".join(grouped)

            # 拆成小於 2000 字段落
            chunks = chunk_text(sec_content)
            parent_id = None  # 本維度的第一則當母留言，續文回覆到此
            for c_idx, chunk in enumerate(chunks, 1):
                label = trend_page.subhead(sec_name) if c_idx == 1 else ""
                comment = f"{label}\n\n{chunk}" if label else chunk
                try:
                    result = post_fb_comment(FB_TOKEN, post_id, comment,
                                             parent_id=parent_id)
                    comment_id = result.get("id", "")
                    # 記錄本維度第一則的 comment_id，供後續續文回覆用
                    if c_idx == 1 and comment_id:
                        parent_id = comment_id
                    print(f"    {sec_name} ({c_idx}/{len(chunks)}) 成功 ({len(chunk)} 字)"
                          + (f" → 回覆串: {comment_id}" if parent_id and c_idx > 1 else ""))
                except Exception as e:
                    print(f"    {sec_name} ({c_idx}/{len(chunks)}) 失敗: {e}")
                time.sleep(1.5)
        else:
            print(f"  {sec_name} 找不到內容")

    print(f"\n完成！URL: https://www.facebook.com/{FB_PAGE}/posts/{post_id}")

if __name__ == "__main__":
    main()