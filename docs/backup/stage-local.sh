#!/bin/bash
# host-agent ExecStartPre（本機 claude-a1）：複製成不重名的暫存樹，避免 backup-vault 依檔名攤平時互相覆蓋。
set -e
U=/home/ccagent; S=$U/backup-stage
rm -rf "$S"; mkdir -p "$S"; chmod 700 "$S"
cp -p $U/work/impact-radar-video/config.json "$S/iv-config.json"
cp -p $U/work/trend-video-sched/config.json "$S/trend-config.json"
cp -p $U/work/trend-video-sched/ENABLED "$S/trend-ENABLED" 2>/dev/null || true
cp -p $U/.ssh/config "$S/ssh-config"
chown -R ccagent:ccagent "$S"; chmod -R go-rwx "$S"
