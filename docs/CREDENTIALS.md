# impact-radar 憑證盤點與備份（只記位置與鍵名，不含任何值）

> 結論：憑證**位置已盤點完成**；**加密備份到 minge.bak 尚未執行**——backup-vault 沒有「單檔加密上傳」入口，必須先把本機／hermes 註冊成 backup-vault 專案（sshca 管理頁＋使用者 OAuth＋一次性 claim script），見「備份現況」。2026-12-20。

## 1. 憑證位置
### hermes（Tailscale 內網主機，使用者家目錄下；檔案權限皆 600）
| 檔案 | 鍵名（不列值） | 用途 |
|---|---|---|
| `~/.env` | `FB_PAGE_ID`、`FB_ACCESS_TOKEN`、`FB_PAGE_ACCESS_TOKEN`（Page token，FB／IG 發布；**必須 type=PAGE 且 expires_at=0**）、`FB_APP_ID`（公開識別碼）、`FB_APP_SECRET`、`TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID`、`FINMIND_API_KEY`、`HERMES_LLM_TOKEN`、`HERMES_LLM_FALLBACK_TOKEN` | 主產線、FB／IG 發布、告警 |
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
- 排程實跑（2026-12-23 查 systemd 狀態）：claude-a1 timer 02:30（12-23 02:30 成功，exit 0）、hermes timer 02:50（12-23 02:51 成功，exit 0），下一次皆為 12-24。**限制**：備份清單／快照內容在 sshca 端，兩台 agent 無讀取權限（/opt/backup-vault/core 權限拒絕，且 agent session 無 sudo），所以「清單含哪些檔」只能以來源設定推論，快照層級的 sha256 驗證須由使用者在 sshca 管理頁還原或請管理者以 restic 還原比對（做法同 §4）。
- **新憑證何時進備份**：hermes 暫存樹（`stage-hermes.sh`）每次複製 `~/.env`、`~/.hermes/scripts`、`my_knowledge_vault/scripts`——12-22 還原的不過期 FB token 與 `FB_APP_ID` 已在 12-23 02:51 那次之前，**已含**；`fb_token_tool.py`、`cred_probe.py`、`site_push.py`、建站程式變更 12-23 02:51 之後才建立／修改，**下一次（12-24 02:50）才含**。a1 來源清單直接列 `.threads_token`、`.yt_oauth.json`（同路徑，內容隨檔更新）：新 YT oauth（12-23 09:56）與新 Threads token（12-23 09:59）晚於 12-23 02:30 那次，**目前快照裡仍是舊值，12-24 02:30 起才含新值**。`.threads_token.meta`、`*.bak*` 不在來源清單（meta 可由 `cred_watch.py` 重建、bak 為臨時備份）。
- 待驗證（12-24 02:30／02:50 之後）：請在 sshca 還原 a1 `latest` 比對 `.yt_oauth.json`／`.threads_token` 的 sha256 與本機一致；一致才算新憑證已進加密備份。若備份遲遲未更新，在兩台各執行 `sudo systemctl start backup-vault-host-agent.service`（agent session 無權，需使用者）。


## FB Page token：型別、事故與長效化（2026-12-22）
- **事故證據**（debug_token，未輸出 token 值）：2026-12-20 19:56 簽發的 `.env.bak-20261221-iginsights` token＝`type=PAGE, expires_at=0（不過期）, data_access_expires_at=2027-03-21, 26 個 scope（含 pages_manage_posts、instagram_content_publish）`，且仍有效。2026-12-21 13:53 `~/.env` 被換成另一組 240 字元 token：`type=PAGE` 但 `expires_at=2026-12-21 15:00`——這是由**短效 user token（未做 fb_exchange_token 長效交換）**衍生的 Page token，約 1 小時後失效，造成 12-22 FB／IG 全數失敗。
- **處置**：2026-12-22 把 `~/.env` 兩個 FB token 還原為不過期那組（過期那組備份 `~/.env.bak-20261222-expiredtoken`），FB 主文、Reels、影音版動態、IG 皆已補發成功。
- **正確取得方式**（Page token 不過期的條件：由「長效 user token」換得）：短效 user token →`fb_exchange_token`（需 app id＋secret）→ 60 天長效 user token → `GET /me/accounts` → 該粉專 `access_token`（`expires_at=0`）。**直接用圖形 API Explorer 的粉專 token 或短效 user 衍生者會在數小時內失效。** 也可用 BM system user token（不過期）。
- **工具**：`~/.hermes/scripts/fb_token_tool.py`（repo 鏡像 `video/ops/fb_token_tool.py`）。
  - 使用者只需貼一次新 token（user／Page／system user 皆可）：`python3 ~/.hermes/scripts/fb_token_tool.py install --file <含 token 的暫存檔>`（或 stdin），完成後刪暫存檔。不要把 token 放在指令列。
  - 它自動判型別、必要時 exchange、取該粉專 Page token，驗證 `type=PAGE`＋`expires_at=0`＋有 `pages_manage_posts`／`instagram_content_publish`＋屬於 `FB_PAGE_ID` 才寫入 `~/.env`（先備份 `.env.bak-DATE-fbtool`）；任一項不過就拒絕寫入。`--dry` 只驗證。
