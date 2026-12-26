#!/usr/bin/env python3
"""固定音色配音 worker（2026-12-20 使用者核准 A 版；用 BlueMagpie venv6 python 跑，由 pipeline.synth_fixed 呼叫）。
第 0 句自建 anchor voice 並存成 OUTDIR 上層的 voice.npy，其後各句沿用同一 voice、rate=1.0、seed=0；每句輸出前做響度正規化(-24 LUFS、peak<=-3 dBFS)。
用法: synth_fixed.py LINES.txt OUTDIR START [VOICE.npy]  輸出 OUTDIR/NNNN.wav（NNNN 為本次起算的相對序號）。任一句例外 → 非 0 結束（已完成的句保留）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(3, 4))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os
B = os.path.expanduser('~/work/tts-env/bm/repo')
for p in ('renderer-v2', 'renderer-v4', 'renderer-v5'): sys.path.insert(0, f'{B}/{p}')
import numpy as np, soundfile as sf
from scipy import signal
def lufs(x, sr=16000):  # BS.1770 K-weighting 近似（同 analysis/voice_analyze.py）
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = np.tan(np.pi * f0 / sr); Vh = 10 ** (G / 20); Vb = Vh ** 0.4996667741545416; a0 = 1 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]; a1 = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    f0, Q = 38.13547087602444, 0.5003270373238773; K = np.tan(np.pi * f0 / sr); a0 = 1 + K / Q + K * K
    y = signal.lfilter([1, -2, 1], [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0], signal.lfilter(b1, a1, x))
    n = int(0.4 * sr); st = int(0.1 * sr)
    z = np.array([np.mean(y[i:i + n] ** 2) for i in range(0, len(y) - n, st)])
    if not len(z): return None
    l = -0.691 + 10 * np.log10(z + 1e-12); z = z[l > -70]
    if not len(z): return None
    g = -0.691 + 10 * np.log10(z.mean()); z = z[(-0.691 + 10 * np.log10(z + 1e-12)) > g - 10]
    return float(-0.691 + 10 * np.log10(z.mean() + 1e-12)) if len(z) else None
def norm(x):
    l = lufs(x)
    if l is None: return x
    y = x * 10 ** ((-24 - l) / 20); pk = np.abs(y).max(); lim = 10 ** (-3 / 20)
    return y * (lim / pk) if pk > lim else y
if __name__ == '__main__':
    lines = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]; out = sys.argv[2]; start = int(sys.argv[3]); vp = sys.argv[4] if len(sys.argv) > 4 else None
    from engine import Engine
    os.makedirs(out, exist_ok=True); eng = Engine(device='cpu'); v = np.load(vp) if vp else None
    RATE = min(1.05, max(0.9, float(os.environ.get('SYNTH_RATE', '1.0'))))   # 2026-12-23：只有新趨勢線以環境變數加快（1.05）；晨報不設＝1.0；上限 1.05（1.08 曾出現異常）
    QC = os.environ.get('SYNTH_QC') == '1'; QC_RETRY_TOTAL = int(os.environ.get('SYNTH_QC_RETRY_TOTAL', '8')); retried = 0
    if QC:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        try: from tts_qc import check
        except Exception as e: print('qc 不可用，略過:', e, flush=True); QC = False
    for k, t in enumerate(lines):
        if v is None:
            y, info = eng.synth(t, seed=0, rate=RATE); v = info['voice']; np.save(os.path.join(os.path.dirname(os.path.abspath(out)), 'voice.npy'), v)
            sf.write(f'{out}/{k:04d}.wav', norm(y.astype('float32')), 16000, subtype='PCM_16')
        elif not QC: y, _ = eng.synth(t, voice=v, seed=0, rate=RATE); sf.write(f'{out}/{k:04d}.wav', norm(y.astype('float32')), 16000, subtype='PCM_16')
        else:   # 異常偵測＋重合成（2026-12-23）：依序試 (seed0,RATE)→(seed1,RATE)→(seed0,1.0)→(seed1,1.0)；最多 4 次、全 run 重合成總上限 QC_RETRY_TOTAL；皆異常則取分數最低者（退路＝不擋產線）
            best = None
            for n, (sd, rt) in enumerate(((0, RATE), (1, RATE), (0, 1.0), (1, 1.0))):
                if n and (retried >= QC_RETRY_TOTAL or (rt == RATE and RATE == 1.0)): break
                if n: retried += 1
                y, _ = eng.synth(t, voice=v, seed=sd, rate=rt); tp = f'{out}/{k:04d}.try{n}.wav'; sf.write(tp, norm(y.astype('float32')), 16000, subtype='PCM_16')
                try: q = check(tp)
                except Exception as e: q = dict(flag=False, f0_out=0, max_spec=0, long_pause=0, reasons=['qc_error:' + str(e)[:60]])
                print('qc', start + k, f'try{n} seed={sd} rate={rt}', q, flush=True)
                key = (q['flag'], q['f0_out'], q['max_spec'])
                if best is None or key < best[0]: best = (key, tp, n)
                if not q['flag']: break
            os.replace(best[1], f'{out}/{k:04d}.wav')
            for n in range(4):
                try: os.remove(f'{out}/{k:04d}.try{n}.wav')
                except OSError: pass
            if best[0][0]: print('qc WARN line', start + k, '重合成後仍異常，採用最佳', flush=True)
        print('line', start + k, flush=True)
