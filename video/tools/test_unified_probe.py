"""晨報 LLM 探針／主備標籤的 stub 測試（不連網、不讀憑證）：python3 -I video/tools/test_unified_probe.py
只從 unified.py 取出三個函式執行，urlopen 與 llm_guard 皆為假物件。"""
import ast, io, json, os, random, time, types, urllib.error, urllib.request
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hermes', 'vault-scripts', 'global_impact_radar_unified.py')
WANT = {'_probe_hermes_health', '_probe_hermes_health_raw', '_hermes_llm_call_impl'}
BODY = [n for n in ast.parse(open(SRC, encoding='utf-8').read()).body
        if (isinstance(n, ast.FunctionDef) and n.name in WANT) or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == '_PROBE_ERR')]


class Reply(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


def run(title, primary, fallback=200, has_fallback=True, cache=None):
    calls, out = [], []

    def urlopen(req, **kw):
        who = 'primary' if 'primary' in req.full_url else 'fallback'
        calls.append(who)
        code = primary if who == 'primary' else fallback
        if code != 200:
            raise urllib.error.HTTPError(req.full_url, code, 'stub', {}, None)
        chunk = json.dumps({'choices': [{'delta': {'content': '字' * 300}}]})
        return Reply(f'data: {chunk}\ndata: [DONE]\n'.encode())

    env = {'HERMES_LLM_URL': 'https://primary.invalid', 'HERMES_LLM_MODEL': 'nemotron-stub'}
    if has_fallback:
        env.update(HERMES_LLM_FALLBACK_MODEL='DeepSeek-stub', HERMES_LLM_FALLBACK_URL='https://fallback.invalid')
    guard = types.SimpleNamespace(
        probe_cache_get=lambda u: cache, probe_cache_set=lambda u, ok: None, breaker_open=lambda *a: False,
        breaker_record=lambda *a: None, http_class=lambda c: 'permanent', retry_after_of=lambda e: None)
    g = {'os': types.SimpleNamespace(environ=env), 'json': json, 'time': time, 'random': random, 'llm_guard': guard, 'CTX': None,
         'log': out.append, 'strip_reasoning': lambda s: s,
         'urllib': types.SimpleNamespace(request=types.SimpleNamespace(Request=urllib.request.Request, urlopen=urlopen), error=urllib.error)}
    exec(compile(ast.Module(body=BODY, type_ignores=[]), SRC, 'exec'), g)
    result = g['_hermes_llm_call_impl']('s', 'u', 100, 5, 200, 1)
    log = '\n'.join(out)
    print(f'--- {title}｜呼叫 {calls}｜{"有內容" if result else "無內容"}\n{log}')
    return calls, log, result


calls, log, res = run('主404＋備援200', 404)
assert res and calls == ['primary', 'fallback'] and '健康探針 HTTP 404' in log and 'fallback(DeepSeek-stub) 成功' in log and '主模型 成功' not in log
calls, log, res = run('主200', 200)
assert res and calls == ['primary', 'primary'] and '主模型 成功' in log and 'fallback' not in log
calls, log, res = run('探針失敗快取命中', 404, cache=False)
assert res and calls == ['fallback'] and '快取結果' in log and '主模型 成功' not in log
calls, log, res = run('主404＋備援500', 404, fallback=500)
assert not res and 'HTTP 500' in log and '無更多模型' in log and '切換 fallback' not in log
calls, log, res = run('主404、無備援', 404, has_fallback=False)
assert not res and calls == ['primary'] and '無備援' in log
print('OK 5 情境')
