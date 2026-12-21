#!/bin/bash
# 部署：把 repo 的 video/ 展開到 ~/work/，並把 HERMES_USER / HERMES_HOST 佔位符換成實際值。
# 用法: HERMES_USER=帳號 HERMES_HOST=Tailscale位址 ./install.sh
# （實際值只放環境變數，不入庫。不會建立 venv、不會寫任何憑證。）
set -e
: "${HERMES_USER:?請設 HERMES_USER}"; : "${HERMES_HOST:?請設 HERMES_HOST}"
SRC="$(cd "$(dirname "$0")" && pwd)"; DST="$HOME/work"
for d in impact-radar-video trend-video-sched social-publish; do
  mkdir -p "$DST/$d"; cp -r "$SRC/$d/." "$DST/$d/"
  find "$DST/$d" -type f \( -name '*.py' -o -name '*.md' \) -exec sed -i "s#HERMES_USER@HERMES_HOST#${HERMES_USER}@${HERMES_HOST}#g; s#/home/HERMES_USER#/home/${HERMES_USER}#g" {} +
done
mkdir -p "$HOME/.config/systemd/user"; cp "$SRC"/systemd/* "$HOME/.config/systemd/user/"
echo "完成。接著: systemctl --user daemon-reload && systemctl --user enable --now impact-radar-video.timer impact-radar-video-publish-{1,2,3}.timer"
echo "新趨勢另需: touch ~/work/trend-video-sched/ENABLED && systemctl --user enable --now trend-video.timer"
