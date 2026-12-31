#!/usr/bin/env python3
"""未證實提議／傳聞守門（不連網、不寫正式目錄）：python3 -I video/tools/test_unverified_guard.py"""
import importlib.util, os
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def load(n, p):
    sp = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
G = load('rg', os.path.join(H, 'hermes', 'vault-scripts', 'report_guards.py'))
SRC = '''III. 不只稀土一張牌！陸反制美晶片管制 有人提議「拿台積電開刀」
   摘要：不只稀土一張牌！陸反制美晶片管制 有人提議「拿台積電開刀」
   為何重要：請分析此事件對台灣股市的傳導路徑與影響'''
BAD = '''台積電遭陸鎖定反制 台股半導體鏈震盪
FB鉤子：陸擬拿台積電開刀反制美晶片禁令，台股半導體鏈避險資金流向金融航運
摘要：中國考慮除稀土外反制美國晶片管制，有聲音提議針對台積電採取行動。台積電承壓。

受益股：
• 中華電 2412 (現價 NT 175)：推論
核心影響：中國擬針對台積電反制。'''
out, notes = G.mark_unverified(BAD, SRC)
L = out.split('\n')
assert L[0] == '【未證實提議】台積電遭陸評論點名反制 台股半導體鏈震盪', L[0]
assert L[1].startswith('FB鉤子：【未證實提議】陸有人提議拿台積電') or L[1].startswith('FB鉤子：陸有人提議'), L[1]
assert '提議' in L[2] and L[2].startswith('摘要：中國考慮'), '摘要本已寫提議，不重複標'
assert L[-1] == '核心影響：中國有人提議針對台積電反制。', L[-1]
assert '中華電 2412' in out and G.mark_unverified(out, SRC)[0] == out, '重跑不得重複加標'
assert G.mark_unverified(BAD, 'I. 台積電宣布調漲代工價')[0] == BAD, '無不確定詞的來源不得加標'
r = G.mark_unverified('台積電赴日設廠\n核心影響：供應鏈受惠。', 'I. 傳台積電赴日設三廠')[0]
assert r == '【未證實傳聞】台積電赴日設廠\n核心影響：屬傳聞未證實：供應鏈受惠。', r
assert G.mark_unverified('晶片傳輸升級', 'I. 高速傳輸晶片出貨')[0] == '晶片傳輸升級', '「傳輸」不是傳聞'
r = G.mark_unverified('歐盟加徵關稅', 'I. 歐盟研議對中加稅')[0]
assert r == '【尚未定案】歐盟加徵關稅', r
# 影片端：帶標記的事件不把推論受益股講成前 3 秒結論
N = load('n', os.path.join(H, 'impact-radar-video', 'narration.py'))
rep = 'I. ' + out + '''

受害股：
• 台積電 2330 (現價 NT 2175)：推論

影響時序：
短（1週內）：觀察官方表態。
中（1-3月）：觀察回應。
長（3個月以上）：若成真再評估。
'''
rep = rep.replace('核心影響：中國有人提議針對台積電反制。\n\n受害股：\n• 台積電 2330 (現價 NT 2175)：推論', '\n受害股：\n• 台積電 2330 (現價 NT 2175)：推論\n\n核心影響：中國有人提議針對台積電反制。')
p, lines = N.build(rep)
assert p['hook_type'] == 'question' and '受惠' not in lines[0] and '提議' in lines[0], lines[0]
print('OK', lines[0])
