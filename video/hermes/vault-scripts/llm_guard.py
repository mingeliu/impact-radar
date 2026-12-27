#!/usr/bin/env python3
"""llm_guard — 全球衝擊雷達共用的 LLM 呼叫守門（2026-12-09）

目的：降低 NIM 限流／逾時機率，並讓各排程腳本共用同一套行為。
  1. serialize()      ：跨行程檔案鎖，LLM 呼叫串行化 + 兩次呼叫最小間隔（預設 4s）。
  2. backoff_delay()  ：指數退避 + full jitter，尊重 Retry-After（上限 180s）。
  3. http_class()     ：HTTP 錯誤分類：429/408/5xx 可重試；400/401/403/404/422 永久錯誤（不浪費重試）。
  4. breaker_*        ：跨行程熔斷器，連續 3 次失敗開路 300s，期間直接略過該端點改走 fallback。
  5. probe_cache_*    ：健康探針結果快取（成功 300s／失敗 120s），避免每個事件都重打探針。
  6. chat()           ：完整的串流呼叫（主模型 → fallback 模型），給沒有自己 LLM 呼叫層的腳本使用。
本模組不讀取、不輸出任何 token 內容；token 只從環境變數取得並放進請求標頭。
"""
import contextlib
import hashlib
import json
import os
import random
import ssl
import time
import urllib.error
import urllib.request

try:
    import fcntl
except ImportError:  # 非 POSIX：退化為不加鎖
    fcntl = None

STATE_DIR = os.environ.get("LLM_GUARD_DIR", "/tmp/hermes_llm_guard")
LOCK_FILE = os.path.join(STATE_DIR, "llm.lock")
GAP_FILE = os.path.join(STATE_DIR, "last_call")
BREAKER_FILE = os.path.join(STATE_DIR, "breaker.json")
PROBE_FILE = os.path.join(STATE_DIR, "probe.json")

MIN_GAP = float(os.environ.get("LLM_GUARD_MIN_GAP", "4"))          # 兩次請求最小間隔（秒）
LOCK_WAIT = float(os.environ.get("LLM_GUARD_LOCK_WAIT", "1500"))   # 等鎖上限；逾時就放行，絕不讓排程永遠卡住
BREAKER_FAILS = int(os.environ.get("LLM_GUARD_BREAKER_FAILS", "3"))
BREAKER_OPEN_SEC = int(os.environ.get("LLM_GUARD_BREAKER_OPEN", "300"))
PERMANENT = {400, 401, 403, 404, 422}
FALLBACK_MAX_TOKENS = int(os.environ.get("LLM_GUARD_FALLBACK_MAX_TOKENS", "8000"))  # Flash 類小模型輸出上限較低

_CTX = ssl.create_default_context()


def _log(msg):
    print(f"[llm_guard] {msg}", flush=True)


def _ensure_dir():
    try:
        os.makedirs(STATE_DIR, mode=0o777, exist_ok=True)
        os.chmod(STATE_DIR, 0o777)
    except OSError:
        pass


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _write_json(path, data):
    try:
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except OSError:
        pass


@contextlib.contextmanager
def serialize(label="llm"):
    """串行化：取得跨行程鎖後才呼叫；進入前補足與上一次請求的最小間隔。"""
    _ensure_dir()
    fd = None
    locked = False
    if fcntl is not None:
        try:
            fd = os.open(LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o666)
            t0 = time.time()
            warned = False
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except OSError:
                    if time.time() - t0 > LOCK_WAIT:
                        _log(f"{label}：等鎖超過 {int(LOCK_WAIT)}s，放行（不阻塞排程）")
                        break
                    if not warned:
                        _log(f"{label}：另一個 LLM 任務進行中，排隊等待")
                        warned = True
                    time.sleep(2)
        except OSError:
            fd = None
    try:
        try:
            last = os.path.getmtime(GAP_FILE)
            gap = MIN_GAP - (time.time() - last)
            if gap > 0:
                time.sleep(gap)
        except OSError:
            pass
        yield
    finally:
        try:
            with open(GAP_FILE, "w") as f:
                f.write(str(time.time()))
        except OSError:
            pass
        if fd is not None:
            try:
                if locked:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
            except OSError:
                pass


def backoff_delay(attempt, retry_after=None, base=10.0, cap=120.0):
    """指數退避 + full jitter：落在 [d/2, d]，d = min(cap, base*2^attempt)；有 Retry-After 則取較大者（上限 180）。"""
    d = min(cap, base * (2 ** attempt))
    wait = random.uniform(d / 2.0, d)
    if retry_after:
        wait = max(wait, min(float(retry_after), 180.0))
    return wait


def retry_after_of(err):
    try:
        v = err.headers.get("Retry-After")
        return float(v) if v else None
    except Exception:
        return None


def http_class(code):
    """'retry'：限流／暫時性；'permanent'：重試沒有意義；'other'。"""
    if code in PERMANENT:
        return "permanent"
    if code in (408, 425, 429) or 500 <= code < 600:
        return "retry"
    return "other"


def _bkey(url, model):
    return hashlib.sha1(f"{url}|{model}".encode()).hexdigest()[:10]


def breaker_open(url, model):
    st = _read_json(BREAKER_FILE).get(_bkey(url, model), {})
    return float(st.get("open_until", 0)) > time.time()


