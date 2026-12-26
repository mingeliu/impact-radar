#!/bin/bash
# 安裝 pre-push 守門到目前 repo 的 .git/hooks（本機 hook 不入版控，clone 後須各自執行一次）
ROOT=$(git rev-parse --show-toplevel) || exit 1
cp "$ROOT/video/tools/pre-push.hook" "$(git rev-parse --git-path hooks)/pre-push" && chmod +x "$(git rev-parse --git-path hooks)/pre-push" && echo "已安裝 pre-push 守門 → $(git rev-parse --git-path hooks)/pre-push"
