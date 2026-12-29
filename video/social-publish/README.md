# social-publish：Threads + IG Reels（晨報與新趨勢共用）
- 入口：`python3 -I social_publish.py BASE_DIR KEY [--publish]`；晨報 BASE=~/work/impact-radar-video、KEY=DATE；新趨勢 BASE=~/work/trend-video-sched、KEY=DATE-trend。
- 開關：各產線 config.json 的 `social_mode`：off(預設，未設=off)／dry(只唯讀檢查＋印文案)／publish(真發)。真發另需 --publish 與 env SOCIAL_CONFIRM（產線已代帶）。
- 目前：新趨勢=dry；晨報=off（未動 prod 設定，只加了 pipeline.py 的 SOCIAL 步驟，備份 pipeline.py.bak-20261220-social）。
- 公開網址：影片推到 mingeliu/impact-radar 孤兒分支 `media`（單一 commit、強制覆蓋、發完清空）→ raw.githubusercontent.com/.../media/KEY.mp4。已於 2026-12-20 實測：推送→raw 可抓（Content-Type 為 octet-stream）→Threads container FINISHED（未 publish）→清空分支（清空用 README.md 佔位 commit，空 tree 會被 GitHub 拒）。
- Threads：token ~/.threads_token（本機 600）。container→等 FINISHED→publish；marker state/KEY.threads.json，已建未發為 KEY.threads.pending.json（重跑沿用同 container，不重複）。
- IG：IG business id 17841460060940322（@meuliu2001），用 hermes ~/.env 粉專 token，腳本 ig_reel_publish.py 在 hermes 執行；marker hermes staging/KEY/ig_reel_posted.txt＋本機 state/KEY.ig.json。**目前 token 缺 instagram_basic、instagram_content_publish，IG 發不出去**，需使用者重新授權。
- 失敗：只寫 logs/alerts.log（兩處），不影響 YT/FB 與其他產線；marker 寫入失敗另發 Telegram。
- 2026-12-29：發布前寫 `<marker>.intent`，重跑先回查平台，查到認領不重發、回查失敗不發。
- 退路：config.json 改 social_mode=off 即停；要重發單平台刪該 marker 後重跑。

- 啟用 publish（IG 權限補齊後）：把兩條產線 config.json 的 social_mode 改為 publish，即為唯一開關。

## 2026-12-20 晚更新
- 長效粉專 token 與 app secret 已裝進 hermes ~/.env（備份 .env.bak-20261220-newtoken，FB_ACCESS_TOKEN/FB_PAGE_ACCESS_TOKEN 皆為新 token，另加 FB_APP_SECRET）；本機來源檔 ~/.fb_page_token_new、~/.fb_app_secret。
- appsecret_proof 已加在 fb_video_publish.py、fb_trend_publish.py、ig_reel_publish.py（備份 .bak-20261220-proof）。hermes 其他舊發布腳本未改（App 未強制要求 proof，實測無 proof 也通）。
- IG 權限齊全；以 `ig_reel_publish.py KEY probe URL` 實測 container FINISHED，未 publish。
- social_mode 已設 publish：晨報、新趨勢，明日 03:40／14:00 首次真發 Threads+IG。停用：config.json 改 off。

- 文案分版：platform_copy.py（YT 搜尋詞標題、IG 關鍵字前置＋hashtag＋封面圖、Threads 短文＋提問），範例見 ~/work/reviews/platform-copy-20261220.md。