def breaker_record(url, model, ok):
    _ensure_dir()
    data = _read_json(BREAKER_FILE)
    k = _bkey(url, model)
    st = data.get(k, {"fails": 0, "open_until": 0})
    if ok:
        st = {"fails": 0, "open_until": 0}
    else:
        st["fails"] = int(st.get("fails", 0)) + 1
        if st["fails"] >= BREAKER_FAILS:
            st["open_until"] = time.time() + BREAKER_OPEN_SEC
            st["fails"] = 0
            _log(f"熔斷器開路 {BREAKER_OPEN_SEC}s：{model}")
    data[k] = st
    _write_json(BREAKER_FILE, data)


def probe_cache_get(url):
    st = _read_json(PROBE_FILE).get(_bkey(url, "probe"))
    if st and float(st.get("until", 0)) > time.time():
        return bool(st.get("ok"))
    return None


def probe_cache_set(url, ok):
    _ensure_dir()
    data = _read_json(PROBE_FILE)
    data[_bkey(url, "probe")] = {"ok": bool(ok), "until": time.time() + (300 if ok else 120)}
    _write_json(PROBE_FILE, data)


def chain_from_env():
    """主模型 + fallback：[(label, url, model, token), ...]。token 只存在記憶體。"""
    url = os.environ.get("HERMES_LLM_URL", "").strip()
    token = os.environ.get("HERMES_LLM_TOKEN", "").strip()
    model = os.environ.get("HERMES_LLM_MODEL", "").strip()
    chain = []
    if url and model:
        chain.append(("主模型", url, model, token))
    fm = os.environ.get("HERMES_LLM_FALLBACK_MODEL", "").strip()
    if fm:
        furl = os.environ.get("HERMES_LLM_FALLBACK_URL", "").strip() or url
        ftok = os.environ.get("HERMES_LLM_FALLBACK_TOKEN", "").strip() or token
        chain.append((f"fallback({fm})", furl, fm, ftok))
    # 第三層（2026-12-27）：只在前面各層都失敗時才會輪到；URL／token 未設定就沿用主端點
    f2 = os.environ.get("HERMES_LLM_FALLBACK2_MODEL", "").strip()
    if f2:
        u2 = os.environ.get("HERMES_LLM_FALLBACK2_URL", "").strip() or url
        t2 = os.environ.get("HERMES_LLM_FALLBACK2_TOKEN", "").strip() or token
        chain.append((f"fallback2({f2})", u2, f2, t2))
    return chain


def extra_body(model):
    """第三層模型的額外請求參數：推理模型不關思考會把 max_tokens 用完、正文為空。"""
    if model and model == os.environ.get("HERMES_LLM_FALLBACK2_MODEL", "").strip() \
            and os.environ.get("HERMES_LLM_FALLBACK2_DISABLE_THINKING", "").strip() == "1":
        return {"chat_template_kwargs": {"enable_thinking": False}}
    return {}


def _stream_once(url, model, token, system_msg, user_msg, max_tokens, timeout, temperature=0.3):
    payload = {"model": model, "stream": True, "max_tokens": max_tokens, "temperature": temperature,
               "messages": [{"role": "system", "content": system_msg}, {"role": "user", "content": user_msg}]}
    payload.update(extra_body(model))
    req =urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                                 method="POST")
    content, reasoning = "", ""
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data: "):
                continue
            body = line[6:]
            if body == "[DONE]":
                break
            try:
                delta = ((json.loads(body).get("choices") or [{}])[0] or {}).get("delta", {}) or {}
            except json.JSONDecodeError:
                continue
            content += delta.get("content") or ""
            reasoning += delta.get("reasoning_content") or ""
    return content, reasoning


def chat(system_msg, user_msg, max_tokens=4000, timeout=300, min_length=200, max_retries=3,
         label="chat", _stream=_stream_once):
    """主模型 → fallback 的串流呼叫。串行化、退避、熔斷。成功回傳文字，失敗回傳 None。
    只採用 content（不把 reasoning_content 當成報告）。"""
    chain = chain_from_env()
    if not chain:
        _log("HERMES_LLM_* 未設定，無法呼叫")
        return None
    with serialize(label):
        for idx, (name, url, model, token) in enumerate(chain):
            if breaker_open(url, model):
                _log(f"{name} 熔斷器開路中，直接略過")
                continue
            for attempt in range(max_retries):
                ra = None
                try:
                    mt = max_tokens if idx == 0 else min(max_tokens, FALLBACK_MAX_TOKENS)
                    text, _reasoning = _stream(url, model, token, system_msg, user_msg, mt, timeout)
                    text = (text or "").strip()
                    if len(text) >= min_length:
                        breaker_record(url, model, True)
                        _log(f"{name} 成功（{len(text)} 字）")
                        return text
                    _log(f"{name} 回傳過短（{len(text)} 字，需 ≥{min_length}），{attempt+1}/{max_retries}")
                except urllib.error.HTTPError as e:
                    cls = http_class(e.code)
                    ra = retry_after_of(e)
                    _log(f"{name} HTTP {e.code}（{cls}），{attempt+1}/{max_retries}")
                    if cls == "permanent":
                        break
                except Exception as e:  # 逾時、連線錯誤
                    _log(f"{name} 失敗：{type(e).__name__}，{attempt+1}/{max_retries}")
                if attempt < max_retries - 1:
                    w = backoff_delay(attempt, ra)
                    _log(f"等待 {w:.0f}s 後重試")
                    time.sleep(w)
            breaker_record(url, model, False)
            _log(f"{name} 失敗，{'切換 fallback' if idx < len(chain) - 1 else '無更多模型'}")
    return None
