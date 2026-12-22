"""BreezyVoice 試聽檔後處理：兩句串接（句間 0.35 秒）→ 量整體響度 → 線性增益到 -24 LUFS → 輸出 wav＋mp3。用 BlueMagpie venv6 python（有 soundfile）跑。"""
import os, subprocess, sys, re
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video')); import loudness
D = os.path.expanduser('~/work/impact-radar-video/ab_test/20261221-breezy'); FF = loudness.ffmpeg()
for v in ('zh_female', 'zh_male'):
    ys = []; sr0 = None
    for i in (0, 1):
        y, sr = sf.read(f'{D}/raw_{v}_{i}.wav', dtype='float32'); sr0 = sr0 or sr; y = y if y.ndim == 1 else y.mean(1); ys += [y, np.zeros(int(0.35 * sr), 'float32')]
    cat = f'{D}/cat_{v}.wav'; sf.write(cat, np.concatenate(ys), sr0, subtype='FLOAT')
    before, _ = loudness.measure(cat); gain = -24.0 - before; out = f'{D}/breezy_{v}.wav'
    for _ in range(4):   # 增益後加 limiter（-1 dBFS），再依實測補償增益（男聲動態大，需要限幅才到得了 -24）
        subprocess.run([FF, '-v', 'error', '-y', '-i', cat, '-af', f'volume={gain:.2f}dB,alimiter=limit=0.89:attack=3:release=50:level=false', '-c:a', 'pcm_s16le', out], check=True)
        after, pk2 = loudness.measure(out)
        if abs(after + 24.0) <= 0.3: break
        gain += (-24.0 - after)
    subprocess.run([FF, '-v', 'error', '-y', '-i', out, '-codec:a', 'libmp3lame', '-b:a', '160k', f'{D}/breezy_{v}.mp3'], check=True)
    print(v, f'sr={sr0} dur={sum(len(y) for y in ys)/sr0:.1f}s  {before:.1f} -> {after:.1f} LUFS  peak {pk2} dBFS')
