# impact-radar 憑證盤點與備份（只記位置與鍵名，不含任何值）

> 結論：憑證**位置已盤點完成**；**加密備份到 minge.bak 尚未執行**——backup-vault 沒有「單檔加密上傳」入口，必須先把本機／hermes 註冊成 backup-vault 專案（sshca 管理頁＋使用者 OAuth＋一次性 claim script），見「備份現況」。2026-12-20。

## 1. 憑證位置
### hermes（Tailscale 內網主機，使用者家目錄下；檔案權限皆 600）
| 檔案 | 鍵名（不列值） | 用途 |
|---|---|---|
| `~/.env` | `FB_PAGE_ID`、`FB_ACCESS_TOKEN`、`FB_PAGE_ACCESS_TOKEN`（長效 Page token，FB／IG 發布）、`FB_APP_SECRET`、`TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID`、`FINMIND_API_KEY`、`HERMES_LLM_TOKEN`、`HERMES_LLM_FALLBACK_TOKEN` | 主產線、FB／IG 發布、告警 |
| `~/.hermes/.env` | `GEMINI_API_KEY`、`NVIDIA_API_KEY`、`HERMES_CUSTOM_DEVELOPER_AMD_COM_CN_API_KEY`／`…KEY2`、`TELEGRAM_BOT_TOKEN`、`TELEGRAM_ALLOWED_USERS`、`TELEGRAM_HOME_CHANNEL` | hermes agent／LLM |
| `~/.env.bak-20261220-newtoken`、`~/.env.bak-20261208013628` | 舊版 `.env` | 舊值備份，確認不再需要後應刪除 |
| `~/.hermes/auth.json` | （hermes 登入狀態） | |
| 站台 repo `…/global_impact_radar/site/.git/config` | remote URL 內嵌 GitHub 認證 | hermes 推站台 |

### 本機 claude-a1（`~` 下，權限 600）
| 檔案 | 內容 | 用途 |
|---|---|---|
| `~/.threads_token` | Threads 長效 token | Threads 發布 |
| `~/.yt_oauth.json`、`~/.yt_client.json` | YouTube OAuth client＋refresh token | YT 上傳 |
| `~/.hf_token_tmp` | Hugging Face token | 下載 TTS 模型 |
| `~/.fb_page_token_new`、`~/.fb_app_secret` | 已安裝到 hermes 的來源檔 | **建議確認後刪除** |
| `~/.config/gh/hosts.yml` | GitHub CLI 登入 | 推 repo、`media` 分支 |
| `~/.ssh/id_ed25519_claude_a1*`（含 agent 憑證） | SSH 金鑰 | 連 hermes 等 |
- 其他無關本專案者（`~/.agent-hub-token`、`~/.nd-secrets/`）不在本文範圍。

## 2. 備份現況（2026-12-20 21:55）
- **hermes：已上線並驗證。** 專案 `hermes-vm`（上傳身分 minge.hermes@gmail.com，備份帳戶 minge.bak，restic 格式）。host-agent 以 root 安裝於 hermes（`/opt/backup-vault/core`、`/usr/local/bin/{rclone,restic}`、`backup-vault-host-agent.timer` **每日 02:50**、ExecStartPre 暫存腳本 `/usr/local/sbin/bvault-stage.sh`，內容見 `docs/backup/stage-hermes.sh`）。
- **claude-a1（本機）：已上線並驗證。** 專案 `claude-a1`（minge.claude@gmail.com，restic）。agent session 的 sudo 被 no-new-privileges 擋住，故由使用者在本機終端執行 `sudo ~/workspace/backup-vault/install-host-agent.sh`（副本在 `docs/backup/`）；timer 每日 02:30，暫存腳本 `/usr/local/sbin/bvault-stage.sh`。
- 來源清單（由 sshca 管理，已縮小，原為 `/etc,/home,/root`＝hermes 11G／本機 50G，不能跑）：
  - hermes-vm：`/etc`、`~/backup-stage`（暫存樹，含 main.env＝`~/.env`、hermes.env＝`~/.hermes/.env`、auth.json、cron、scripts、my_knowledge_vault/scripts、站台 `.git/config`、video_publish、user systemd）。
  - claude-a1：`~/backup-stage`（影音 config、ssh config）、`.threads_token`、`.yt_oauth.json`、`.yt_client.json`、`.hf_token_tmp`、`gh/hosts.yml`、`~/.ssh/id_ed25519_claude_a1(.pub)`、`work/social-publish`、`~/.config/systemd/user`。
- **為什麼要暫存樹（實測發現的坑）**：backup-vault 打包時**依檔名攤平**，同名來源會互相覆蓋——第一次 hermes 備份中 `~/.env` 與 `~/.hermes/.env` 同名，`~/.env`（FB token）內容被蓋掉無法還原（只留在 `_members.json` 的雜湊）；兩個 `scripts` 目錄也會混在一起。改由 ExecStartPre 複製成不重名的暫存樹後解決。**新增來源前必須檢查不同名。**
- **加密**：backup-vault 設計為上傳前不加密；Inbox 暫存期間為明文（靠 Drive 權限），歸戶後進 restic 加密倉庫（密碼檔在 sshca 的 tokens 目錄）。
- 暫存樹 `~/backup-stage` 內有憑證的第二份副本（700／600，同使用者），每次備份前重建。

## 3. 還原步驟
1. 在 sshca 管理頁該專案按「還原」取得還原 script（一次性），於目標機執行 `muse_vm_agent.py restore --script <script>`；或由 sshca 管理者以 restic 直接還原：`restic -r <repo> --password-file <tokens/restic-<slug>.password> restore latest --target <暫存目錄>`（repo 由 worker 的 `transport.restic_repo_path(slug)` 決定）。
2. 還原在**暫存目錄**進行，檔案位於 `<target>/tmp/*/extract/backup-stage/<名稱>`；比對雜湊後才複製回原路徑（不要直接覆蓋正在運作的檔案）。
3. 複製回去後權限設 600；`~/.env` 對應暫存名 `main.env`、`~/.hermes/.env` 對應 `hermes.env`。
4. 驗證：FB 用 `fb_video_publish.py DATE`（dry-run）、IG 用 `ig_reel_publish.py KEY check`、Threads 用 Graph `GET /me`、YT 用 `yt_upload.py` dry-run。token 已被撤銷時依 `video/README.md` 重新授權。

## 4. 驗證紀錄（只記雜湊前綴，不記值）
- hermes：首傳 18MB 成功；歸戶為 restic 快照；以 sshca 端 restic 還原 `latest` 到暫存目錄（2371 檔、25.5MiB），`main.env`、`hermes.env`、`hermes-auth.json`、`site-git-config` 的 sha256 與 hermes 原檔**全部一致**、權限 600；暫存目錄已刪除。
- claude-a1：首傳成功並歸戶；還原 `latest`（47 檔、420KiB）後 `.threads_token`、`.yt_oauth.json`、`.yt_client.json`、`.hf_token_tmp`、`hosts.yml`、SSH 私鑰的 sha256 與原檔全部一致、權限 600；暫存目錄已刪除。
- 兩台下一次排程（12-21 02:30／02:50）尚未實跑，屬未驗證。
