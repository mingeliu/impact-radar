# YouTube Analytics API 可得性盤點（2026-12-27）
**來源**：Google 官方「Channel reports」文件（developers.google.com/youtube/analytics/channel_reports，頁面過長只讀前 100,000／127,285 字元，後段未讀）。**目前不可用**：專案 123343303290 未啟用 API（呼叫回 403）、token 缺 `yt-analytics.readonly`；啟用步驟見 `docs/MANUAL-STEPS.md`。

| 我們要的指標 | API 可得？ | 備註 |
|---|---|---|
| 觀看數 views／觀看分鐘 estimatedMinutesWatched | ✅ | 多數報表皆有；可逐支影片（`filters=video==ID`） |
| 平均觀看長度 averageViewDuration／平均觀看百分比 averageViewPercentage | ✅（有限制） | 百分比不可與 `liveOrOnDemand` 同用；少數 top-video 變體沒有；`collect.py` 的 `yt_analytics()` 已寫好，啟用後自動生效 |
| 訂閱增減 subscribersGained／Lost | ✅ | 無州別報表 |
| engagedViews | ✅ | 幾乎所有報表（對 Shorts 的「有效觀看」） |
| shares（含分享管道 sharingService） | ✅ | |
| 流量來源 insightTrafficSourceType | ✅ | 細項報表最多 25 筆 |
| 內容類型維度 creatorContentType | ✅（維度） | 可分 Shorts／一般影片；值定義文件節錄未載 |
| **Shorts「看了 vs 滑走」(viewed vs swiped away)** | ❌ 文件未列 | 只在 Studio 介面；API 無此指標 |
| **縮圖曝光次數／點閱率 CTR（impressions、CTR）** | ❌ 僅有 card／annotation／廣告版本 | 一般影片曝光與 CTR 在 API 不可得 |
→ 結論：啟用後可取得留存（averageViewPercentage）、觀看長度、訂閱轉換、engagedViews、流量來源；**「滑走率」與 CTR 一律只能人工從 Studio 看**，記在週報的人工欄位。
