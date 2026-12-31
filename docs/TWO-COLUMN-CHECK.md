# 兩欄檢核（2026-12-26，使用者核准）

> 規格出處：llm-wiki `notes/outcome-two-column-check.md`（commit c358bf9）。本實作開工時該檔在本機與 hermes 都找不到，是依任務摘要實作；規格出處確認後，欄名與定義如與原檔有出入，以原檔為準並調整。

## A 欄：實際送出憑證（`~/work/analytics/posts.csv`，每則一列，collect.py 每日 23:40 覆寫更新）
- 既有：`platform`（yt/fb/ig/threads）、`type`、`actual_at`（實際送出時間，台北）、`permalink`（URL）。
- 新增：`post_id`（貼文 ID：FB/IG 取 hermes staging marker 的原生 ID；YT 取 videoId；Threads 取 permalink 代碼；非數字的 marker 如 `SKIPPED-by-user-decision` 不採用）、`topic_code`（晨報 `M<MMDD>-E<事件序>`；新趨勢 `T<MMDD>-<題材>`，如 `T1226-QwenLM/qwen-code`）、`topic_ref`（題材原文，人看的）。
- 驗證（12-26 快照，88 列）：0 列缺 post_id、0 列題材不明。

## B 欄：分層計數（`~/work/analytics/outcomes_daily.csv`，每日一列，同日重跑覆寫）
| 欄位 | 定義／來源 | 目前狀態 |
|---|---|---|
| comments_substantive | 當日新增、非本帳號、去空白 ≥8 字、非純連結的留言／回覆；來源 YT commentThreads、Threads replies、FB／IG 經 hermes `outcome_probe.py`（唯讀 Graph GET）；`comments_scope` 欄記錄實際涵蓋的平台與未量測平台 | 已量測（12-26＝0，涵蓋 fb,ig,threads,yt） |
| dms_substantive | 實質私訊 | **未量測**（無官方可自動化的唯讀路徑；且紅線不自動互動他人） |
| etf_real_downloads | 見下方「ETF 真人下載的定義」 | 已量測（12-26＝2） |
| email_confirmed | email 確認數 | **未量測**（email 收集未安裝，見 docs/EMAIL-CAPTURE-SPEC.md；使用者決策前不啟用） |
| purchases | 購買 | **未量測**（無購買管道，只走廣告變現） |
- 規則：「未量測」是文字，不是 0；週合計只加總有量測的天並註明未量測天數；某平台查詢失敗只把該平台列入 `comments_scope` 的未量測清單，不影響其他欄。email 上線後只需在 `two_column.build_B` 換成實際來源，欄位不變。

## 週報
- `weekly_review.py [天數=14]` 預設輸出**只有兩欄**：A（每則送出一列，小計含送出則數、題材數〔topic_code 去重〕、缺 ID/時間的計數）與 B（每日表＋週合計）；舊的觀看數分組統計改為 `--legacy`。每週日 23:40 的 analytics service 沿用原指令，輸出到 `reports/weekly-<日期>.md`（會是新口徑）。

## 程式與測試
- `video/analytics/two_column.py`（量測與入庫）、`collect.py`（串接）、`weekly_review.py`、`test_two_column.py`（15 項純函式測試：實質留言判定、貼文 ID 抽取、未量測不得為 0、同日覆寫不重複）；hermes 端 `video/hermes/video_publish/outcome_probe.py`（唯讀，已納入 hermes_deploy 鏡像）。
- 本機實測：`collect.py` 完整重跑一次成功（B 欄 `comments_substantive=0`、`etf_real_downloads=3`），`weekly_review.py 14` 輸出兩欄報表，未知參數 exit 2。只做 GET，不發布、不動排程，不影響 12-27 的 05:30／14:00 真跑與其查核（`verify_run.py` 未改）。
- 限制：留言只計「當日新增」且僅掃近 7 天內的貼文；FB 以 `filter=stream` 取前 50 則；實質留言判定是字數／連結的簡單規則，非語意判斷。

## A 欄診斷欄（2026-12-27）
- `posts.csv` 欄位：`layout`（版式版本＝影片 marker 的 `renderer:style`，如 `redesign:RA`、`theme:21`）、`code_noise`（`clean`／`title`／`narration`／`title+narration`／`未檢查`；用產線 `narration.CODE_NOISE` 查實際配音稿 `lines.txt` 與標題）、`code_noise_hit`、`scheduled`（原欄）、`scheduled_at`、`actual_at`（原欄）、`delay_min`、`sched_basis`（晨報 `publish`＝發布時刻；新趨勢 `job_start`＝起跑時刻，含約 20 分產製）。
- `voice_engine`＝實際配音引擎，只取 `out/KEY/voice_used.json`（12-26 起才有），缺＝`—`，不依日期推測。`first_comment` 見下方「首則留言欄」。其他欄位空白＝不適用或取不到。`experiments.jsonl` 的 `voice`／`hook_type` 來源缺值為 `null`。
- 每日入庫：`collect.py` 寫 `posts.csv`（最新狀態）並把同一批列存進 `data/<日期>.json` 的 `posts`（歷史）。
- 週報：A 欄表格加版式／旁白引擎／FB首留／排程／延遲／殘碼，表後列診斷摘要（版式支數、殘碼命中、延遲清單：晨報 >10 分、新趨勢起跑後 >40 分）。B 欄不變，不新增第三欄。
- 限制：12-26 前排程不同，不推算延遲；版式版本只分到版型代號，同代號內的改版（例如手機字級調整）不區分；長片（週末）不在此表。補發的貼文以實際送出時間計延遲（12-27 晨報 FB／IG 因故障補發，顯示約 68–83 分屬實）。

