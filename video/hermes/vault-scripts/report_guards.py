"""報告守門共用規則（2026-12-10）：標題殘留英文、無來源數字。無外部相依、不呼叫 LLM。"""
import re

# 允許以全小寫出現的技術名詞／單位；其餘全小寫英文字視為翻譯殘留
_OK_LOWER = {"npm", "pnpm", "curl", "git", "sudo", "systemd", "nginx", "jemalloc", "eslint", "vs", "nm", "mm", "km", "ms"}
_L = "A-Za-z\u00C0-\u024F"  # 含重音字母（Alpöge 不可被切成 Alp＋ge）
_WORD = re.compile(rf"(?<![{_L}0-9._\-])[{_L}]{{2,}}(?![{_L}0-9._\-])")


def has_english_residue(title: str) -> bool:
    """中英混雜（如「local 大型語言模型開發是 here?」）。專有名詞含大寫，不受影響。"""
    return any(w.islower() and w not in _OK_LOWER for w in _WORD.findall(title or ""))


_CN = "零一二三四五六七八九十百兩"
_FIGURE = re.compile(
    rf"百分之[{_CN}點\d]+"
    rf"|\d+(?:\.\d+)?\s*[%％]"
    rf"|(?:\d+(?:,\d{{3}})*(?:\.\d+)?|[{_CN}]+)\s*(?:兆|億)\s*(?:美元|美金|日圓|歐元|元)?"
    rf"|\d+(?:\.\d+)?\s*萬\s*(?:美元|美金|元)"
    rf"|[一二三四五六七八九兩]成(?=以上|左右|以下|[，。；、]|$)"
)
_GUARDED = ("FB鉤子：", "摘要：", "核心影響：")

