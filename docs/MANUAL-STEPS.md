# 需要人工操作的項目（API 做不到；2026-12-26）

| 項目 | API 可否 | 手動步驟 |
|---|---|---|
| Instagram 簡介連結 | 不可（IG Graph API 的 `website` 為唯讀） | IG app → 個人檔案 → 編輯個人檔案 → 連結 → 新增外部連結 → 貼上 `https://impact-radar.mingeliu.workers.dev/etf-calendar/go/ig/` |
| Threads 簡介連結 | 不可（Threads API 無寫入個人檔案欄位） | Threads app → 個人檔案 → 編輯個人檔案 → 連結 → 貼上 `https://impact-radar.mingeliu.workers.dev/etf-calendar/go/threads/` |
| Facebook 置頂貼文 | 不可（Graph API 無置頂端點） | 粉專 → 找到最新一則動態貼文（或 Reel）→ 右上「…」→「置頂貼文」。建議置頂含首則留言連結的動態貼文 |
| Facebook 粉專「網站」欄 | **已用 API 設好**（`/etf-calendar/go/fb/`，已回讀確認） | 無須動作 |
| YouTube 頻道簡介連結 | 不可（Data API 無頻道連結寫入） | YouTube Studio → 自訂 → 基本資料 → 連結 → 加入 `https://impact-radar.mingeliu.workers.dev/etf-calendar/go/yt/` |
| YouTube Analytics API | 不可（專案層級；`serviceusage` 對目前 token 回 403） | Google Cloud Console → 專案 123343303290 → API 與服務 → 啟用「YouTube Analytics API」；再執行 `yt_auth_url.py --manage --analytics` 取得授權網址並完成同意（授權碼不要貼進檔案或 log） |
| 自訂縮圖（長片） | **不可**：thumbnails.set 回 403「沒有上傳自訂縮圖權限」＝頻道尚未做電話驗證 | 先在 YouTube Studio 完成頻道電話驗證（studio.youtube.com → 設定 → 頻道 → 功能資格 → 中級功能），之後我會用 API 自動補；縮圖已備好：`docs/longform-thumb-20261226.png`（1280×720） |
| 每週長片縮圖 | 同上（403） | 電話驗證後由 runner 上傳時自動設定；既有的檔案在 `~/work/impact-radar-video/out/long-weekly-<日期>/thumb.png` |

連結都是各通路專屬路徑，Worker 計數器（`/_stats`）會依路徑分別計數；`go/yt`、`go/ig`、`go/threads`、`go/fb`。
