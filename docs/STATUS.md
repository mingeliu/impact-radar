# impact-radar 目前狀態（最終狀態 2026-12-20）

> 結論：晨報主產線、深度版 v2、新趨勢頁、兩條影音線（晨報 06:00 產製最多 3 則、07:10／07:25／07:40 各發一則、新趨勢 14:00）與四平台發布（YouTube／FB／Threads／IG）**程式與排程皆已就緒並啟用**；但 04:00 新選題路徑、14:00 新趨勢影片、Threads／IG 真發布**尚未有過真實排程執行**，首次驗證在 2026-12-21。文件、`video/` 本機程式、憑證清單皆已入庫；hermes 與 claude-a1 兩台憑證已加密備份並還原驗證。
> 架構與還原方式見 `ARCHITECTURE.md`。本文件不含任何金鑰值。

## 已完成（含證據位置）
- 2026-12-08~10：hermes 盤點、選題／生成／守門修復（STRONG/WEAK 關鍵字、跨日去重、無事件日、標題數字守門、來源連結回填、導覽列）。報告：本機 `~/work/reviews/impact-radar-optimize-20261210.md`、`hermes-smooth-20261210.md`、`hermes-inventory-20261220.md`。
- 2026-12-18~20：影音線（BlueMagpie A 版、opuscar 版型）、深度版 v2、新趨勢頁（46 個歷史頁）、新趨勢影片、選題來源池＋影子閘門、Threads／IG 發布、三平台文案分版、公開影片網址（`media` 分支）。報告：`content-video-20261218.md`、`impact-radar-video-bluemagpie.md`、`deep-trend-impl-20261220.md`、`trend-video-schedule-enable-20261220.md`、`social-publish-threads-ig-20261220.md`、`social-host-test-20261220.md`、`fb-token-proof-social-publish-20261220.md`、`platform-copy-20261220.md`。
- 已驗證：dry-run（YT／FB）、Threads container 與 IG container 皆達 FINISHED（**未公開發布**）、`media` 分支 raw 網址可抓（HTTP 206）、影片 81.5 秒符合 FB Reels 上限、新趨勢影片配色經截圖與晨報區分。
- 三平台文案分版（`platform_copy.py`）：YouTube 搜尋型標題≤100 字結尾 `#Shorts`；IG 前 125 字含關鍵字、5–8 hashtag、封面圖；Threads 短文、1–2 hashtag、問句結尾；FB 不變。四平台 config 皆為發布模式，Threads／IG 從未公開測試發布。
- 文件與程式入庫：`docs/STATUS.md`、`docs/ARCHITECTURE.md`、`docs/CREDENTIALS.md`（只記位置與鍵名）、`docs/backup/`（暫存腳本）、`video/`（本機影音／social 程式，佔位符版）。
- 憑證備份（backup-vault，加密 restic，備份帳號 minge.bak）：hermes-vm（minge.hermes，每日 02:50）與 claude-a1（minge.claude，每日 02:30）皆完成首次上傳、consolidate 成功，並還原抽驗 sha256 全數一致（未印值）。細節與還原步驟見 `docs/CREDENTIALS.md`。
- 排程現況：hermes 5 個 cron job 皆 enabled；本機 `impact-radar-video.timer`（06:00，只產製）、`impact-radar-video-publish-{1,2,3}.timer`（07:10／07:25／07:40，只發布第 1／2／3 則）與 `trend-video.timer`（14:00，`ENABLED` 檔存在）皆啟用；`social_mode=publish`、`fb_mode=publish`、`yt_privacy=public`。

## 下一步（2026-12-21 起）
明日檢查時間表（台北時間，逐一看實際 log）：
| 時間 | 位置 | 檢查項目 |
|---|---|---|
| 02:30 | 本機 | 憑證備份首次排程執行（agent timer、Drive Inbox 有新檔、consolidate） |
| 02:50 | hermes | 憑證備份首次排程執行（同上；stage 樹 `~/backup-stage` 重建） |
| 03:00 | hermes | 晨報主產線 |
| 03:00 | hermes | （2026-12-21 起）只產文＋建站，不發 FB 主文（log 應有 `[DEFER]`，`fb_main_deferred.json` 存在、`fb_posted_main.txt` 不存在） |
| 06:00 | 本機 | 晨報影片只產製（`--no-publish`）：事件數（去重後，最多 3）逐則產製，確認 `state/DATE.video.json`、`DATE-e2`、`DATE-e3`（事件不足只有實際則數）；單則失敗不擋其他則 |
| 06:30 | hermes | FB 主文（cron `publish_fb.py`，沿用 03:00 建站網址，marker 防重複；log `~/.hermes/logs/fb_main_0630.log`） |
| 07:10／07:25／07:40 | 本機 | 第 1／2／3 則事件影音各自發布（`--publish-only --event N`）：YT／FB Reels／影音版動態貼文（連 YouTube）／Threads／IG；首次多則發布，留意各平台間隔與配額 |
| 04:00 | hermes | 新趨勢蒐集（新選題路徑首次） |
| 12:45 | hermes | 新趨勢發佈 |
| 13:00 | hermes | 深度報告 v2（新 prompt 首次真 LLM 輸出） |
| 13:15 | hermes | 深度版 FB 發文 |
| 14:00（約 14:20 完成） | 本機 | 新趨勢影片，四平台上線＋人工聽配音 |

