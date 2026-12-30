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
# 目錄守門放在 ~/work 之外（2026-12-28 產線目錄消失事故）
mkdir -p "$HOME/.local/lib/impact-radar"; cp "$SRC/tools/dir_guard.py" "$HOME/.local/lib/impact-radar/"
echo "${HERMES_USER}@${HERMES_HOST}" > "$HOME/.local/lib/impact-radar/hermes_host"
# 影音 venv（ffmpeg 靜態檔來自 imageio-ffmpeg）與斷行字典
V="$DST/impact-radar-video"; [ -x "$V/venv/bin/python" ] || python3 -m venv --without-pip "$V/venv"
python3 -m pip install -q --target "$("$V/venv/bin/python" -c "import sysconfig;print(sysconfig.get_paths()['purelib'])")" imageio-ffmpeg==0.8.2 pillow==13.0.0
python3 -m pip install -q --target "$V/vendor" jieba==0.42.1
python3 -m pip install -q --no-deps --target "$V/vendor" opencc-python-reimplemented==0.1.7   # 只用繁轉簡對照表（字幕斷詞）
# HyperFrames 執行環境（不含於本腳本）：~/work/impact-radar-video-hyperframes/ ＝ node/（官方 v22.24.0 linux-arm64，驗 SHASUMS256）、
#   npm install --before=2026-12-20 --save-exact hyperframes@0.10.50 gsap@3.15.1、assets/{gsap.min.js,NotoSansCJKtc-Regular.otf}
mkdir -p "$HOME/.config/systemd/user"; cp "$SRC"/systemd/* "$HOME/.config/systemd/user/"
# 排程失敗告警（2026-12-30）：每個 impact-radar 單元掛 OnFailure
cp "$SRC/ops/unit_alert.py" "$HOME/.local/lib/impact-radar/"
for u in impact-radar-{analytics,credwatch,dirguard,etf,hermes-sync,linkcheck,threads-pairs,threads-queue,video,video-publish@,verify@,weekly-longform,weekly-longform-verify} trend-video; do
  d="$HOME/.config/systemd/user/$u.service.d"; mkdir -p "$d"; printf '[Unit]\nOnFailure=impact-radar-alert@%%n.service\n' > "$d/onfailure.conf"
done
echo "完成。接著: systemctl --user daemon-reload && systemctl --user enable --now impact-radar-video.timer impact-radar-video-publish-{1,2,3}.timer impact-radar-dirguard.timer"
echo "新趨勢另需: touch ~/work/trend-video-sched/ENABLED && systemctl --user enable --now trend-video.timer"
