#!/bin/bash
# 本機(claude-a1) 安裝 backup-vault host-agent（需 root：sudo ./install-host-agent.sh）。排程 02:30。
set -e
W=/home/ccagent/workspace
mkdir -p /opt/backup-vault && rm -rf /opt/backup-vault/core
cp -r $W/backup-vault/core /opt/backup-vault/core
find /opt/backup-vault -name __pycache__ -prune -exec rm -r {} +
install -m 755 $W/tools/rclone $W/tools/restic /usr/local/bin/
chown -R root:root /opt/backup-vault
install -m 644 $W/backup-vault/agent.service /etc/systemd/system/backup-vault-host-agent.service
install -m 644 $W/backup-vault/agent-claude.timer /etc/systemd/system/backup-vault-host-agent.timer
install -m 700 $W/backup-vault/stage-local.sh /usr/local/sbin/bvault-stage.sh
mkdir -p /etc/systemd/system/backup-vault-host-agent.service.d
printf '[Service]\nExecStartPre=/usr/local/sbin/bvault-stage.sh\n' > /etc/systemd/system/backup-vault-host-agent.service.d/stage.conf
/usr/local/sbin/bvault-stage.sh
systemctl daemon-reload
systemctl enable --now backup-vault-host-agent.timer
systemctl start --no-block backup-vault-host-agent.service
echo "installed; first run started: journalctl -u backup-vault-host-agent -n 20"
