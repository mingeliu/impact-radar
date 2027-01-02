# IG／Threads 流量方案（2026-12-28 施工）

> 來源：llm-wiki `notes/impact-radar-ig-threads-traffic-plan.md`、`impact-radar-threads-reply-spec.md`。
> 結論：Threads 提問文、IG 專用包裝、回覆佇列限制、成效回填已上線（本機）；**試驗 Reel 帳號不合格，預設關閉**；回覆一律人工核准後手動送出。

## 行為
- Threads 影音主文改為平述；另發一則純文字提問文（結論＋二選一＋台股角度＋AI 揭露，無連結）。只發當天 KEY，marker `state/KEY.threads_q.json`，文字寫回 `out/KEY/meta.json` 的 `threads_question`。
- IG 版影片：前 3 秒在字幕帶上方蓋結論字卡（字幕與 AI 揭露保留），音軌原樣；失敗退回原片。封面標題 ≤8 字；說明首行結論＋「傳給…」＋3–5 標籤。沒有個股時只蓋結論句、不寫檔數（2027-01-02 起；新趨勢仍不蓋）。
- AI 標籤 `is_ai_generated` 與讀回照舊。
- 開關：兩個 `config.json` 的 `threads_question`、`ig_package`、`ig_trial`。

## 試驗 Reel
- 2026-12-28 只建 container（未發布）實測 `trial_params=SS_PERFORMANCE`：HTTP 400 code 10 subcode 2207081「帳號不符合試驗 Reel 粉絲人數要求」。
- 粉絲達標後把 `ig_trial` 改 true；被拒會自動退回一般 Reel。
- 同日讀回發布配額：3／100（24h）。

## 回覆（`threads_reply_queue.py`，只回自己貼文下的留言）
- `daily`（timer）只抓留言、擬稿、通知；`list` → `approve ID [核准人]`／`edit`／`reject` → `THREADS_REPLY_CONFIRM=yes-send send`。
- 提問文下的留言排最前。限制：草稿 ≤120 字、每日 10、每小時 5、同一人 24h 2 則、23:00–07:00 不送、間隔 3–10 分、限流類錯誤熔斷 24h、連續 3 則退稿停止自動擬稿。
- 記錄：原留言 id、草稿、核准人、`published_id`、`published_at`。
- 平台的限制警告／下架通知 API 抓不到，看到要人工停手（建立 `reply_queue/breaker.json`，`{"until": epoch}`）。

## 成效欄位（`analytics/collect.py`，每日 23:40）
- `threads_posts.csv`／`data/日期.json` 的 `threads_posts`：views、likes、replies、reposts、quotes、shares、`is_question`；`threads_question_7d` 給提問占比與倍率。
- `posts.csv`：`ig_sends`（IG insights shares）、`ig_trial`、`ig_package`（`card3s`／`none`；空白＝2027-01-02 前未記或尚未回填）。
- 基準（2026-12-28 前 7 天）：20 則全含問號、views 972、提問均值 48.6；沒有平述文，倍率要等新貼文。

## 未驗證
- 首次真發布：2026-12-28 07:10（提問文＋IG 字卡版）。施工只做過 dry-run 與替身測試。
- muse-c 讀的資料檔是否會帶新欄位（該檔不由本機產生）。
- 方案目標需滿 7 天才能判讀。

## 回退
`config.json` 三個開關設 false；文案回舊版用 `~/work/social-publish/*.bak-20261228-traffic`（`ig_reel_publish.py` 回退後要重新 `hermes_deploy.py apply`）。
