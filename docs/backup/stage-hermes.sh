#!/bin/bash
# backup-vault host-agent 的 ExecStartPre：把需備份的憑證/設定複製成「不同名稱」的暫存樹，
# 避免 backup-vault 以檔名攤平造成 ~/.env 與 ~/.hermes/.env、兩個 scripts 目錄互相覆蓋。
set -e
U=/home/HERMES_USER; S=$U/backup-stage
rm -rf "$S"; mkdir -p "$S"; chmod 700 "$S"
cp -p $U/.env "$S/main.env"
cp -p $U/.hermes/.env "$S/hermes.env"
cp -p $U/.hermes/auth.json "$S/hermes-auth.json"
cp -p $U/.hermes/trending_topics.json "$S/hermes-trending_topics.json"
cp -a $U/.hermes/cron "$S/hermes-cron"; find "$S/hermes-cron" -name '.*lock' -delete
cp -a $U/.hermes/scripts "$S/hermes-scripts"
cp -a $U/my_knowledge_vault/scripts "$S/vault-scripts"
find "$S" -name __pycache__ -prune -exec rm -r {} +
cp -p $U/my_knowledge_vault/global_impact_radar/site/.git/config "$S/site-git-config"
cp -a $U/video_publish "$S/video_publish"
cp -a $U/.config/systemd "$S/user-systemd"
chmod -R go-rwx "$S"
