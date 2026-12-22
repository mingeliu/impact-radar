"""BreezyVoice 後處理 v2（2026-12-21）：頭尾修剪（去頭部爆音、尾端底噪）＋淡入淡出、音高微升版、統一 -24 LUFS。
用 BlueMagpie venv6 python 跑（soundfile／numpy），變調與響度用 ffmpeg（rubberband、ebur128、alimiter）。
用法: post_breezy2.py OUTDIR TAG RAW1.wav RAW2.wav ...   → OUTDIR/TAG_orig.wav、TAG_p1.wav、TAG_p2.wav、TAG_p2f.wav（及 mp3）"""
import os, subprocess, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video')); import loudness
FF = loudness.ffmpeg()

def rms(y, sr, ms):
    n = int(sr * ms / 1000); return np.array([np.sqrt((y[i:i + n] ** 2).mean()) for i in range(0, len(y) - n, n)]), n

def trim(y, sr):
    """回傳 (修剪後, 說明)。頭部爆音：前 150ms 內有 >0.5 的短暫尖峰、其後立即回到安靜 → 該段歸零；再依能量找語音起訖，前留 60ms、後留 150ms，淡入 15ms／淡出 100ms。"""
    y = y.copy(); note = []
    head = np.abs(y[:int(0.15 * sr)])
    if head.max() > 0.5:
        idx = np.where(np.abs(y[:int(0.06 * sr)]) > 0.2)[0]
        end = int(idx.max()) + int(0.004 * sr) if len(idx) else 0
        after = np.sqrt((y[end:end + int(0.02 * sr)] ** 2).mean()) if end else 1
        if end and after < 0.1: y[:end] = 0; note.append(f'去頭部爆音 {end/sr*1000:.0f}ms')
    e, n = rms(y, sr, 10); thr = 0.02
    act = e > 0.02; runs = []; i = 0                      # 活動段（10ms 為單位）
    while i < len(act):
        if act[i]:
            j = i
            while j < len(act) and act[j]: j += 1
            runs.append((i, j)); i = j
        else: i += 1
    if len(runs) >= 2:                                    # 尾端爆音：最後一段很短（<=80ms）且前面有 >=80ms 空檔 → 歸零
        (a0, a1), (b0, b1) = runs[-2], runs[-1]
        if b1 - b0 <= 8 and b0 - a1 >= 8: y[b0 * n:] = 0; note.append(f'去尾端爆音 {(len(y)-b0*n)/sr*1000:.0f}ms'); e, n = rms(y, sr, 10)
    on = int(np.argmax(e > thr)); off = len(e) - int(np.argmax(e[::-1] > 0.015))
    a = max(0, on * n - int(0.06 * sr)); b = min(len(y), off * n + int(0.15 * sr)); y = y[a:b]
    fi, fo = int(0.015 * sr), int(0.10 * sr)
    y[:fi] *= np.sin(np.linspace(0, np.pi / 2, fi)) ** 2; y[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
    note.append(f'修剪頭 {a/sr*1000:.0f}ms／尾 {(len(e)*n-b)/sr*1000 if False else 0:.0f}'.replace('／尾 0', '') if False else f'頭切 {a/sr*1000:.0f}ms、尾留 150ms')
    return y, '；'.join(note)

def main():
    out, tag, raws = sys.argv[1], sys.argv[2], sys.argv[3:]; os.makedirs(out, exist_ok=True)
    ys = []; sr0 = None
    for r in raws:
        y, sr = sf.read(r, dtype='float32'); sr0 = sr0 or sr; y = y if y.ndim == 1 else y.mean(1); t, note = trim(y, sr); print(os.path.basename(r), note, f'{len(y)/sr:.2f}s -> {len(t)/sr:.2f}s'); ys += [t, np.zeros(int(0.35 * sr), 'float32')]
    cat = f'{out}/{tag}_cat.wav'; sf.write(cat, np.concatenate(ys[:-1]), sr0, subtype='FLOAT')
    variants = [('orig', None), ('p1', 'pitch=1.0595'), ('p2', 'pitch=1.1225'), ('p2f', 'pitch=1.1225:formant=preserved')]
    for name, rb in variants:
        src = cat
        if rb:
            src = f'{out}/{tag}_{name}_pre.wav'; subprocess.run([FF, '-v', 'error', '-y', '-i', cat, '-af', f'rubberband={rb}', '-c:a', 'pcm_f32le', src], check=True)
        before, _ = loudness.measure(src); gain = -24.0 - before; w = f'{out}/{tag}_{name}.wav'
        for _ in range(4):
            subprocess.run([FF, '-v', 'error', '-y', '-i', src, '-af', f'volume={gain:.2f}dB,alimiter=limit=0.89:attack=3:release=50:level=false', '-c:a', 'pcm_s16le', w], check=True)
            after, _ = loudness.measure(w)
            if abs(after + 24.0) <= 0.3: break
            gain += -24.0 - after
        subprocess.run([FF, '-v', 'error', '-y', '-i', w, '-codec:a', 'libmp3lame', '-b:a', '160k', f'{out}/{tag}_{name}.mp3'], check=True)
        y, sr = sf.read(w, dtype='float32'); h = np.abs(y[:int(0.1 * sr)]).max(); t = np.abs(y[-int(0.05 * sr):]).max()
        print(f'{tag}_{name}: {len(y)/sr:.1f}s {after:.1f} LUFS sample-peak {20*np.log10(np.abs(y).max()):.1f}dBFS 頭100ms峰值 {h:.3f} 尾50ms峰值 {t:.4f}')
        if rb: os.remove(src)
main()
