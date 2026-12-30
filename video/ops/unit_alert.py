#!/usr/bin/env python3
"""systemd user 單元失敗時經 hermes 發 Telegram（2026-12-30）。刻意不依賴任何產線目錄。用法：
  unit_alert.py UNIT [--no-notify]   同一單元一天只發一次
安裝位置：~/.local/lib/impact-radar/unit_alert.py；ssh 目標讀同目錄 hermes_host（與 dir_guard 共用）。"""
import argparse, os, subprocess, sys, time

OUT = os.path.expanduser('~/.local/state/impact-radar')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('unit'); ap.add_argument('--no-notify', action='store_true'); a = ap.parse_args()
    os.makedirs(OUT, mode=0o700, exist_ok=True)
    r = subprocess.run(['systemctl', '--user', 'show', a.unit, '-p', 'Result', '-p', 'ExecMainStatus'], capture_output=True, text=True)
    msg = f'⚠️ impact-radar 排程失敗：{a.unit}（{" ".join(r.stdout.split())}）；查看 journalctl --user -u {a.unit}'
    print(msg, flush=True)
    with open(f'{OUT}/unit_alert.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + msg + '\n')
    flag = f'{OUT}/unit_alert_{a.unit}'; today = time.strftime('%F')
    if a.no_notify or (os.path.exists(flag) and open(flag, encoding='utf-8').read() == today):
        return 0
    host = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hermes_host')).read().strip()
    code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, f'python3 -c "{code}"'],
                       input=msg.encode(), capture_output=True, timeout=60)
    if r.returncode or b'WARN' in r.stdout:   # tg() 失敗只印 WARN 不丟例外
        print('告警送出失敗', (r.stderr + r.stdout)[-200:].decode(errors='replace')); return 1
    open(flag, 'w', encoding='utf-8').write(today)
    return 0


if __name__ == '__main__':
    sys.exit(main())
