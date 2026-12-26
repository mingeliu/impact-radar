"""單句 TTS 異常偵測（2026-12-23，新趨勢線用；粗指標，非聲紋模型）。
check(wav_path) -> dict(flag, f0_out, max_spec, long_pause, reasons)
 - f0_out：有聲幀偏離該句 F0 中位 >10 半音的幀數（排除句首 0.3 s 起音與句尾 0.2 s）；>=6 視為 F0 飄/跳
 - max_spec：1.5 s 窗（步 0.75 s，排除首窗）長期頻譜對整句的 RMS 距離(dB)；>=10 視為音色漂移
 - long_pause：句內 >=0.9 s 的靜音（標點正常停頓約 0.3–0.55 s）
閾值依 2026-12-23 前 4 句實測：rate 1.0/1.02 全不觸發、rate 1.05 四句 F0 觸發。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import numpy as np, soundfile as sf
from scipy.signal import resample_poly, stft
F0_OUT_MAX = 6; SPEC_MAX = 10.0; PAUSE_MAX = 0.9
def _ltas(y, sr, nb=24):
    f, t, Z = stft(y, sr, nperseg=1024); P = (abs(Z) ** 2).mean(1)
    e = np.geomspace(100, min(8000, sr / 2 - 1), nb + 1)
    b = np.array([10 * np.log10(P[(f >= a) & (f < c)].mean() + 1e-12) for a, c in zip(e[:-1], e[1:])]); return b - b.mean()
def check(path):
    y, sr = sf.read(path); y = y if y.ndim == 1 else y[:, 0]
    y16 = resample_poly(y, 16000, sr) if sr != 16000 else y; N, H = 1024, 160; lo, hi = 40, 228
    pk = np.abs(y16).max() + 1e-9; T = []; R = []; F = []
    for i in range(0, len(y16) - N, H):
        x = y16[i:i + N]; r = np.sqrt((x ** 2).mean()); T.append(i / 16000); R.append(r)
        if r < 0.02 * pk: F.append(np.nan); continue
        x = x - x.mean(); ac = np.correlate(x, x, 'full')[N - 1:]; ac /= ac[0] + 1e-12; k = lo + np.argmax(ac[lo:hi])
        F.append(16000 / k if ac[k] > 0.6 else np.nan)
    T, R, F = map(np.array, (T, R, F)); dur = len(y16) / 16000
    med = np.nanmedian(F) if np.isfinite(F).any() else 0
    st = 12 * np.log2(F / med) if med else F
    f0_out = int(sum(1 for j in range(len(F)) if np.isfinite(st[j]) and abs(st[j]) > 10 and 0.3 < T[j] < dur - 0.2))
    L = _ltas(y, sr); w = int(1.5 * sr); ms = 0.0
    for a in range(int(0.75 * sr), len(y) - w, w // 2): ms = max(ms, float(np.sqrt(((_ltas(y[a:a + w], sr) - L) ** 2).mean())))
    sil = R < 0.02 * pk; lp = 0.0; s = None
    for j, v in enumerate(sil):
        if v and s is None: s = j
        if not v and s is not None:
            if T[s] > 0.2: lp = max(lp, (j - s) * 0.01)
            s = None
    reasons = [n for n, c in (('f0', f0_out >= F0_OUT_MAX), ('spec', ms >= SPEC_MAX), ('pause', lp >= PAUSE_MAX)) if c]
    return dict(flag=bool(reasons), f0_out=f0_out, max_spec=round(ms, 2), long_pause=round(lp, 2), reasons=reasons)
if __name__ == '__main__':
    import sys
    for p in sys.argv[1:]: print(p, check(p))
