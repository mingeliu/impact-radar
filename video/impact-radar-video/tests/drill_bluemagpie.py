"""BlueMagpie 退路演練（不發布）：讓 BV2 指令刻意失敗，走 pipeline.synth_fixed 的真實退路。用法: python3 -I tests/drill_bluemagpie.py SCRIPT.json [句數]"""
import json, os, shutil, sys, time, wave
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
import pipeline as P, voice_engine
voice_engine.bv2_cmd = lambda *a, **k: ['false']                      # 只在本程序內讓 BV2 失敗
P.alert = lambda where, msg: print('[ALERT-DRILL]', msg, flush=True)   # 不寫正式 alerts.log
P.CFG['synth_timeout'] = 6 * 3600
lines = json.load(open(sys.argv[1], encoding='utf-8'))['speech']; n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
lines = lines[1:1 + n]; wd = f'{H}/out/dryrun-bluemagpie'; shutil.rmtree(wd, ignore_errors=True); os.makedirs(wd)
t = time.time(); P.synth_fixed(list(lines), wd); el = time.time() - t
audio = sum((lambda w: w.getnframes() / w.getframerate())(wave.open(f'{wd}/wav/{k:04d}.wav')) for k in range(n))
print(f'RESULT 句數 {n} 耗時 {el:.0f}s 音訊 {audio:.1f}s 引擎 {json.load(open(wd + "/voice_used.json"))["engine"]} 每句 {el / n:.0f}s')
