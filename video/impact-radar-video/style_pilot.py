#!/usr/bin/env python3
"""風格試點（不發布、不寫 state/marker、不寫正式 log）。
用法: style_pilot.py SRC_DIR DATE OUT_ROOT SID... [--build-only]
SRC_DIR 需有 04_final.txt、lines.txt、wav/；輸出 OUT_ROOT/SID/{video.mp4,s<SID>/index.html}、OUT_ROOT/metrics.json"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--build-only'}, pos=(0, 99))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import glob, json, os, shutil, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pipeline as P, loudness, style_themes, opusvideo

args = [a for a in sys.argv[1:] if not a.startswith('--')]; only_build = '--build-only' in sys.argv
src, date, root, sids = args[0], args[1], os.path.abspath(args[2]), args[3:]
os.makedirs(root, exist_ok=True)
def plog(msg, f='pilot.log'): print(msg, flush=True); open(f'{root}/{f}', 'a').write(msg + '\n')
P.log = plog; P.alert = lambda d, m: plog(f'[ALERT] {d} {m}')
def avail(): return int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1]) // 1024

def tag(sid): return 'opus' if sid == '01' else f's{sid}'   # 01＝現行 opuscar，不在主題層
def watch(sid, stop, res):
    u = os.getuid(); pat = f'/sys/fs/cgroup/user.slice/user-{u}.slice/user@{u}.service/*/hfrender-{tag(sid)}-*.scope/memory.peak'
    while not stop.is_set():
        for f in glob.glob(pat):
            try: res['peak'] = max(res.get('peak', 0), int(open(f).read()) // 1048576)
            except OSError: pass
        res['min_avail'] = min(res.get('min_avail', 10**9), avail()); stop.wait(1)

mf = f'{root}/metrics.json'; M = json.load(open(mf)) if os.path.exists(mf) else {}
lines = [l.strip() for l in open(f'{src}/lines.txt', encoding='utf-8') if l.strip()]
final = open(f'{src}/04_final.txt', encoding='utf-8').read()
for sid in sids:
    wd = f'{root}/{sid}'; os.makedirs(wd, exist_ok=True)
    shutil.copyfile(f'{src}/04_final.txt', f'{wd}/04_final.txt'); shutil.rmtree(f'{wd}/wav', ignore_errors=True); shutil.copytree(f'{src}/wav', f'{wd}/wav')
    if only_build:
        mod = opusvideo if sid == '01' else None; hd = f'{wd}/s{sid}'; shutil.rmtree(hd, ignore_errors=True)
        a = (lines, f'{wd}/wav', date, final, hd, f"{P.CFG['hf_dir']}/assets")
        plog(f'{sid} build {mod.build(*a) if mod else style_themes.build(sid, *a):.1f}s'); continue
    if avail() < 5000: raise SystemExit(f'可用記憶體 {avail()}MB < 5000MB，不渲染')
    res, stop = {}, threading.Event(); th = threading.Thread(target=watch, args=(sid, stop, res)); th.start()
    t0 = time.time()
    try: P.make_hf(wd, lines, date, f'{wd}/video.mp4', tag(sid))
    finally: stop.set(); th.join()
    secs = round(time.time() - t0); b4, af = loudness.normalize(f'{wd}/video.mp4'); i, pk = loudness.measure(f'{wd}/video.mp4')
    import subprocess
    pr = json.loads(subprocess.run([f"{P.CFG['hf_ffbin']}/ffprobe", '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-of', 'json', f'{wd}/video.mp4'], capture_output=True, text=True).stdout)['streams']
    v = next(s for s in pr if s['codec_type'] == 'video'); a = next(s for s in pr if s['codec_type'] == 'audio')
    M[sid] = dict(width=v['width'], height=v['height'], video_s=float(v['duration']), audio_s=float(a['duration']), lufs=i, peak_dbfs=pk, render_s=secs,
                  mem_peak_mb=res.get('peak'), sys_min_avail_mb=res.get('min_avail'))
    plog(f'{sid} {M[sid]}'); json.dump(M, open(mf, 'w'), indent=1)
