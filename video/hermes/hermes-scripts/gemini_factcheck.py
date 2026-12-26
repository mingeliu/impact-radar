#!/usr/bin/env python3
"""Gemini Search Grounding fact-check for impact-radar (runs on hermes).

Reads GEMINI_API_KEY from ~/.hermes/.env. Usage:
  gemini_factcheck.py --list-models
  cat prompt.txt | gemini_factcheck.py
"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, flags={"--list-models"}, value_flags={"--model"}, pos=(0, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json
import os
import sys
import urllib.request
import urllib.error

HOST = "generativelanguage.googleapis.com"


def load_key():
    path = os.path.expanduser("~/.hermes/.env")
    with open(path) as f:
        for line in f:
            if line.startswith("GEMINI_API_KEY="):
                return line.strip().split("=", 1)[1]
    raise SystemExit("GEMINI_API_KEY not found in ~/.hermes/.env")


KEY = load_key()


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"https://{HOST}{path}", data=data, method=method,
        headers={"Content-Type": "application/json", "x-goog-api-key": KEY},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:500]
        raise SystemExit(f"HTTP {e.code}: {body}")


def list_flash_models():
    data = call("GET", "/v1beta/models?pageSize=100")
    names = []
    for m in data.get("models", []):
        name = m.get("name", "")
        if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in name:
            names.append(name.removeprefix("models/"))
    return names


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--list-models":
        print(json.dumps(list_flash_models(), ensure_ascii=False, indent=2))
        return
    prompt = sys.stdin.read()
    models = [m for m in list_flash_models()
              if not any(x in m for x in ("image", "tts", "omni"))]
    if not models:
        raise SystemExit("no flash model with generateContent")
    if len(sys.argv) > 2 and sys.argv[1] == "--model":
        model = sys.argv[2]
    elif "gemini-3.5-flash-lite" in models:
        # Verified 2026-12-20: free tier OK; Search Grounding is paid-only
        # (429 on free tier), use URL_CONTEXT=1 with source URLs instead.
        model = "gemini-3.5-flash-lite"
    else:
        stable = [m for m in models if "preview" not in m and "lite" not in m]
        model = sorted(stable or models)[-1]
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    if os.environ.get("URL_CONTEXT") == "1":
        payload["tools"] = [{"url_context": {}}]
    elif os.environ.get("NO_GROUNDING") != "1":
        payload["tools"] = [{"google_search": {}}]
    result = call("POST", f"/v1beta/models/{model}:generateContent", payload)
    cand = (result.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    meta = cand.get("groundingMetadata", {})
    url_meta = cand.get("urlContextMetadata", {})
    chunks = [
        {"title": c.get("web", {}).get("title"), "uri": c.get("web", {}).get("uri")}
        for c in meta.get("groundingChunks", [])
    ]
    print(json.dumps({
        "model": model,
        "text": text,
        "web_search_queries": meta.get("webSearchQueries", []),
        "grounding_chunks": chunks,
        "url_context": url_meta,
        "usage": result.get("usageMetadata", {}),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
