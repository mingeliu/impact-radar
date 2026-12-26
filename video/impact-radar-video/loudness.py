"""成品響度統一（2026-12-21 使用者定案 -24 LUFS integrated）。
實測舊成品 integrated 約 -21.2 LUFS（逐句正規化到 -24，但句間停頓使整體偏高），故在成片後量測整體響度並以線性增益校正（不壓縮、畫面不重編碼）。
用法：normalize(mp4) → (前, 後) LUFS；失敗拋例外，由呼叫端 alert 並保留原檔。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(1, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import glob, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = -24.0; TOL = 0.5; PEAK_MAX = -1.5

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

def normalize(path, target=TARGET):
    before, pk = measure(path)
    if abs(before - target) <= TOL: return before, before
    gain = target - before
    if pk is not None and pk + gain > PEAK_MAX: raise RuntimeError(f'增益 {gain:+.1f}dB 會讓峰值 {pk + gain:.1f}dBFS 超過 {PEAK_MAX}，不處理')
    tmp = path + '.norm.mp4'
    r = subprocess.run([ffmpeg(), '-y', '-v', 'error', '-i', path, '-map', '0', '-c:v', 'copy', '-af', f'volume={gain:.2f}dB', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', tmp],
                       capture_output=True, text=True, timeout=900)
    if r.returncode: raise RuntimeError('ffmpeg 失敗: ' + r.stderr[-200:])
    after, _ = measure(tmp)
    if abs(after - target) > 1.0: os.remove(tmp); raise RuntimeError(f'校正後仍為 {after:.1f} LUFS')
    os.replace(tmp, path); return before, after

if __name__ == '__main__':
    for p in sys.argv[1:]: print(p, '%.1f → %.1f LUFS' % normalize(p))
