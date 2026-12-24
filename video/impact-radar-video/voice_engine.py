"""配音引擎選擇（2026-12-24）：voice_engine.json = {"engine": "bertvits2pp"|"bluemagpie", "effective_from": "YYYY-MM-DD"}。
engine()→'bv2' 或 'bluemagpie'；回滾＝把 json 的 engine 改 bluemagpie（或刪檔）。晨報與新趨勢共用。"""
import json, os, datetime
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voice_engine.json')
BV2_PY = os.path.expanduser('~/work/tts-env/bertvits2pp/venv/bin/python')
def engine(today=None):
    f = os.environ.get('VOICE_ENGINE_FORCE')   # 試點／回滾用：bv2 或 bluemagpie
    if f in ('bv2', 'bluemagpie'): return f
    try: c = json.load(open(P))
    except Exception: return 'bluemagpie'
    today = today or datetime.date.today().isoformat()
    return 'bv2' if c.get('engine') == 'bertvits2pp' and today >= c.get('effective_from', '9999') and os.path.exists(BV2_PY) else 'bluemagpie'
def bv2_cmd(lines_file, outdir, start, env_extra=()):
    """回傳 BV2 worker 的 systemd-run 指令（記憶體護欄 6G，無 swap）。"""
    return ['systemd-run', '--user', '--scope', '--quiet', '--setenv=HF_HUB_OFFLINE=1', '--setenv=OMP_NUM_THREADS=2', '--setenv=PYTHONUNBUFFERED=1', *env_extra,
            '-p', 'MemoryMax=6G', '-p', 'MemorySwapMax=0', BV2_PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'synth_bv2.py'), lines_file, outdir, str(start)]
