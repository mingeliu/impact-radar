"""成品響度統一（2027-01-02 使用者要求調高語音：-14 LUFS integrated、真峰值 ≤ -1 dBTP；取代 2026-12-21 的 -24 與 12-26 的 -16）。
整體增益＋真峰值限幅（4 倍超取樣的 alimiter，只壓超過門檻的峰值）；畫面不重編碼。成片只有旁白一軌，沒有背景音樂。
用法：normalize(mp4) → (前, 後) LUFS（原地改寫）；master(src, dst) → (LUFS, 真峰值)。失敗拋例外，由呼叫端 alert 並保留原檔。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import glob, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = -14.0; TOL = 0.5; PEAK_MAX = -1.0   # PEAK_MAX：成品真峰值上限（post_check 同值）

def ffmpeg():
    for p in glob.glob(f'{HERE}/venv/lib/python*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*') + ['/usr/bin/ffmpeg']:
        if os.path.exists(p): return p
    raise RuntimeError('找不到 ffmpeg')

def measure(path):
    """回傳 (integrated LUFS, true peak dBFS)。"""
    r = subprocess.run([ffmpeg(), '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True, timeout=600)
    s = r.stderr.split('Summary:')[-1]
    i = re.search(r'I:\s+(-?[\d.]+) LUFS', s); p = re.search(r'Peak:\s+(-?[\d.]+) dBFS', s)
    if not i: raise RuntimeError('量不到響度: ' + r.stderr[-200:])
    return float(i.group(1)), (float(p.group(1)) if p else None)

def master(src, dst, target=TARGET):
    """src → dst：響度拉到 target（±TOL）且真峰值 ≤ PEAK_MAX。限幅會吃掉一點響度、AAC 編碼會讓峰值回彈，故量測後修正重做。"""
    before, _ = measure(src)
    gain, ceil = target - before, -2.0
    for _try in range(5):
        af = f'volume={gain:.2f}dB,aresample=192000,alimiter=limit={10 ** (ceil / 20):.4f}:attack=5:release=50:level=false,aresample=48000'
        r = subprocess.run([ffmpeg(), '-y', '-v', 'error', '-i', src, '-map', '0', '-c:v', 'copy', '-af', af, '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', dst],
                           capture_output=True, text=True, timeout=900)
        if r.returncode: raise RuntimeError('ffmpeg 失敗: ' + r.stderr[-200:])
        after, pk = measure(dst)
        hot = pk is not None and pk > PEAK_MAX
        if abs(after - target) <= TOL and not hot: return after, pk
        if hot: ceil -= pk - PEAK_MAX + 0.2
        gain += target - after
    os.remove(dst); raise RuntimeError(f'校正後仍為 {after:.1f} LUFS／真峰值 {pk} dBFS')

def normalize(path, target=TARGET):
    before, pk = measure(path)
    if abs(before - target) <= TOL and (pk is None or pk <= PEAK_MAX): return before, before
    tmp = path + '.norm.mp4'
    after, _ = master(path, tmp, target)
    os.replace(tmp, path); return before, after

if __name__ == '__main__':
    for p in sys.argv[1:]: print(p, '%.1f → %.1f LUFS' % normalize(p))