# ── 2026-12-18：數字以「數值」比對（兩成＝20%、10億美元＝$1B），不只比字面 ──────────
_CNV = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_NUMTOK = rf"(?:\d+(?:,\d{{3}})*(?:\.\d+)?|[{_CN}]+(?:點[零一二三四五六七八九]+)?)"
_FIG_PCT_ZH = re.compile(rf"百分之\s*({_NUMTOK})")
_FIG_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:[%％]|percent\b|per cent\b)", re.I)
_FIG_CHENG = re.compile(r"([1-9一二三四五六七八九兩])\s*成(半)?(?![為長交本立就功果效熟員分績型品真人敗不])")
_FIG_USD = re.compile(r"(?:US)?\$\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(trillion|billion|million|tn|bn|[TBM])(?![A-Za-z])", re.I)
_FIG_EN = re.compile(r"(?<![A-Za-z0-9$.])(\d+(?:,\d{3})*(?:\.\d+)?)\s*(trillion|billion|million)\b", re.I)
_FIG_AMT_ZH = re.compile(rf"({_NUMTOK})\s*(兆|億|萬)(?=\s*(?:美元|美金|日圓|歐元|元)|[^萬]|$)")
_SCALE_EN = {"trillion": 1e12, "tn": 1e12, "t": 1e12, "billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "m": 1e6}
_SCALE_ZH = {"兆": 1e12, "億": 1e8, "萬": 1e4}
# 2026-12-28：百分比區間「6–9%」的下限也算來源數字（原本只抽到 9%）
_RANGE_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*[%％]?\s*(?:[–—\-~～]|至|到)\s*(\d+(?:\.\d+)?)\s*[%％]")


def _zh_num(t):
    """阿拉伯數字或中文數字（含十/百、點）→ float；無法解析回傳 None。"""
    t = t.replace(",", "").replace(" ", "")
    try:
        return float(t)
    except ValueError:
        pass
    if "點" in t:
        a, b = t.split("點", 1)
        ai = _zh_num(a) if a else 0
        if ai is None or not b or any(c not in _CNV for c in b):
            return None
        return ai + float("0." + "".join(str(_CNV[c]) for c in b))
    total, cur, seen = 0, 0, False
    for c in t:
        if c in _CNV:
            cur, seen = _CNV[c], True
        elif c == "十":
            total += (cur or 1) * 10
            cur, seen = 0, True
        elif c == "百":
            total += (cur or 1) * 100
            cur, seen = 0, True
        else:
            return None
    return total + cur if seen else None


def extract_figures(text):
    """抽出文字中的百分比／大額金額 → [(原文字面, 種類 'pct'|'amt', 數值)]。"""
    out = []
    for m in _FIG_PCT_ZH.finditer(text):
        v = _zh_num(m.group(1))
        if v is not None:
            out.append((m.group(0), "pct", v))
    for m in _FIG_PCT.finditer(text):
        out.append((m.group(0), "pct", float(m.group(1))))
    for m in _RANGE_PCT.finditer(text):
        out.append((m.group(1) + "%", "pct", float(m.group(1))))
    for m in _FIG_CHENG.finditer(text):
        out.append((m.group(0), "pct", (_CNV[m.group(1)] if m.group(1) in _CNV else int(m.group(1))) * 10 + (5 if m.group(2) else 0)))
    for m in _FIG_USD.finditer(text):
        out.append((m.group(0), "amt", float(m.group(1).replace(",", "")) * _SCALE_EN[m.group(2).lower()]))
    for m in _FIG_EN.finditer(text):
        out.append((m.group(0), "amt", float(m.group(1).replace(",", "")) * _SCALE_EN[m.group(2).lower()]))
    for m in _FIG_AMT_ZH.finditer(text):
        v = _zh_num(m.group(1))
        if v is None:
            continue
        # 萬 只在帶幣別時算金額（「3 萬人」不算）
        if m.group(2) == "萬" and not re.match(r"\s*(?:美元|美金|日圓|歐元|元)", text[m.end():]):
            continue
        out.append((m.group(0), "amt", v * _SCALE_ZH[m.group(2)]))
    return out


def figure_sourced(token, src_squashed, src_vals):
    """token 的字面或數值能在來源中找到。"""
    if re.sub(r"\s", "", token) in src_squashed:
        return True
    return any((k, round(v, 6)) in src_vals for _, k, v in extract_figures(token))


def unsourced_figures(text, source):
    """text 內「來源沒有（字面與數值皆無）」的百分比／金額 → [(字面, 種類, 數值)]。"""
    src = re.sub(r"\s", "", source)
    vals = {(k, round(v, 6)) for _, k, v in extract_figures(source)}
    return [(t, k, v) for t, k, v in extract_figures(text)
            if re.sub(r"\s", "", t) not in src and (k, round(v, 6)) not in vals]


def _rewrite_figure(title, tok, kind, val, source):
    """2026-12-28：標題中來源沒有、又無法一對一替換的數字 → 改寫。
    來源只有一個百分比區間且與原值相近：換成區間；否則拿掉數字（含「近／逾／突破」等修飾）。
    拿掉後語意懸空就拿掉整個子句。回傳新標題；改不出可用標題回 None。"""
    i = title.find(tok)
    if i < 0:
        return None
    head = re.sub(r"(?:近|約|逾|超過|高達|將近|上看|僅|至少|不到|突破|衝破|達)+\s*$", "", title[:i])
    tail = re.sub(r"^(?:\s*(?:美元|美金|日圓|歐元|元))?(?:大關)?(?:以上|左右|以下)?", "", title[i + len(tok):])
    ranges = set(_RANGE_PCT.findall(source))
    if kind == "pct" and len(ranges) == 1:
        lo, hi = next(iter(ranges))
        if float(lo) * 0.7 <= val <= float(hi) * 1.3:
            return f"{head}{lo}%至{hi}%{tail}"
    new = head + tail
    if re.search(r"(?:從|由|至|到|為|占|佔|於|是|的)$", head.rstrip()) or re.search(r"[從由](?:升|降|增|減|飆|攀)", new):
        parts = re.split(r"([\s，,？?：:｜|；;])", title)
        kept = "".join(p for p in parts if tok not in p).strip(" ，,：:｜|；;")
        if len(kept) >= 6:
            new = kept
    new = re.sub(r"\s{2,}", " ", new).strip(" ，,：:｜|；;")
    return new if len(new) >= 6 else None


def fix_title_figures(title, source):
    """標題數字守門（NUMBER-GUARD 擴及標題）。標題中來源沒有的百分比／金額：
    來源同種類只有「一個」數值時，換成來源的寫法（漲兩成 → 漲2%）；否則改寫成來源區間或無數字標題（2026-12-28 起，不再保留錯數字）。
    回傳 (新標題, [已修復說明], [無法修復說明])。"""
    fixed, unresolved = [], []
    src_figs = extract_figures(source)
    for tok, kind, val in unsourced_figures(title, source):
        if tok not in title:   # 前一輪改寫已把它所在子句拿掉
            continue
        cands = {}
        for t, k, v in src_figs:
            if k == kind:
                cands.setdefault(round(v, 6), t)
        if len(cands) == 1:
            new = next(iter(cands.values())).strip()
            title = title.replace(tok, new, 1)
            fixed.append(f"「{tok}」→「{new}」")
        else:
            new_title = _rewrite_figure(title, tok, kind, val, source)
            if new_title:
                fixed.append(f"「{tok}」來源無此數字，標題改寫：{title} → {new_title}")
                title = new_title
            else:
                unresolved.append(f"「{tok}」來源無此數字（來源同類數值 {len(cands)} 種，改寫失敗）")
    return title, fixed, unresolved


# ── 2026-12-18：截斷句檢查（段末、影響時序、受益/受害股說明）──────────────────────────
# 只收「幾乎不可能是完整句結尾」的字；為／對／在／及／向 等常是詞尾（成為、波及、動向），不列入。
_DANGLE = set("，、：；,:;（(「『《的與和並而但或之把被從")
_DE_NOUNS = ("標的", "目的", "真的", "是的", "有的", "別的", "私的", "公的", "的確")  # 以「的」收尾的完整詞
_OPEN_CLOSE = (("（", "）"), ("(", ")"), ("「", "」"), ("『", "』"), ("《", "》"))


def truncation_problems(line):
    """單行是否疑似被截斷 → 問題代碼清單（空＝沒問題）。"""
    s = line.rstrip()
    if not s:
        return []
    probs = []
    if "\ufffd" in s:
        probs.append("亂碼（截在字元中間）")
    if s[-1] in _DANGLE and not (s[-1] == "的" and s.endswith(_DE_NOUNS)):
        probs.append(f"句尾懸空「{s[-1]}」")
    if any(s.count(a) > s.count(b) for a, b in _OPEN_CLOSE):
        probs.append("括號／引號未閉合")
    return probs


def _repair_line(line):
    """盡量修：砍掉亂碼與懸空尾巴，退到最後一個完整子句；救不回來回傳 None。"""
    s = line.rstrip().replace("\ufffd", "")
    for a, b in _OPEN_CLOSE:
        if s.count(a) > s.count(b):
            s = s[:s.rfind(a)]
    s = s.rstrip()
    while s and s[-1] in _DANGLE and not (s[-1] == "的" and s.endswith(_DE_NOUNS)):
        s = s[:-1].rstrip()
    return s or None


_FIELD = re.compile(r"^(FB鉤子：|摘要：|核心影響：|[短中長]（[^）]*）：|[IVX]+\.\s+|• )")


def check_and_repair_truncation(report):
    """檢查事件標題、FB鉤子、摘要、核心影響、影響時序、股票說明的句尾，以及每則事件的時序是否三段齊全。
    可修者（懸空逗號／連接詞／未閉括號／亂碼）退到最後完整子句；修完過短則原樣保留只記錄。
    回傳 (新報告, 紀錄清單)。軟性：永不擲例外、不擋發文。"""
    try:
        notes, out = [], []
        for ln in report.split("\n"):
            m = _FIELD.match(ln)
            probs = truncation_problems(ln) if m else []
            if probs:
                fixed = _repair_line(ln)
                body_len = len(fixed) - len(m.group(0)) if fixed else 0
                if fixed and body_len >= 6:
                    if m.group(1).startswith(("摘要", "核心影響")) and fixed[-1] not in "。！？」）)…":
                        fixed += "。"
                    notes.append(f"已修復（{'、'.join(probs)}）：{ln.strip()[-24:]} → {fixed[-24:]}")
                    out.append(fixed)
                    continue
                notes.append(f"疑似截斷未修（{'、'.join(probs)}）：{ln.strip()[-30:]}")
            out.append(ln)
        text = "\n".join(out)
        for blk in re.split(r"\n(?=[IVX]+\.\s)", text.strip()):
            if "影響時序" in blk:
                have = [k for k in "短中長" if re.search(rf"^{k}（", blk, re.M)]
                if len(have) < 3:
                    head = blk.strip().split("\n", 1)[0][:30]
                    notes.append(f"影響時序不完整（僅有 {''.join(have) or '無'}）：{head}")
        return text, notes
    except Exception as e:  # 軟性檢查不得影響發文
        return report, [f"截斷檢查執行失敗：{e}"]


def strip_unsourced_figures(report: str, source: str):
    """移除 FB鉤子／摘要／核心影響 中、含「來源新聞沒有的百分比或金額」的子句。
    回傳 (新報告, 被移除子句清單)。整行都要被移除時保留原行（不製造空區段）。"""
    squash = lambda s: re.sub(r"\s", "", s)
    src = squash(source)
    src_vals = {(k, round(v, 6)) for _, k, v in extract_figures(source)}
    removed, out = [], []
    for line in report.split("\n"):
        key = next((k for k in _GUARDED if line.startswith(k)), None)
        if not key:
            out.append(line)
            continue
        parts = re.split(r"([，；。])", line[len(key):])
        kept, dropped = [], []
        for i in range(0, len(parts), 2):
            clause, sep = parts[i], parts[i + 1] if i + 1 < len(parts) else ""
            if any(not figure_sourced(m, src, src_vals) for m in _FIGURE.findall(clause)):
                dropped.append(clause.strip())
                if sep == "。" and kept:
                    kept[-1][1] = "。"
            elif clause or sep:
                kept.append([clause, sep])
        body = "".join(c + s for c, s in kept).strip()
        if dropped and body:
            removed += dropped
            if body[-1] in "，；":
                body = body[:-1] + "。"
            out.append(key + body)
        else:
            out.append(line)
    return "\n".join(out), removed


# ── 2026-12-31：未證實提議／傳聞守門（來源寫「有人提議」，生成稿不得寫成已定案）──────────
# (來源出現即觸發, 生成行已帶任一字樣視為保留不確定性, 行首標記, 句首說明)；依序取第一類
_UNVERIFIED = (
    (re.compile(r"有人(?:提議|建議|主張|喊)|提議|呼籲|倡議|建議(?=北京|政府|當局|中國|美國)"),
     re.compile(r"提議|建議|呼籲|倡議|喊|未證實|未定案"), "【未證實提議】", "屬提議未證實採納："),
    (re.compile(r"傳出|據傳|傳聞|盛傳|傳將|(?:^|[\s：:！!？?])傳(?![導輸統產承真媒達奇])", re.M),
     re.compile(r"傳|未證實|未定案|可能|恐"), "【未證實傳聞】", "屬傳聞未證實："),
    (re.compile(r"研議|考慮|擬(?![定訂真似人])"),
     re.compile(r"研議|考慮|擬|可能|恐|未證實|未定案"), "【尚未定案】", "尚未定案："),
)


def mark_unverified(report, source):
    """單一事件報告 → (新報告, 紀錄)。source＝該事件的來源區塊（標題／摘要）。
    只補不確定標記、不改事實；標題、FB鉤子、摘要、核心影響各自檢查。永不擲例外。"""
    try:
        rule = next((r for r in _UNVERIFIED if r[0].search(source or "")), None)
        if not rule:
            return report, []
        _, kept, tag, lead = rule
        lines, notes, titled = report.split("\n"), [], False
        for i, ln in enumerate(lines):
            key = next((k for k in _GUARDED if ln.startswith(k)), None)
            if key is None:
                if titled or not ln.strip() or re.match(r"(受益股|受害股|影響時序)：", ln):
                    continue
                titled, key = True, re.match(r"(?:[IVX]+\.\s+)?", ln).group(0)
            body = ln[len(key):]
            if tag == "【未證實提議】":
                body = re.sub(r"(陸|中國|中方|北京)擬", r"\1有人提議", body)
                body = re.sub(r"遭(陸|中國|中方|北京)鎖定", r"遭\1評論點名", body)
            if not body.strip() or kept.search(body):
                new = key + body
            else:
                new = key + (lead if key.startswith(("摘要", "核心影響")) else tag) + body
            if new != ln:
                notes.append(f"{tag} {new[:60]}")
                lines[i] = new
        return "\n".join(lines), notes
    except Exception as e:
        return report, [f"未證實守門執行失敗：{e}"]
