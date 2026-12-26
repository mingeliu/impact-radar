#!/usr/bin/env python3
"""BertVITS2pp 男聲克隆配音 worker（2026-12-24 使用者核准換男聲；權重 MIT，作者回覆見 docs/STATUS.md）。
介面同 synth_fixed.py：synth_bv2.py LINES.txt OUTDIR START [VOICE]（VOICE 忽略，音色固定為參考音檔）→ OUTDIR/NNNN.wav（16 kHz 單聲道，-24 LUFS、peak<=-3 dBFS）。
用 ~/work/tts-env/bertvits2pp/venv 的 python、cwd=repo 執行（HF_HUB_OFFLINE=1）。每句：合成(max_chars=48、length_scale=0.67)→去直流＋15/40ms 淡入出→重取樣 16k→正規化。
QC（BV2_QC=1）：tts_qc.check 旗標則換 torch seed 重合成（每句最多 3 次、全 run 上限 BV2_QC_RETRY_TOTAL），皆異常取最佳；任何例外 → 非 0 結束（由呼叫端退回 BlueMagpie）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(3, 3))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
ROOT = os.path.expanduser('~/work/tts-env/bertvits2pp')
import torch; torch.set_num_threads(2)
import numpy as np, soundfile as sf, torchaudio
def _load(src, *a, **k):
    d, sr = sf.read(src, dtype='float32', always_2d=True); return torch.from_numpy(d.T.copy()), sr
def _save(path, wav, sr, *a, **k): sf.write(path, wav.numpy().T, sr, subtype='PCM_16')
torchaudio.load, torchaudio.save = _load, _save      # 本機無 ffmpeg 共享庫：只換 I/O
from scipy.signal import resample_poly
from synth_fixed import lufs
CKPT = f'{ROOT}/repo/pretrained/BertVITS2pp/checkpoint.pt'; REF = os.environ.get('BV2_REF', f'{ROOT}/male/ref_m1_s0.wav')   # BV2_REF 可換參考音檔（女聲試點用；預設＝男聲）
LS = float(os.environ.get('BV2_LENGTH_SCALE', '0.67'))
_E = os.environ.get   # 韻律旋鈕（2026-12-24 試點；預設值＝A 版（2026-12-24 使用者定案：max_chars48、句停頓0.3、逗號停頓0.15）；舊值 30／0.2／0.1）
SYN = dict(max_chars=int(_E('BV2_MAX_CHARS', '48')), sentence_pause=float(_E('BV2_SENT_PAUSE', '0.3')), clause_pause=float(_E('BV2_CLAUSE_PAUSE', '0.15')),
           noise_scale=float(_E('BV2_NOISE_SCALE', '0.6')), noise_scale_w=float(_E('BV2_NOISE_W', '0.8')), sdp_ratio=float(_E('BV2_SDP', '0.5')))
def finish(w, sr):
    w = np.asarray(w, dtype='float64').reshape(-1); w = w - w.mean()
    fi, fo = int(sr * .015), int(sr * .04); w[:fi] *= np.linspace(0, 1, fi); w[-fo:] *= np.linspace(1, 0, fo)
    y = resample_poly(w, 16000, sr).astype('float32') if sr != 16000 else w.astype('float32')
    l = lufs(y, 16000)
    if l is not None:
        y = y * 10 ** ((-24 - l) / 20); pk = np.abs(y).max(); lim = 10 ** (-3 / 20)
        if pk > lim: y = y * (lim / pk)
    return y
if __name__ == '__main__':
    lines = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]; out = os.path.abspath(sys.argv[2]); start = int(sys.argv[3])
    os.makedirs(out, exist_ok=True); os.chdir(f'{ROOT}/repo'); sys.path.insert(0, '.')
    from wrappers.inference import BertVITS2ppInference
    eng = BertVITS2ppInference(CKPT)
    QC = os.environ.get('BV2_QC', '1') == '1'; CAP = int(os.environ.get('BV2_QC_RETRY_TOTAL', '3')); used = 0
    if QC:
        from tts_qc import check
    for k, t in enumerate(lines):
        best = None
        for n in range(4):
            if n and (used >= CAP or not QC): break
            if n: used += 1
            torch.manual_seed(1000 * n + 7)
            wave, sr = eng.synthesize(t, speaker_id=0, language='auto', exclude_languages=['ja', 'ko'], reference_audio=[REF], length_scale=LS, **SYN)
            y = finish(wave.detach().cpu().numpy(), sr); p = f'{out}/{k:04d}.try{n}.wav'; sf.write(p, y, 16000, subtype='PCM_16')
            if not QC: best = ((False, 0, 0), p); break
            try: q = check(p)
            except Exception as e: q = dict(flag=False, f0_out=0, max_spec=0, long_pause=0, reasons=['qc_error:' + str(e)[:60]])
            print('qc', start + k, f'try{n}', q, flush=True)
            key = (q['flag'], q['f0_out'], q['max_spec'])
            if best is None or key < best[0]: best = (key, p)
            if not q['flag']: break
        os.replace(best[1], f'{out}/{k:04d}.wav')
        for n in range(4):
            try: os.remove(f'{out}/{k:04d}.try{n}.wav')
            except OSError: pass
        if best[0][0]: print('qc WARN line', start + k, '重合成後仍異常，採用最佳', flush=True)
        print('line', start + k, flush=True)
