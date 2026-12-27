"""第三層備援與同股兩列去重的 stub 故障演練（不連網、不讀憑證）：python3 -I video/tools/test_llm_tier3.py"""
import ast, importlib.util, io, json, os, random, re, tempfile, time, types, urllib.error, urllib.request

V = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hermes', 'vault-scripts')
P, F1, F2 = 'nemotron-stub', 'DeepSeek-stub', 'super-vl-stub'
ENV = {'HERMES_LLM_URL': 'https://primary.invalid', 'HERMES_LLM_MODEL': P,
       'HERMES_LLM_FALLBACK_MODEL': F1, 'HERMES_LLM_FALLBACK_URL': 'https://fallback.invalid',
       'HERMES_LLM_FALLBACK2_MODEL': F2, 'HERMES_LLM_FALLBACK2_DISABLE_THINKING': '1'}
for name in [k for k in os.environ if k.startswith(('HERMES_LLM', 'LLM_GUARD'))]:
    del os.environ[name]
os.environ.update(ENV, LLM_GUARD_MIN_GAP='0', LLM_GUARD_DIR=tempfile.mkdtemp())


class Reply(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


def server(codes, sent):
    def urlopen(req, **kw):
        body = json.loads(req.data)
        sent.append((body['model'], req.full_url, body.get('chat_template_kwargs')))
        code = codes.get(body['model'], 200)
        if code != 200:
            raise urllib.error.HTTPError(req.full_url, code, 'stub', {}, None)
        chunk = json.dumps({'choices': [{'delta': {'content': '字' * 300}}]})
        return Reply(f'data: {chunk}\ndata: [DONE]\n'.encode())
    return urlopen


spec = importlib.util.spec_from_file_location('llm_guard', os.path.join(V, 'llm_guard.py'))
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
logs = []
guard._log = logs.append
tree = ast.parse(open(os.path.join(V, 'global_impact_radar_unified.py'), encoding='utf-8').read())
NAMES = {'_probe_hermes_health', '_probe_hermes_health_raw', '_hermes_llm_call_impl', 'dedup_cross_listed'}
BODY = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in NAMES)
        or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == '_PROBE_ERR')]


def unified(codes):
    sent = []
    fake = types.SimpleNamespace(request=types.SimpleNamespace(Request=urllib.request.Request, urlopen=server(codes, sent)), error=urllib.error)
    off = types.SimpleNamespace(probe_cache_get=lambda u: None, probe_cache_set=lambda u, ok: None, breaker_open=lambda *a: False,
                                breaker_record=lambda *a: None, http_class=lambda c: 'permanent', retry_after_of=lambda e: None)
    g = {'os': os, 'json': json, 're': re, 'time': time, 'random': random, 'urllib': fake, 'llm_guard': off,
         'CTX': None, 'log': logs.append, 'strip_reasoning': lambda s: s}
    exec(compile(ast.Module(body=BODY, type_ignores=[]), 'unified', 'exec'), g)
    return g, sent


def chat(codes):
    sent = []
    state = tempfile.mkdtemp()
    guard.STATE_DIR = state
    for attr, fname in (('LOCK_FILE', 'l'), ('GAP_FILE', 'g'), ('BREAKER_FILE', 'b'), ('PROBE_FILE', 'p')):
        setattr(guard, attr, os.path.join(state, fname))
    real = guard.urllib.request.urlopen
    guard.urllib.request.urlopen = server(codes, sent)
    try:
        return guard.chat('s', 'u', max_tokens=100, timeout=5, min_length=200, max_retries=1), sent
    finally:
        guard.urllib.request.urlopen = real


def used(sent):
    """請求順序（同一模型連續的探針＋正式呼叫併成一次）"""
    order = []
    for model, _, _ in sent:
        if not order or order[-1] != model:
            order.append(model)
    return order


CASES = (('主正常', {}, [P]), ('主404→DeepSeek', {P: 404}, [P, F1]),
         ('主404＋DeepSeek500→第三層', {P: 404, F1: 500}, [P, F1, F2]), ('三層全倒', {P: 404, F1: 500, F2: 503}, [P, F1, F2]))
for title, codes, order in CASES:
    for path in ('unified', 'llm_guard'):
        logs.clear()
        if path == 'unified':
            g, sent = unified(codes)
            out = g['_hermes_llm_call_impl']('s', 'u', 100, 5, 200, 1)
        else:
            out, sent = chat(codes)
        print(f'--- {path}｜{title}｜請求 {used(sent)}｜{"有內容" if out else "無內容"}')
        print('\n'.join('  ' + x.strip() for x in logs if '成功' in x or 'HTTP' in x or '失敗' in x))
        assert bool(out) == (title != '三層全倒'), (path, title)
        assert used(sent) == order, (path, title, used(sent))
        for model, url, kwargs in sent:
            assert kwargs == ({'enable_thinking': False} if model == F2 else None), (model, kwargs)
            assert url == ('https://fallback.invalid' if model == F1 else 'https://primary.invalid'), (model, url)
del os.environ['HERMES_LLM_FALLBACK2_MODEL']
out, sent = chat({P: 404, F1: 500})
assert out is None and used(sent) == [P, F1], '未設定第三層＝行為不變'

g, _ = unified({})
dedup = g['dedup_cross_listed']


def event(good, bad):
    rows = lambda codes: ''.join(f'• 公司 {c}：理由\n' for c in codes)
    return f'摘要：x\n受益股：\n{rows(good)}受害股：\n{rows(bad)}核心影響：y'


def sides(text):
    cut = lambda a, b: re.findall(r'公司 (\d{4})', text.split(a)[1].split(b)[0])
    return cut('受益股：', '受害股：'), cut('受害股：', '核心影響：')


assert sides(dedup(event(['2330', '3711'], ['2330', '2454']))) == (['2330', '3711'], ['2454'])
assert sides(dedup(event(['2330', '2303'], ['2330', '2303']))) == (['2303'], ['2330']), '兩側互撞也不得清空任一側'
assert sides(dedup(event(['2330', '3711'], ['2330']))) == (['3711'], ['2330'])
alone = dedup(event(['2330'], ['2330']))
assert sides(alone) == (['2330'], []) and '• 本事件無明確受害股' in alone
clean = event(['2330'], ['2454'])
assert dedup(clean) == clean
priced = clean.replace('公司 2330：', '公司 2330 (現價 NT 1080)：')
assert dedup(priced) == priced
two = 'I. a\n' + event(['2330'], ['2454']) + '\n\nII. b\n' + event(['2454'], ['2330'])
assert dedup(two) == two, '跨事件不算重複'
print('OK：故障演練 8 情境、未設定第三層、去重 7 項')
