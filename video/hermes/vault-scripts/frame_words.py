"""影片禁用框架字眼守門（2027-01-01）：報幕式的「第N維度／答案揭曉／先留一個問題」不得出現在旁白、字幕、大字卡、標題與說明。
章節結構只留在程式內部（roles['chapters']），表面用自然轉折。只抓框架句式，新聞內文一般用詞（如「競爭維度」「財報揭曉」）不擋。"""
import html, re

PAT = re.compile(r'第\s*[一二三四1-4]\s*個?\s*維度|[四4]\s*個?\s*(?:維度|面向拆解)|維度\s*[一二三四1-4](?![0-9])|個維度|DIMENSIONS?\b'
                 r'|答案\s*(?:最後)?\s*揭曉|最後\s*(?:答案)?\s*揭曉|最後答案|先留一個問題')


def hits(*texts):
    return [m.group(0) for t in texts for m in PAT.finditer(t or '')]


def check(*texts, where='旁白'):
    """有禁用字眼就丟例外（呼叫端告警、不出片）。"""
    h = hits(*texts)
    if h:
        raise ValueError(f'{where}含禁用框架字眼: {"、".join(dict.fromkeys(h))}')


def visible(doc):
    """composition HTML → 畫面上看得到的文字（去掉 style／script／註解／標籤）。"""
    doc = re.sub(r'<(style|script)\b.*?</\1>|<!--.*?-->', ' ', doc, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>|</div>|</p>|</span>', ' ', doc))))


def check_html(path):
    check(visible(open(path, encoding='utf-8').read()), where='畫面')
