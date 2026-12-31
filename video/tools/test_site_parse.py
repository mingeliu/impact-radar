"""建站解析：受益／受害段落切分與同股互斥（不連網）：python3 video/tools/test_site_parse.py
可帶第一個參數指定另一份 build_static_site.py（用來對舊版重現）。"""
import importlib.util, os, sys
P = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hermes', 'vault-scripts', 'build_static_site.py')
sys.path.insert(0, os.path.dirname(os.path.abspath(P)))
_s = importlib.util.spec_from_file_location('bss', P); B = importlib.util.module_from_spec(_s); _s.loader.exec_module(B)


def report(ben, harm, hook='台積電股價拉警報，受益受害股一次看', summary='傳出中國以出口審批干擾台積電美國廠設備採購。' * 12):
    rows = lambda x: '\n'.join(f'• {n} {c} (現價 NT 100)：理由{c}' for n, c in x)
    return (f'I. 台積電美國廠設備採購遭審批卡關\nFB鉤子：{hook}\n摘要：{summary}\n\n受益股：\n{rows(ben)}\n\n受害股：\n{rows(harm)}\n\n'
            '核心影響：供應鏈出貨節奏承壓。\n\n影響時序：\n短（1週內）：波動\n中（1-3月）：調整\n長（3個月以上）：布局')


codes = lambda r, k: [s['code'] for s in B.parse_report(r, '2099-01-01')['events'][0][k]]
G, H = [('中華資安', '7765'), ('安碁資訊', '6690'), ('精誠', '6214')], [('台積電', '2330'), ('日月光投控', '3711'), ('南電', '8046')]
fails = []


def check(name, got, want):
    print(('PASS ' if got == want else 'FAIL ') + name + ('' if got == want else f'：{got} != {want}'))
    if got != want: fails.append(name)


for hook in ('台積電股價拉警報，受益受害股一次看', '受益股與受害股名單在文內'):
    r = report(G, H, hook)
    check(f'鉤子「{hook}」受益', codes(r, 'benefits'), ['7765', '6690', '6214'])
    check(f'鉤子「{hook}」受害', codes(r, 'harms'), ['2330', '3711', '8046'])
e = B.parse_report(report(G, H, summary='市場關注核心影響與影響時序，受害股未定。' * 12), '2099-01-01')['events'][0]
check('摘要提到段名不切段', ([s['code'] for s in e['harms']], e['core_impact'], len(e['timeline'])), (['2330', '3711', '8046'], '供應鏈出貨節奏承壓。', 3))
r = report(G, G[:1] + H)
check('同股兩列且受害有別檔→刪受害', (codes(r, 'benefits'), codes(r, 'harms')), (['7765', '6690', '6214'], ['2330', '3711', '8046']))
r = report(G, G[:1])
check('受害只剩重複股、受益有別檔→刪受益', (codes(r, 'benefits'), codes(r, 'harms')), (['6690', '6214'], ['7765']))
r = report(G[:1], G[:1] + H[:1])
check('重複股受害有別檔→留受益', (codes(r, 'benefits'), codes(r, 'harms')), (['7765'], ['2330']))
r = report(G, H).replace('受益股：', '受益股（正面）：').replace('受害股：', '受害股（負面）：')
check('標題帶括號註記', (codes(r, 'benefits'), codes(r, 'harms')), (['7765', '6690', '6214'], ['2330', '3711', '8046']))
r = report(G, H).replace('• ', '- ')
check('「- 」項目第一檔不漏', (codes(r, 'benefits'), codes(r, 'harms')), (['7765', '6690', '6214'], ['2330', '3711', '8046']))
def timeline(t):
    out = []
    B.parse_timeline(t, out)
    return [(x['period'], x['desc']) for x in out]


want = [('短', '中國審批短期卡關，成長股震盪'), ('中', '供應鏈去中化，訂單能見度延長'), ('長', '中長期成長趨勢不變')]
check('內文含短中長不截斷（分行）', timeline('\n'.join(f'{k}（1週內）：{d}' for k, d in want)), want)
check('內文含短中長不截斷（單行）', timeline(' '.join(f'{k}(1週內): {d}' for k, d in want)), want)
check('時序後的模型自言自語不併入', timeline('長（3個月以上）：零信任成標配\nCheck word count.\n-'), [('長', '零信任成標配')])
e = B.parse_report(report(G, H).replace('中（1-3月）：調整', '中（1-3月）：中國客戶拉貨'), '2099-01-01')['events'][0]
check('整篇解析：中段含「中國」', [x['desc'] for x in e['timeline']], ['波動', '中國客戶拉貨', '布局'])
print('OK' if not fails else f'FAIL {len(fails)}'); sys.exit(1 if fails else 0)
