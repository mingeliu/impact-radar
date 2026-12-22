#!/usr/bin/env python3
"""usage: run.py VOICE LINE_INDEX OUT.wav —— 跑 tts-cli（systemd scope 記憶體護欄 4G），印出 wall 秒數與子行程峰值 RSS。"""
import json, os, resource, subprocess, sys, time
B = os.path.expanduser('~/work/tts-env/breezy'); voice, idx, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
text = json.load(open(os.environ.get('LINES_JSON', 'ab_lines.json'), encoding='utf-8'))[idx]
env = dict(os.environ, LD_LIBRARY_PATH=f'{B}/src/build/ttsbackbone:{B}/src/build/ggml/src:{B}/src/build')
cmd = ['systemd-run', '--user', '--scope', '--quiet', '-p', 'MemoryMax=4G', '-p', 'MemorySwapMax=0', f'{B}/src/build/tts-cli', 'synthesize',
       '--backbone', f'{B}/model/breezyvoice-lm-f16.gguf', '--model', f'{B}/model/breezyvoice-codec-q8_0.gguf', '--voice', voice, '--seed', '0', '--n-threads', '2', '--text', text, '--output', out]
t0 = time.time(); r = subprocess.run(cmd, env=env, capture_output=True, text=True); w = time.time() - t0
print(json.dumps(dict(voice=voice, line=idx, rc=r.returncode, wall_s=round(w, 1), maxrss_mb=round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024), out=out)), flush=True)
if r.returncode: print(r.stderr[-400:])
