#!/bin/bash
# ETF 除息行事曆每日更新：重建到 repo；只有歷史配息 csv 變動（有新配息資料）才 commit＋push，避免每天空 commit。
set -u
# 2026-12-27 入口守門：--help／-h 只印說明；任何參數都不接受（零副作用，不 pull、不 build、不 push）
if [ "$#" -gt 0 ]; then
  case "$1" in -h|--help|help) sed -n '2p' "$0" | sed 's/^# *//'; exit 0;; *) echo "不接受參數: $*（不執行任何動作）" >&2; exit 2;; esac
fi
R=$HOME/work/repos/impact-radar; cd $R || exit 1
[ -n "$(git status --porcelain --untracked-files=no)" ] && { echo "repo 有未提交變更，略過"; exit 0; }
git pull -q --rebase origin main || exit 1
$HOME/work/etf-calendar/venv/bin/python $HOME/work/etf-calendar/build_etf.py --out $R/etf-calendar > /tmp/etf_refresh.log 2>&1 || { tail -3 /tmp/etf_refresh.log; git checkout -q -- etf-calendar; exit 1; }
if git diff --quiet -- etf-calendar/etf-dividend-history.csv; then git checkout -q -- etf-calendar; echo "無新配息資料，不推送"; exit 0; fi
git add etf-calendar && git commit -q -m "data: etf-calendar refresh (new dividend data)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" && git pull -q --rebase origin main && git push -q origin main && echo "已推送 $(git rev-parse --short HEAD)"
