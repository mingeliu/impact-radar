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

## 2. 備份現況（誠實）
- **未備份**：上述憑證目前**沒有任何異地備份**；hermes 的 `my_knowledge_vault` 也不是 git。僅有 hermes 上 `.env.bak-*` 同機副本。
- **backup-vault 既有機制**（設計與程式在 `council-remote/workpkg-sshca-v12-followup/backup-vault`；備份帳戶 `minge.bak`，免費 15GB）：
  restic 加密打包 → 以「專案自己的 Gmail 上傳身分」傳到該專案的 Drive Inbox → sshca 歸戶器每日 04:00 歸戶成 restic 快照。**沒有手動丟單檔的入口**，一台機器＝一個專案。
- 要把本機與 hermes 納入，需要（我無法自行完成）：
  1. 使用者在 sshca 管理頁備份區建專案（本機、hermes 各一，或擇一），並以對應 Gmail 在 Chrome 完成 OAuth（上傳身分須由使用者指定；`minge.muse@gmail.com` 已被 test05 使用，須使用者明示才可共用）。
  2. 使用者貼一次性 claim script（30 分有效）。
  3. 主機需有 `rclone` 與 `restic`（本機與 hermes **目前都沒有**，hermes 也沒有 gpg）。
  4. 來源清單（類別制）須納入上表檔案；排程避開既有 03:00／03:20／03:40 的 Muse 備份（本機 03:40 另有影片產線，建議 02:30 或 05:00）。

## 3. 還原步驟（備份上線後）
1. 在目標機器安裝 `restic`、`rclone`，取得該專案的 restic 倉庫存取（經 sshca 管理頁／backup-vault 還原流程，歸戶快照在備份帳戶 Drive `Backups/<專案>/Archive`）。
2. `restic restore <snapshot> --target <暫存目錄> --include <路徑>` 取回檔案；還原不要直接覆蓋，先在暫存目錄驗證。
3. 驗證：比對檔案大小與權限（不要印出內容）；hermes 用 `~/video_publish/fb_video_publish.py DATE`（預設 dry-run）驗 FB token，IG 用 `ig_reel_publish.py KEY check`，Threads 用 Graph `GET /me`，YT 用 `yt_upload.py` dry-run。
4. 權限還原為 600，再放回原路徑。
- 若 token 已失效（Page token 長效但可被撤銷）：FB 於 Meta 開發者後台重發；Threads、YT 依 `video/README.md` 重新授權。

## 4. 備份後的驗證標準（待做）
還原到暫存目錄、`sha256sum` 與原檔比對一致（只比雜湊，不印值）、管理頁狀態 ok。
