#!/bin/bash
# hermes 上的產線腳本 ↔ repo 鏡像（video/hermes/）。用法：hermes_sync.sh {pull|check}
#   pull ：hermes → repo（去識別化後覆寫 video/hermes/*），之後自行檢查 git diff 並 commit
#   check：唯讀，列出 hermes 與 repo 鏡像不一致的檔案（有差異 exit 1）
# 主機從 ~/work/impact-radar-video/pipeline.py 取得，不寫進 repo。
set -u
case "${1:-}" in -h|--help|help) sed -n '2,5p' "$0"; exit 0;; pull|check) ;; *) sed -n '2,5p' "$0" >&2; exit 2;; esac
R=$(cd "$(dirname "$0")/../.." && pwd); D=$R/video/hermes
H=$(grep -oE "host='[^')]+'" ~/work/impact-radar-video/pipeline.py | head -1 | cut -d"'" -f2)
U=${H%@*}; IP=${H#*@}   # 帳號與位址只在本機 pipeline.py，不寫進 repo
[ -n "$U" ] && [ -n "$IP" ] || { echo "讀不到 hermes 主機設定" >&2; exit 2; }
S="s|$H|HERMES_USER@HERMES_HOST|g; s|/home/$U|/home/HERMES_USER|g; s|$U|HERMES_USER|g; s|$IP|HERMES_HOST|g"
# 子目錄:hermes 路徑（相對 ~）
MAP="vault-scripts:my_knowledge_vault/scripts video_publish:video_publish hermes-scripts:.hermes/scripts fb-publishing:my_knowledge_vault/global_impact_radar/library/analysis/harnesses/fb-publishing/harness/scripts"
# 排除：含憑證／狀態的檔案不鏡像
SKIP='token|secret|\.env|\.bak|\.json$|\.log$|\.db'
diffs=0
for m in $MAP; do sub=${m%%:*}; rp=${m#*:}
  for f in $(ssh -o BatchMode=yes "$H" "cd ~/$rp 2>/dev/null && { grep -lE 'cli_guard' *.py; ls cli_guard.py; } 2>/dev/null | sort -u"); do
    echo "$f" | grep -qE "$SKIP" && continue
    tmp=$(mktemp); ssh -o BatchMode=yes "$H" "cat ~/$rp/$f" | sed "$S" > "$tmp"
    if grep -qE "ghp_|AIza|gho_|EAA[A-Za-z0-9]{10}|$U|$IP" "$tmp"; then echo "拒絕：$sub/$f 去識別化後仍含敏感樣式" >&2; rm -f "$tmp"; diffs=1; continue; fi
    if [ "$1" = pull ]; then mkdir -p "$D/$sub"; cp "$tmp" "$D/$sub/$f"
    elif ! cmp -s "$tmp" "$D/$sub/$f"; then echo "不一致：$sub/$f"; diffs=1; fi
    rm -f "$tmp"
  done
done
[ "$1" = pull ] && [ $diffs = 0 ] && python3 -I "$R/video/tools/hermes_deploy.py" init
[ "$1" = check ] && { [ $diffs = 0 ] && echo "一致" || exit 1; }
exit $diffs
