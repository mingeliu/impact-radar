#!/usr/bin/env python3 -I
"""【新趨勢影音專用副本；與每日影音 fb_video.py 完全獨立：遠端腳本 fb_trend_publish.py、staging 目錄以 DATE-trend 為 key，不碰每日影音的檔案與 marker】本機轉發器：把影片+meta 送到 hermes staging，並在 hermes 端執行 fb_video_publish.py（Page token 永遠只在 hermes）。
預設 dry-run。真發需同時: config.json fb_mode=publish、env FB_VIDEO_CONFIRM=yes-publish、參數 --publish（使用者核准前不啟用）。
用法: fb_video.py DATE [--publish]"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--publish'}, pos=(1, 1), pos_re=[_g.DATE])   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, os, json, re, glob, subprocess
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__)); H = 'HERMES_USER@HERMES_HOST'; RD = 'video_publish'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', H]
def log(m):
    l = f"{datetime.now():%F %T} [fb] {m}"; print(l); open(f'{HERE}/logs/pipeline.log', 'a').write(l + '\n')
def probe(video):
    ff = os.path.expanduser('~/.local/hf-bin/ffmpeg')
    e = subprocess.run([ff, '-i', video], capture_output=True, text=True).stderr
    d = re.search(r'Duration: (\d+):(\d+):([\d.]+)', e); v = re.search(r'Video: .*?(\d{3,4})x(\d{3,4})', e)
    return dict(duration=round(int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), 1), w=int(v[1]), h=int(v[2]))
def main():
    date = sys.argv[1]; cfg = json.load(open(f'{HERE}/config.json'))
    publish = '--publish' in sys.argv and cfg.get('fb_mode') == 'publish' and os.environ.get('FB_VIDEO_CONFIRM') == 'yes-publish'
    vm = f'{HERE}/state/{date}.video.json'
    if not os.path.exists(vm): log(f'{date} 無影片 marker，跳過'); return 0
    video = json.load(open(vm))['video']; meta = json.load(open(f'{HERE}/out/{date}/meta.json', encoding='utf-8')); meta['spec'] = probe(video)
    ym = f'{HERE}/state/{date}.yt.json'
    if os.path.exists(ym): meta['yt_url'] = 'https://youtu.be/' + json.load(open(ym))['id']
    try:   # 2026-12-26：FB 長說明（無連結）＋首則留言（連結放這裡，含 UTM）；失敗退回舊版（hermes 端會用舊 caption／連結貼文）
        sys.path.insert(0, os.path.expanduser('~/work/social-publish')); import platform_copy
        meta['fb_caption'] = platform_copy.fb_caption(meta, date); meta['fb_comment'] = platform_copy.fb_comment(meta, date, meta.get('yt_url'))
    except Exception as e: log(f'fb 新版文案略過，退回舊版: {type(e).__name__}: {e}')
    st = f'{RD}/staging/{date}'
    subprocess.run(SSH + [f'mkdir -p {st}'], check=True, timeout=60)
    json.dump(meta, open(f'{HERE}/out/{date}/meta_fb.json', 'w', encoding='utf-8'), ensure_ascii=False)
    for src, dst in ((video, 'video.mp4'), (f'{HERE}/out/{date}/meta_fb.json', 'meta.json'), (f'{HERE}/fb_trend_publish.py', '../../fb_trend_publish.py')):
        subprocess.run(['scp', '-q', '-o', 'BatchMode=yes', src, f'{H}:{st}/{dst}'], check=True, timeout=300)
    env = 'FB_VIDEO_CONFIRM=yes-publish ' if publish else ''
    r = subprocess.run(SSH + [f'{env}python3 {RD}/fb_trend_publish.py {date}' + (' --publish' if publish else '')], capture_output=True, text=True, timeout=600)
    log(f"{'PUBLISH' if publish else 'DRY-RUN'} rc={r.returncode}\n{r.stdout.strip()}\n{r.stderr.strip()[-300:]}")
    return r.returncode
sys.exit(main())
