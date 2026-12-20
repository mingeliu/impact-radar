# 下午新趨勢影音排程（已啟用 2026-12-20）
- 時間：每日 14:00（trend-video.timer，無隨機延遲）；TTS 約 14 分＋渲染約 4 分，約 14:20 發布。
- 流程：取 hermes 當日 01_raw → 內容檢查 → 影子門檻 → 旁白 → TTS(A 版固定音色) → 渲染(新趨勢配色) → YT + FB Reels + FB 連結貼文。
- 去重：KEY=`DATE-trend`，與晨報影片完全分開（state/out/staging/遠端腳本 fb_trend_publish.py）。已發的平台有 marker，重跑不重發。
- 失敗：只寫 logs/alerts.log 與 ~/work/impact-radar-video/logs/alerts.log，不影響晨報影片與其他產線。分析檔為 fallback／<3000 bytes 則不出片。
## 退路
- 停排程：`systemctl --user disable --now trend-video.timer`；`rm ~/work/trend-video-sched/ENABLED`（腳本也會因此自行略過）
- 單平台重發：刪該平台 marker（本機 state/KEY.yt.json；hermes video_publish/staging/KEY/fb_reel_posted.txt、fb_feed_posted.txt），再 `python3 trend_video_daily.py DATE`（影片已存在只重發）
- 手動：`--force`（無視 ENABLED）、`--no-publish`、`--stop-after fetch|lines|tts`