## 實驗欄位與跨台同步（2026-12-28）
- `layout_arm`：`A`（redesign:RA）／`B`（redesign:RG）／`退回A`（marker `style_selected=RG` 但實際不是 RG；`ab_review.py` 不列入兩組中位數）。
- `ig_sends`（API 的 shares）、`ig_saved`：IG 列取不到＝`null`；非 IG 列空白。
- `type=question_post`：Threads 提問文（來源 `state/KEY.threads_q.json`），成效以 `permalink` 對 `threads_posts.csv`。
- ETF 真人下載排除 `channel=test`。
- `sync_wiki.py`：三個 CSV 同步到 llm-wiki `notes/impact-radar-data/`；手動重跑 `python3 -I ~/work/analytics/sync_wiki.py`；`collect.py --no-wiki` 只收數不同步。

## Threads 提問文判定（2026-12-28）
`threads_pairs.py`：同一 key 的提問文對影片貼文，各在發後滿 24 小時讀一次觀看與回覆，寫 `threads_pairs.csv`（同步到 llm-wiki）。配對以 `state/` 的 marker 為主；marker 不在的 key 由 `posts.csv`＋`threads_posts.csv` 補（2026-12-30，12-28 目錄事故後）。超過 36 小時才讀到標「逾時」不列勝負；觀看差 >10% 才分勝負；滿 15 對且勝場不到一半、回覆未增 → 建議停。

## 題材歸因、首則留言、即時入庫（2026-12-30）
### 導流連結題材參數
- 影音文案（YT 說明、IG、Threads、FB 首則留言）的落地頁連結帶 `topic=`：晨報 `M<MMDD>-E<事件序>`（同 `posts.csv` `topic_code`）、新趨勢 `T<MMDD>`（對 `topic_code` 前綴 `T<MMDD>-`）。
- 計數 Worker 取題材順序：網址 `topic` → 同站 Referer 的 `topic`（落地頁點下載）→ Referer 為晨報／深度／新趨勢頁路徑（通路記 `site`）。格式不符丟棄；舊連結照常計數、`topic` 空白。
- `clicks_long.csv` 新增末欄 `topic`。下載的 `channel` 改為：`utm_source` → 落地頁通路／`site` → Referer 主機 → `direct`（舊資料仍是主機名）。
- 限制：已發布貼文的連結不回改；站內導覽列進主落地頁不計 `landing`；週長片連結沒有題材代號；參數由網址帶入，可被任意人偽造。
### ETF 真人下載的定義
- 2026-12-31 起另排除 `flag` 有值（疑自動抓取，規則見 `ARCHITECTURE.md` §3.13）的列。
- `clicks_long.csv` 中 `event=xlsx`、`bot=0`、`channel≠test` 的次數加總（台北日期）。不含 csv、不含落地頁進站；是請求次數，不是不重複人數。
- `outcomes_daily.csv` 每次收數後依此定義重算過去各日；本次沒讀到計數器，當日記「未量測」。
- 舊落差原因：12-26 列（3）在排除 `test` 之前算好，之後沒重算；正確值 2。
### 首則留言欄（`posts.csv` `first_comment`）
- `1` 已發（`first_comment_id` 為憑證）；`0` 流程上線後該發而沒有憑證；`未上線` 12-26 前的 FB 貼文（2026-12-30 Graph 唯讀實查 30 則，皆無本粉專留言，無法回補）；`不適用` 非 FB（產線不發首則留言）；`—` 取不到。
### 寫入時點
- 完整收數仍是 23:40。`impact-radar-verify@.service`（晨報 08:10、新趨勢 15:05）結束後以 `ExecStopPost` 跑 `collect.py --posts-only`：只更新 `posts.csv` 並同步 llm-wiki；失敗會使單元失敗並告警。
- 2026-12-30 下午起 `--posts-only` 也寫 `threads_posts.csv`、`clicks_long.csv`，並重算 `outcomes_daily.csv` 既有各日的下載數（原本三者只在 23:40 寫）。兩檔每日更新三次：約 08:10、15:05、23:40；不是即時，兩次之間的點擊與觀看看不到。任一來源取不到會保留舊檔、單元失敗並告警。測試 `video/analytics/test_posts_only.py`。
- 測試：`python3 -I video/tools/test_attribution.py`、`node video/tools/test_click_worker.mjs`。
