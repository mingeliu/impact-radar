#!/usr/bin/env python3
"""影音結尾追蹤理由句（2026-12-30）。規則式、不呼叫 LLM；晨報與新趨勢共用。
只講產線做得到的事（每天早上受惠／承壓名單、每天下午一個新趨勢）；不寫「明天對答案」「錯了認錯」「下一支拆某族群」這類沒有後續動作的承諾。
任何問題一律回 ('', 'none')＝沿用原結尾，不擋產線。關閉：config.json 設 "follow_hook": false。"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
# (類別代號, 句中用詞, 比對)；順序＝優先序
MORNING = [('sec', '資安', r'資安|駭|勒索|漏洞|外洩'), ('mem', '記憶體', r'DRAM|NAND|HBM|記憶體'), ('trade', '管制', r'關稅|出口管制|出口審批|制裁|黑名單|禁令'),
           ('energy', '能源', r'油價|原油|天然氣|電力|能源'), ('ship', '航運', r'航運|運價|貨櫃|紅海|海峽'), ('fin', '利率', r'升息|降息|利率|匯率|央行|聯準會'),
           ('ev', '車用', r'電動車|車用|汽車'), ('semi', '半導體', r'台積|晶圓|晶片|半導體|封測'), ('ai', 'AI', r'AI|伺服器|資料中心|人工智慧')]
TREND = [('sec', '資安', r'資安|授權|漏洞|攻擊|隱私|監控'), ('ai', 'AI', r'AI|人工智慧|模型|代理|LLM|(?i:agent)'), ('dev', '開發', r'開發|程式|工程|框架|開源|微服務|資料庫')]
TEMPLATE = {'morning': ('下一則{t}消息牽動誰，追蹤我開盤前先看。', '追蹤我，開盤前，先看誰受惠、誰承壓。'),
            'trend': ('追蹤我，下一個{t}新趨勢，下午幫你拆。', '追蹤我，每天下午，拆一個新趨勢。')}


def enabled():
    try:
        return json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8')).get('follow_hook', True) is not False
    except FileNotFoundError:
        return True


def make(kind, text):
    """kind＝morning／trend；text＝事件標題＋鉤子（新趨勢＝題目）。回傳 (追蹤句, 變體代號)。"""
    try:
        if not enabled():
            return '', 'none'
        with_topic, generic = TEMPLATE[kind]
        code, label = next(((c, w) for c, w, rx in (MORNING if kind == 'morning' else TREND) if re.search(rx, text or '')), ('generic', ''))
        s = with_topic.format(t=label) if label else generic
        if not (8 <= len(s) <= 32 and s.endswith('。') and '追蹤我' in s):
            return '', 'none'
        return s, f'{kind}-{code}-v1'
    except Exception as e:
        print(f'[follow_hook] 生成失敗，沿用原結尾: {type(e).__name__}: {e}', flush=True)
        return '', 'none'


def split(line):
    """結尾旁白 → (原結尾, 追蹤句)；沒有追蹤句時第二項為空字串。"""
    parts = re.findall(r'[^。]+。', line or '')
    if len(parts) > 1 and '追蹤我' in parts[-1]:
        return line[:line.rindex(parts[-1])], parts[-1]
    return line, ''
