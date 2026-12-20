# impact-radar 目前狀態（2026-12-20 晚）

> 結論：晨報主產線、深度版 v2、新趨勢頁、兩條影音線（晨報 03:40、新趨勢 14:00）與四平台發布（YouTube／FB／Threads／IG）**程式與排程皆已就緒並啟用**；但 04:00 新選題路徑、14:00 新趨勢影片、Threads／IG 真發布**尚未有過真實排程執行**，首次驗證在 2026-12-21。
> 架構與還原方式見 `ARCHITECTURE.md`。本文件不含任何金鑰值。

## 已完成（含證據位置）
- 2026-12-08~10：hermes 盤點、選題／生成／守門修復（STRONG/WEAK 關鍵字、跨日去重、無事件日、標題數字守門、來源連結回填、導覽列）。報告：本機 `~/work/reviews/impact-radar-optimize-20261210.md`、`hermes-smooth-20261210.md`、`hermes-inventory-20261220.md`。
- 2026-12-18~20：影音線（BlueMagpie A 版、opuscar 版型）、深度版 v2、新趨勢頁（46 個歷史頁）、新趨勢影片、選題來源池＋影子閘門、Threads／IG 發布、三平台文案分版、公開影片網址（`media` 分支）。報告：`content-video-20261218.md`、`impact-radar-video-bluemagpie.md`、`deep-trend-impl-20261220.md`、`trend-video-schedule-enable-20261220.md`、`social-publish-threads-ig-20261220.md`、`social-host-test-20261220.md`、`fb-token-proof-social-publish-20261220.md`、`platform-copy-20261220.md`。
- 已驗證：dry-run（YT／FB）、Threads container 與 IG container 皆達 FINISHED（**未公開發布**）、`media` 分支 raw 網址可抓（HTTP 206）、影片 81.5 秒符合 FB Reels 上限、新趨勢影片配色經截圖與晨報區分。
- 排程現況：hermes 5 個 cron job 皆 enabled；本機 `impact-radar-video.timer`（03:40）與 `trend-video.timer`（14:00，`ENABLED` 檔存在）皆啟用；`social_mode=publish`、`fb_mode=publish`、`yt_privacy=public`。

## 下一步（2026-12-21 起）
1. 12-21 03:00／03:40／04:00／12:45／13:00／13:15／14:00 逐一看實際 log 與頁面，確認首次真實執行。
2. 14:20 後確認新趨勢影片四平台皆上線（YT、FB Reels、Threads、IG），並**人工聽一次**配音品質。
3. 觀察影子閘門 `~/.hermes/gate_log` 一週後決定是否讓閘門真正擋發布。
4. 重發 Threads token（見未解 1）。

## 未解／風險
1. **憑證外洩**：2026-12-20 操作失誤把 Threads token 印進對話紀錄，建議重發；`~/.fb_page_token_new`、`~/.fb_app_secret` 已安裝到 hermes 後建議刪除；hermes 站台 repo 的 git remote 內嵌認證；hermes `.bash_history` 有金鑰片段。
2. **首次真實執行未驗**：04:00 新蒐集路徑、14:00 新趨勢影片、Threads／IG 公開發布（從未發過公開測試貼文）、深度版 v2 新 prompt（`=== 30秒重點 ===`）首次真 LLM 輸出、配音人耳品質。
3. **可能重複發文**：03:00 主線 Step 5 與 08:00／11:00 publisher 都會發 FB，是否重複未驗證。
4. **hermes 舊腳本（約 12 支）未加 `appsecret_proof`**：目前 App 未強制，若啟用強制會失效。
5. **本機產線程式已於 2026-12-20 入庫 `video/`**（hermes 帳號／位址以佔位符取代，部署見 `video/README.md`）；但入庫是一次性快照，之後本機修改需手動同步；venv、state、產出檔未入庫。hermes 的 `my_knowledge_vault` 仍不是 git repo，無異地備份。
6. 13:15 深度 FB 工作曾有「成功卻標記失敗」紀錄（11-26，原因未驗）。
7. 個股代碼／理由正確性未驗（例：2340 台亞）；新趨勢英文題材未翻譯；三平台文案關鍵字未經實際流量驗證。
8. `media` 分支公開網址依賴 GitHub raw CDN 與 Meta 抓取，清空後 CDN 仍會快取數分鐘。
9. hermes 資源：總記憶體約 964MB 偏緊、有待重開機、舊 `.bak`／cron 輸出堆積。
10. 影音端無外送告警（只寫 `logs/alerts.log`）；hermes 才有 Telegram 告警。
11. Cloudflare 部署機制（推 main 自動建置）未驗證；本 repo 為 public，`docs/` 可能一併被站台公開服務（內容已確認不含金鑰）。
12. 無發布成效回收機制（觀看／互動數據）。

## 完成標準（本 repo）
更新本檔 → commit → push → 回讀 origin HEAD 一致。注意 hermes 每日也會 push 站台 build commit，push 前先 `git pull --ff-only`；只 `git add docs/*`，勿 `git add -A`（工作樹有無關未追蹤檔）。