- **到期監看**：hermes crontab `30 2 * * *` 跑 `fb_token_tool.py check`（早於 03:00 產文），log `~/.hermes/logs/fb_token_check.log`。告警（Telegram，同狀態一天一次）：token 失效、`expires_at` 剩 ≤7／≤1 天、`data_access_expires_at` 剩 ≤14／≤3 天。目前 `data_access_expires_at=2027-03-21`，約 2027-03-07 起會開始告警，屆時需使用者重新授權一次（Page token 本身不過期，但 data access 到期後 API 會拒絕）。
- **使用者最小步驟（日後 token 失效或 data access 到期時）**：到 Graph API Explorer／Meta 授權流程取得該 App 的 user token（勾選粉專＋IG 發布權限），存成暫存檔，執行上面的 `install`，其餘自動。想一勞永逸可在 Business Manager 建 system user（指派此粉專＋IG 資產、勾 `pages_manage_posts`／`instagram_content_publish`／`pages_read_engagement`），用其 token 同一指令安裝（system user token 不過期、不受 60 天／data access 限制較少）。

## 站台流量與統計的設定入口（2026-12-22 備好，尚未啟用）
- **Cloudflare Web Analytics**：站台是 Cloudflare Workers（`impact-radar.mingeliu.workers.dev`）靜態資產，由 GitHub 推送觸發部署。`*.workers.dev` 無法用「自動注入」，只能用 JS beacon。建站程式 `build_static_site.py` 已內建：`~/.env`（或環境變數）有 `CF_WA_TOKEN` 時，每次建站自動把 beacon 注入所有頁面 `</head>` 前；沒有就不注入。
  - 使用者最小步驟：Cloudflare 後台 → Web Analytics → Add a site → 主機名填 `impact-radar.mingeliu.workers.dev` → 複製 JS snippet 裡 `data-cf-beacon` 的 `token` 值 → 貼給我（或在 hermes 對 `~/.env` 加一行 `CF_WA_TOKEN=<該值>`）。下一次建站（03:00）即生效。此值是公開前端識別碼，非機密。
  - 不需 token 的替代：Workers & Pages → 該 Worker → Metrics 已有請求數／狀態碼（伺服器端，不含訪客行為）。
  - 要由程式讀流量（日報）才需 API token（Account Analytics: Read），目前沒有，不假裝已有。
- **Google Search Console**：建站程式同樣內建 `GSC_VERIFY`（meta 驗證碼）。步驟：GSC 新增資源 → 「網址前置字元」填 `https://impact-radar.mingeliu.workers.dev/` → 選「HTML 標記」→ 複製 `content="..."` 內的值 → 在 hermes `~/.env` 加 `GSC_VERIFY=<該值>` → 下次建站後回 GSC 按驗證 → 提交 `https://impact-radar.mingeliu.workers.dev/sitemap.xml`（已存在，533 URLs）。`robots.txt` 已存在。
- **YouTube 統計授權（youtube.readonly）**：現行 `~/.yt_oauth.json` 只有 `youtube.upload`，讀不到觀看數。已備好：`yt_auth_url.py --stats`（upload＋youtube.readonly 同時同意）、`yt_auth_exchange.py`（授權後檢查 scope）、`yt_stats.py`（讀 `state/*.yt.json` 全部影片的觀看／按讚／留言；授權前執行會明說缺 scope，已實測）。
  - **與 12-26 refresh token 到期合併處理**（OAuth 同意畫面仍是「測試」狀態時 refresh token 7 天失效）：① Google Cloud Console（專案 `impact-radar-518203`）→ OAuth 同意畫面 → 按「發布應用程式」（In production）；②（由我）執行 `python3 -I yt_auth_url.py --stats` 產 URL；③ 使用者開啟 URL、選品牌頻道、同意兩項權限（會出現「未驗證應用程式」警示，自用可繼續）；④ 把導向後（打不開屬正常）的完整網址貼給我，我執行 `yt_auth_exchange.py` 寫入新 refresh token。**我不會代為發布應用程式。**
  - 風險：未發布前授權的 refresh token 仍會在 7 天後失效，所以務必**先發布再授權**。

