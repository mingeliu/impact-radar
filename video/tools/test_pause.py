#!/usr/bin/env python3
"""停頓分級守門（2027-01-01）：python3 -I video/tools/test_pause.py。只用合成音（人聲以方波代替），不連網、不碰產線。"""
import array, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'impact-radar-video'))
import subtext as ST

FAIL = []
def ok(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond: FAIL.append(name)

def pcm(*parts):   # 正數＝人聲秒數、負數＝靜音秒數
    a = array.array('h')
    for s in parts:
        a.extend([8000 if s > 0 else 0] * int(abs(s) * 16000))
    return a.tobytes()

ST.pause_cfg = lambda *a, f=ST.pause_cfg: (True, dict(ST.PAUSE))
L = ['鉤子沒有數字。', '一般的一句話。', '下一句也很一般。', '營收成長34%，股價漲584%。', '接著是一般句。', '但是事情沒那麼簡單。', '再一句一般的。', '一到三個月，觀察法說會。以上僅供資訊參考。']
g = ST.gaps(L, 'v2')
ok('一般句維持 0.2', g[1] == 0.2)
ok('數據密集句前 0.45', g[2] == 0.45)
ok('數據密集句後 0.8', g[3] == 0.8)
ok('轉折句前 0.5', g[4] == 0.5)
ok('結論句前 0.7', g[6] == 0.7)
ok('v1 不變', ST.gaps(L, 'v1') == [0.3] * len(L))

line = '第一段講了很多內容，但是結果不一樣。'
x = pcm(2.0, -0.2, 2.0)
y, ins = ST.stretch(x, line, 'v2')
ok('轉折前補到 0.45', len(ins) == 1 and abs(ins[0][1] - 0.25) < 0.03 and 2.0 <= ins[0][0] <= 2.2)
ok('只補靜音、人聲樣本不變', y.replace(b'\0\0', b'') == x.replace(b'\0\0', b'') and len(y) - len(x) == int(ins[0][1] * 16000) * 2)
ok('沒有既有靜音就不補', ST.stretch(pcm(4.0), line, 'v2') == (pcm(4.0), []))
ok('v1 不補', ST.stretch(x, line, 'v1') == (x, []))
ok('一般逗號不補', ST.stretch(x, '第一段講了很多內容，接著講第二段內容。', 'v2')[1] == [])

segs = [['第一段講了很多內容'], ['但是結果不一樣']]
old = ST.timing(segs, 4.2, x); new = ST.timing(segs, len(y) / 32000, x, ins)
ok('字幕切點隨補靜音後移、總長相符', abs(new[1][0] - old[1][0] - ins[0][1]) < 0.03 and abs(sum(new[-1]) - len(y) / 32000) < 1e-6)

import importlib
importlib.reload(ST)
import json, tempfile
with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
    json.dump({'pause': {'dense': 9}}, f)
ok('config 可調、上限 1.5', ST.pause_cfg(f.name)[1]['dense'] == 1.5 and ST.pause_cfg(f.name)[1]['turn'] == 0.5)
with open(f.name, 'w') as h: json.dump({'pause': False}, h)
ok('pause=false 關閉', ST.pause_cfg(f.name)[0] is False)
ST.pause_cfg = lambda *a: (False, ST.PAUSE)
ok('關閉時回舊分級', ST.gaps(L, 'v2')[3] == 0.55 and ST.gaps(L, 'v2')[6] == 0.2 and ST.stretch(x, line, 'v2') == (x, []))
sys.exit(1 if FAIL else 0)
