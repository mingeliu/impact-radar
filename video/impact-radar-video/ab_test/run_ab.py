"""BlueMagpie 自然度 A/B 試聽檔產生器（2026-12-21）。用 BlueMagpie venv6 python 跑；不改產線聲音，只輸出試聽檔到 ab_test/20261221/。
同一組兩句、同一個固定音色（out/2026-12-21/voice.npy＝今日產線聲音）、同一 seed，只改單一／組合參數，並統一響度 -24 LUFS 方便公平比較。"""
import sys, os, json, time
B = os.path.expanduser('~/work/tts-env/bm/repo')
for p in ('renderer-v2', 'renderer-v4', 'renderer-v5'): sys.path.insert(0, f'{B}/{p}')
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, os.path.join(HERE, '..'))
from synth_fixed import norm
import engine as engine_mod
from engine import Engine
OUT = f'{HERE}/20261221'; os.makedirs(OUT, exist_ok=True)
lines = json.load(open(sys.argv[1], encoding='utf-8')); voice = np.load(os.path.join(HERE, '..', 'out/2026-12-21/voice.npy'))
def pause(t, c=0.2, e=0.4): return t.replace('，', f'，{{{c}s}}').rstrip('。') + f'。{{{e}s}}'
DESC = '台灣電視新聞主播，口語自然、語氣親切，有抑揚頓挫與適度停頓，不要像機器朗讀'
V = [  # (代號, 說明, kwargs for synth, spread, 文字轉換)；timing_temperature 對此模型無效（timing_flow=False）故不用
    ('A', '現行產線設定（基準）', dict(rate=1.0), 1.0, lambda t: t),
    ('B', '語速 0.95＋逗號停 0.2 秒、句末停 0.4 秒', dict(rate=0.95), 1.0, pause),
    ('C', '音節時長變化（spread=1.45，還原真人語速起伏；預設 1.0 偏平）', dict(rate=1.0), 1.45, lambda t: t),
    ('D', '加風格描述（台灣新聞主播、口語自然、抑揚頓挫）', dict(rate=1.0, description=DESC), 1.0, lambda t: t),
    ('E', '降低後段 guidance（cfg 2.5→1.3），減少機械感／過度平整', dict(rate=1.0, cfg='linear:2.5:1.3'), 1.0, lambda t: t),
    ('F', '綜合：B＋C＋D（語速 0.95、逗號停頓、spread 1.3、風格描述）', dict(rate=0.95, description=DESC), 1.3, pause),
]
eng = Engine(device='cpu'); info = []
for code, desc, kw, tt, f in V:
    f_out = f'{OUT}/{code}.wav'
    if os.path.exists(f_out): print(code, '已存在，跳過', flush=True); continue
    eng.spread = tt
    t0 = time.time(); ys = []
    for t in lines:
        y, _ = eng.synth(f(t), voice=voice, seed=0, **kw); ys.append(y.astype('float32')); ys.append(np.zeros(int(0.35 * 16000), dtype='float32'))
    y = norm(np.concatenate(ys)); sf.write(f_out, y, 16000, subtype='PCM_16')
    info.append(dict(code=code, desc=desc, seconds=round(len(y) / 16000, 1), render_s=round(time.time() - t0))); print(code, desc, info[-1], flush=True)
    json.dump(info, open(f'{OUT}/info_{code}.json', 'w'), ensure_ascii=False)
print('DONE', flush=True)
