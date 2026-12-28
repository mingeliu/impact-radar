#!/usr/bin/env python3
"""選題傳導守門與標題數字改寫的沙盒測試（不連網、不寫正式目錄）：python3 -I video/tools/test_news_gates.py"""
import importlib.util, io, contextlib, os, sys, tempfile
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hermes')


def load(name, path, argv=None):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp)
    old = sys.argv; sys.argv = argv or old
    try: sp.loader.exec_module(m)
    finally: sys.argv = old
    return m


os.environ['GIR_BASE_DIR'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(H, 'event-selection'))
E = load('es', os.path.join(H, 'event-selection', 'event_selector.py'), ['x', '2099-01-01'])
G = load('rg', os.path.join(H, 'vault-scripts', 'report_guards.py'))

BAD = 'JSON Huang: an algorithm for parsing JSON on GPUs'
assert not E.is_relevant(BAD), '反例未擋下'
KEEP = ["Nvidia's AI chips use 6–9% of world EUV capacity, up from 1% in 2023", 'TSMC raises 2027 capex',
        'US tightens export controls on GPU sales to China', 'AMD launches new GPU', '華邦電部分資訊系統遭駭 台灣記憶體廠',
        'Foxconn expands AI server plant', 'Nvidia invests billion in GPU cloud']
for t in KEEP:
    assert E.is_relevant(t), f'誤擋：{t}'
news = [{'title': t, 'url': str(i), 'source': 'HN'} for i, t in enumerate([BAD, KEEP[0]])]
with contextlib.redirect_stdout(io.StringIO()) as out:
    selected = E.pick_from_pool(news, [], [])[0]
assert [a['title'] for a in selected] == [KEEP[0]] and '台股傳導守門' in out.getvalue(), out.getvalue()
print('選題守門 OK：反例剔除並留 log；', len(KEEP), '則正常事件未擋')

SRC = "Nvidia's AI chips use 6–9% of world EUV capacity, up from 1% in 2023"
T = '輝達AI晶片吃下全球EUV產能近一成 台灣先進封裝與載板鏈訂單能見度拉高'
new, fixed, unres = G.fix_title_figures(T, SRC)
assert new == '輝達AI晶片吃下全球EUV產能6%至9% 台灣先進封裝與載板鏈訂單能見度拉高' and fixed and not unres, (new, unres)
assert not G.unsourced_figures(new, SRC)
print('數字改寫（區間）：', T, '→', new)
for title, src, want in [('台積電營收衝破100億美元創高 供應鏈受惠', 'TSMC revenue hits record', '台積電營收創高 供應鏈受惠'),
                         ('聯發科股價重挫百分之四 台廠承壓', 'MediaTek shares fall', '聯發科股價重挫 台廠承壓'),
                         ('晶片市占從20%升至35% 台廠訂單看增', 'chip share rises', '台廠訂單看增'),
                         ('AI伺服器訂單大增三成以上 台廠受惠', 'server orders rise 10% and 50%', 'AI伺服器訂單大增 台廠受惠')]:
    new, fixed, unres = G.fix_title_figures(title, src)
    assert new == want and not unres and not G.unsourced_figures(new, src), (title, new, unres)
    print('數字改寫（拿掉）：', title, '→', new)
assert G.fix_title_figures('台積電漲2%', 'TSMC up 2%') == ('台積電漲2%', [], [])
assert G.fix_title_figures('台積電漲兩成', 'TSMC up 2%')[0] == '台積電漲2%'
new, fixed, unres = G.fix_title_figures('近一成', 'no figures')
assert new == '近一成' and unres, '改寫失敗要保留標題（不得變空）'
print('ALL OK')