## 憑證效期總表與監看（2026-12-23 實測；不含任何值）
| 憑證 | 型別 | 到期 | 監看／處置 |
|---|---|---|---|
| FB Page token（`FB_ACCESS_TOKEN`／`FB_PAGE_ACCESS_TOKEN`，FB 與 IG 共用） | PAGE，26 scope（含 pages_manage_posts、instagram_content_publish） | `expires_at=0` 不過期；**data access 2027-03-21** | hermes cron 02:30 `fb_token_tool.py check`，剩 14／3 天告警；到期前需使用者重新授權（`install`） |
| IG 發布 | 同上 Page token（IG 帳號 meuliu2001） | 同上 | 同上 |
| Threads token（`~/.threads_token`，a1） | 長效 60 天 | 2026-12-23 refresh 後 **2027-02-21**（meta：`.threads_token.meta`） | a1 `cred_watch.py` 每日 02:45：剩 <21 天自動 refresh、失敗或 <7 天告警；舊檔 `.threads_token.bak-20261223`、`.bak` |
| YouTube OAuth（`~/.yt_oauth.json`，a1） | refresh token，應用程式 In production，scope upload＋readonly | 無固定到期（六個月未使用或被撤銷才失效） | `cred_watch.py` 每日實際 refresh，`invalid_grant` 即告警 |
| GitHub PAT（hermes `~/.env` `Github_API_key`、站台 repo remote） | classic PAT（ghp_） | 無到期日（API 標頭無 expiration） | `cred_probe.py` 每日活性；若日後出現到期標頭會 WARN |
| GitHub CLI（a1 `gh`） | OAuth（gho_），scope repo/workflow/gist/read:org | 無到期日 | `cred_watch.py` 每日活性 |
| Gemini API key（`~/.hermes/.env`） | API key | 無到期（可被撤銷） | `cred_probe.py` 每日 models 清單 200 |
| NVIDIA API key（`~/.hermes/.env`） | API key | 無到期標示 | 同上 |
| FinMind token（`~/.env`） | JWT，**無 exp 欄位** | 不明（由 FinMind 端決定，可能依方案） | 每日 user_info 活性；失效即告警 |
| HF token（`~/.hf_token_tmp`，a1） | read 權限 access token（2026-12-18 建立） | 無到期 | `cred_watch.py` 每日 whoami |
| Telegram bot token（`~/.env`、`~/.hermes/.env`） | bot token | 無到期 | 告警通道本身；`fb_token_tool` 使用 |
| `HERMES_LLM_*`、`HERMES_CUSTOM_…KEY*` | 內部 LLM 閘道 token | 不明（本檔無 exp） | 生成失敗會由晨報 wrapper 告警；未做獨立活性檢查 |
| Cloudflare token | 目前**沒有**（站台由 GitHub 推送觸發 Workers 部署） | — | 要讀流量時才需 API token（見前述） |
- 監看實作：a1 `impact-radar-credwatch.timer`（每日 02:45，`video/impact-radar-video/cred_watch.py`）＋hermes `cred_probe.py`（`video/ops/cred_probe.py`）＋hermes cron 02:30 `fb_token_tool.py check`。告警一律走 hermes Telegram（a1 本身沒有外送通道），同訊息一天一次。
- 需使用者才能處理的：FB data access 2027-03-21 前重新授權一次；FinMind token 效期需到 FinMind 帳號頁確認。

## 第三方模型授權證據（2026-12-24；非憑證，僅記證據位置）
- BertVITS2pp_pretrained：MIT、可商用——作者回覆 https://github.com/KdaiP/BertVITS2pp/issues/1#issuecomment-7995704379 ；HF 卡 https://huggingface.co/KdaiP/BertVITS2pp_pretrained（快照 sha `2e064d58`）。細節見 `docs/STATUS.md`「BertVITS2pp_pretrained 授權更新」。產線仍用 BlueMagpie（Apache-2.0）。

## YouTube OAuth scope 更新（2026-12-25；不含值）
- `~/.yt_oauth.json`（600）：scope 由 upload＋readonly 擴為 upload＋readonly＋`youtube.force-ssl`（為回改既有影片說明）；產生／交換腳本 `yt_auth_url.py --manage`、`yt_auth_exchange.py`。舊檔備份 `~/.yt_oauth.json.bak-20261225-premanage`（600）。force-ssl 可修改／刪除頻道影片；若不再需要回改，可重新授權回 upload＋readonly。
