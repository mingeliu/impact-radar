#!/usr/bin/env python3
"""產線目錄守門＋state 快照（2026-12-28 三個目錄無聲消失事故）。刻意不依賴任何產線目錄。用法：
  dir_guard.py            查必要路徑；缺少即寫 log、經 hermes 發 Telegram（同內容一天一次）、exit 1；
                          齊全則把 state/ 等無法由 git 還原的檔案快照到 ~/.local/state/impact-radar/（按星期輪替 7 份）
  dir_guard.py --no-notify  同上但不發 Telegram
安裝位置：~/.local/lib/impact-radar/dir_guard.py（在 ~/work 之外）；Telegram 走的 ssh 目標寫在同目錄 hermes_host。"""
import argparse, glob, os, subprocess, sys, tarfile, time

HOME = os.path.expanduser('~'); W = f'{HOME}/work'; OUT = f'{HOME}/.local/state/impact-radar'
REQUIRED = [f'{W}/{p}' for p in (
    'impact-radar-video/pipeline.py', 'impact-radar-video/cli_guard.py', 'impact-radar-video/check_report_links.py', 'impact-radar-video/state',
    'impact-radar-video/venv/bin/python', 'impact-radar-video/vendor/jieba',
    'trend-video-sched/trend_video_daily.py', 'trend-video-sched/state', 'trend-video-sched/ENABLED',
    'impact-radar-video-hyperframes/node/bin/node', 'impact-radar-video-hyperframes/node_modules/hyperframes', 'impact-radar-video-hyperframes/assets/gsap.min.js',
    'social-publish/social_publish.py', 'analytics/collect.py', 'etf-calendar/etf_refresh.sh',
    'tts-env/bm/venv6/bin/python', 'tts-env/bertvits2pp/venv/bin/python', 'repos/impact-radar/video/tools/hermes_deploy.py')]
SNAP = ['impact-radar-video/state', 'impact-radar-video/config.json', 'trend-video-sched/state', 'trend-video-sched/config.json',
        'trend-video-sched/ENABLED', 'social-publish/reply_queue', 'analytics/posts.csv', 'analytics/clicks_long.csv']


def alert(msg, notify):
    print(msg, flush=True)
    with open(f'{OUT}/dir_guard.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + msg + '\n')
    flag = f'{OUT}/last_alert'; key = time.strftime('%F ') + msg
    if not notify or (os.path.exists(flag) and open(flag, encoding='utf-8').read() == key):
        return
    host = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hermes_host')).read().strip()
    code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, f'python3 -c "{code}"'], input=msg.encode(), capture_output=True, timeout=60)
    if r.returncode == 0:
        open(flag, 'w', encoding='utf-8').write(key)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--no-notify', action='store_true'); a = ap.parse_args()
    os.makedirs(OUT, mode=0o700, exist_ok=True)
    missing = [p[len(W) + 1:] for p in REQUIRED if not os.path.exists(p)]
    if missing:
        alert('⚠️ impact-radar 產線目錄守門：缺少 ' + '、'.join(missing), not a.no_notify)
        return 1   # 缺東西時不做快照，避免空的狀態蓋掉好的快照
    dst = f'{OUT}/state-{time.strftime("%u")}.tar.gz'
    with tarfile.open(dst + '.tmp', 'w:gz') as t:
        for rel in SNAP:
            for p in glob.glob(f'{W}/{rel}'):
                t.add(p, arcname=rel, filter=lambda i: None if i.name.endswith('.lock') else i)
    os.replace(dst + '.tmp', dst); os.chmod(dst, 0o600)
    print(f'OK {len(REQUIRED)} 項齊全；快照 {dst}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