另：1. 依上表逐一確認首次真實執行（看 log 與實際頁面）。
2. 14:20 後確認新趨勢影片四平台皆上線（YT、FB Reels、Threads、IG），並**人工聽一次**配音品質。
3. 觀察影子閘門 `~/.hermes/gate_log` 一週後決定是否讓閘門真正擋發布。
4. **2026-12-22 驗新時程**：06:00 產製（`state/DATE.video.json`、`DATE-e2`、`DATE-e3`）、06:30 主文（`fb_main_0630.log`、`fb_posted_main.txt`）、07:10／07:25／07:40 各則四平台影音（`logs/pipeline.log`）；03:00 log 應見 `[DEFER]`。08:00／11:00 文字貼文已停用（crontab 註解）。
5. 重發 Threads token，並刪除 `~/.fb_page_token_new`、`~/.fb_app_secret`（見未解 1；刪除前確認備份已含所需憑證）。

## 未解／風險
1. **憑證外洩**：2026-12-20 操作失誤把 Threads token 印進對話紀錄，建議重發；`~/.fb_page_token_new`、`~/.fb_app_secret` 已安裝到 hermes 後建議刪除；hermes 站台 repo 的 git remote 內嵌認證；hermes `.bash_history` 有金鑰片段。
2. **首次真實執行未驗**：04:00 新蒐集路徑、14:00 新趨勢影片、Threads／IG 公開發布（從未發過公開測試貼文）、深度版 v2 新 prompt（`=== 30秒重點 ===`）首次真 LLM 輸出、配音人耳品質。
3. **重複發文風險已降低**：08:00／11:00 逐則文字貼文於 2026-12-21 停用（改為每則事件一支影音＋影音專屬 FB 貼文），主文維持 06:30 一則早報；新排程首次真實執行在 12-22，皆未驗。事件 2／3 影片共用當日 hero 圖（hermes 每日只產一張）。
4. **hermes 舊腳本（約 12 支）未加 `appsecret_proof`**：目前 App 未強制，若啟用強制會失效。
5. **本機產線程式已於 2026-12-20 入庫 `video/`**（hermes 帳號／位址以佔位符取代，部署見 `video/README.md`）；但入庫是一次性快照，之後本機修改需手動同步；venv、state、產出檔未入庫。hermes 的 `my_knowledge_vault` 仍不是 git repo，無異地備份（不在憑證備份範圍）。
6. 13:15 深度 FB 工作曾有「成功卻標記失敗」紀錄（11-26，原因未驗）。
7. 個股代碼／理由正確性未驗（例：2340 台亞）；新趨勢英文題材未翻譯；三平台文案關鍵字未經實際流量驗證。
8. `media` 分支公開網址依賴 GitHub raw CDN 與 Meta 抓取，清空後 CDN 仍會快取數分鐘。
9. hermes 資源：總記憶體約 964MB 偏緊、有待重開機、舊 `.bak`／cron 輸出堆積。
10. 影音端無外送告警（只寫 `logs/alerts.log`）；hermes 才有 Telegram 告警。
11. Cloudflare 部署機制（推 main 自動建置）未驗證；本 repo 為 public，`docs/` 可能一併被站台公開服務（內容已確認不含金鑰）。
12. 無發布成效回收機制（觀看／互動數據）。
16. **hermes 推站台用 `push -f`**，曾抹掉 origin 的 docs／video（12-21 已補推並在三支腳本加 pull --rebase，詳 ARCHITECTURE §8）；12-22 03:00 build 後需回讀 origin 確認 `docs/`、`video/` 仍在（未驗證）。
13. **憑證備份首次排程執行未驗**（12-21 02:30／02:50）；目前只驗過手動觸發的上傳與還原。
14. 備份踩坑：host-agent 的 tar 以檔名（basename）攤平，同名來源會互相覆蓋（曾使 hermes `~/.env` 被 `~/.hermes/.env` 蓋掉）。已用 ExecStartPre 建立唯一檔名的 stage 樹解決；新增備份來源必須放進 stage 腳本，不可直接加路徑。
15. 備份設計：Drive Inbox 內的 tar 在被 consolidator 歸檔成加密 restic 前為明文（設計如此，Inbox 僅備份帳號與專案共享）；hermes `~/backup-stage` 是憑證第二份明文副本（700/600）。

## 完成標準（本 repo）
更新本檔 → commit → push → 回讀 origin HEAD 一致。注意 hermes 每日也會 push 站台 build commit，push 前先 `git pull --ff-only`；只 `git add docs/*`，勿 `git add -A`（工作樹有無關未追蹤檔）。
