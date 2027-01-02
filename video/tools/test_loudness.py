#!/usr/bin/env python3
"""響度統一測試（合成音訊，不需素材）：高峰值因數的小聲音訊 → loudness.TARGET 且真峰值不超標；已達標不重編碼。"""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.expanduser('~/work/impact-radar-video')); argv, sys.argv = sys.argv, ['x']
import loudness as L
T = tempfile.mkdtemp(prefix='loudness-'); fails = []
def check(name, ok, info=''):
    print('PASS' if ok else 'FAIL', name, info); ok or fails.append(name)
v = f'{T}/a.mp4'   # 底噪般的語音電平＋每秒一個短尖峰（單純加增益會爆峰）
subprocess.run([L.ffmpeg(), '-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:size=64x64:rate=5:duration=8', '-f', 'lavfi', '-i',
                'aevalsrc=0.09*sin(2*PI*300*t)+0.6*sin(2*PI*1200*t)*lt(mod(t\\,1)\\,0.01):s=48000:d=8', '-shortest', v], check=True)
b, a = L.normalize(v); i, tp = L.measure(v)
check('拉到目標響度', abs(i - L.TARGET) <= L.TOL + 0.1, f'{b} → {i}')
check('真峰值不超標', tp <= L.PEAK_MAX, f'{tp}')
m = os.path.getmtime(v); L.normalize(v); check('已達標不重編碼', os.path.getmtime(v) == m)
print(f'暫存目錄保留：{T}'); sys.exit(1 if fails else 0)
