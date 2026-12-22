#!/usr/bin/env python3
"""中文化與完整句測試（2026-12-21）。執行：python3 -I tests/test_naturalness.py（不需 TTS）。"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import narration
fail = 0
def check(name, ok, detail=''):
    global fail; fail += not ok; print('PASS' if ok else 'FAIL', name, detail)

# 1) 英文詞中文化；專名／型號／網址／hashtag 保留
for src, want in [
    ('AI Agent 開發缺乏系統化知識骨架', 'AI智慧代理開發缺乏系統化知識骨架'),
    ('Nvidia 的 B300 與 TSMC 擴產', '輝達的B300與台積電擴產'),
    ('multi-agent 協作與 open source 框架', '多智慧代理協作與開源框架'),
    ('OpenAI 與 Anthropic 的 Claude', 'OpenAI與Anthropic的Claude'),          # 專名保留
    ('Agentic AI', '代理式AI'),
    ('see https://github.com/foo/agent-tool #Shorts #Agent', 'see https://github.com/foo/agent-tool #Shorts #Agent'),   # 網址／hashtag 不動
]:
    got = narration.zh(src)
    if '成本' in src: pass
    check('zh', got.replace(' ', '') == want.replace(' ', ''), f'{src!r} -> {got!r}')
check('zh 不吃字母內嵌', narration.zh('Agentless 與 tokenizer') == 'Agentless 與 tokenizer')
check('sanitize 套用中文化＋保留型號', narration.sanitize('Nvidia B300 供應鏈 Agent') == '輝達B300供應鏈智慧代理', narration.sanitize('Nvidia B300 供應鏈 Agent'))

# 2) 完整句判斷：今日實際出現的斷句要被擋、完整句要放行
BAD = ['底層邏輯在於，Agent不是單一模型呼叫，而是一個由規劃、記憶、工具。', '當Agent從單一任務執行者走向多Agent協作，系統的複雜度會沿著通訊協定。',
       '系統的複雜度會沿著通訊協定。', '當智慧代理從單一任務執行者走向多智慧代理協作。', '這項技術的', '它由規劃、記憶、工具', '底層邏輯在於。']
GOOD = ['底層邏輯在於，智慧代理不是單一模型呼叫。', '受益股：安碁資訊、中華資安、精誠。', '落地成本方面，系統化知識本身不產生執行力。',
        '多家網站開始封鎖Anthropic的AI爬蟲流量，顯示內容業者對AI訓練資料存取的抵制升溫。', '它是一個由規劃、記憶、工具、回饋迴路組成的分散式系統。', '你覺得這是進步，還是風險？']
for s in BAD: check('incomplete', not narration.is_complete(s), s)
for s in GOOD: check('complete', narration.is_complete(s), s)

# 3) 旁白實際產出：晨報每句都要是完整句
txt = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sample_04_final.txt'), encoding='utf-8').read()
p, lines = narration.build(txt)
for l in lines[:-1]: check('晨報旁白完整', narration.is_complete(l) or l.endswith('？'), l)
# ---- 台股關聯強化：旁白須含核心影響傳導路徑（2026-12-21）
def _twrel():
    global fail
    import os
    t = open(os.path.join(os.path.dirname(__file__), 'sample_twrel_final.txt'), encoding='utf-8').read()
    for e in narration.events(t):
        p, l = narration.build(narration.relabel_single(e))
        ok = any('訂單' in x or '營收' in x or '毛利' in x for x in l[1:4]) and all(narration.is_complete(x) for x in l[1:-1] if not x.startswith(('受益股', '受害股')))
        print('PASS' if ok else 'FAIL', '傳導路徑入旁白', l[2][:30]); 
        if not ok: fail += 1
_twrel()
print('失敗', fail); sys.exit(1 if fail else 0)
