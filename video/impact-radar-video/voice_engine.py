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

# ---- AI 揭露文字隨「實際使用的引擎」產生（2026-12-25；原本寫死 BlueMagpie，12-25 起男聲後與事實不符）----
LABEL = {'bv2': 'BertVITS2pp TTS，參考音色由 BlueMagpie 合成', 'bluemagpie': 'BlueMagpie TTS'}
_PAT = None
def mark_used(wd, eng):
    """記錄這次實際產出旁白的引擎（bv2／bluemagpie）到 wd/voice_used.json。"""
    json.dump(dict(engine=eng, at=datetime.datetime.now().isoformat(timespec='seconds')), open(os.path.join(wd, 'voice_used.json'), 'w'))
def disclosure(eng): return f'旁白為 AI 合成語音（{LABEL[eng]}）'
def fix_text(s, eng):
    import re
    return re.sub(r'旁白為 AI 合成語音（[^）]*）', disclosure(eng), s)
def fix_meta(meta_path, eng):
    """把 meta.json 說明欄的揭露句換成實際引擎；回傳是否有改。"""
    m = json.load(open(meta_path, encoding='utf-8')); d = m.get('description', ''); n = fix_text(d, eng)
    if n == d: return False
    m['description'] = n; json.dump(m, open(meta_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); return True
