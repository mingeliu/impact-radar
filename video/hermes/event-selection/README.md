# 晨報人工事件注入（2026-12-27）
- 資料：hermes `~/my_knowledge_vault/global_impact_radar/manual_events.json`（本目錄 `manual_events.json` 為副本）。欄位見 `manual_events.py` 的 `REQUIRED`；`exclude_regex` 選填（剔除同一則自動候選）。
- 行為：`date_from`～`date_to` 內的 03:00 選題把它排第一（最多共 3 則）；分析階段原樣採用 `report`，不呼叫 LLM；深度版略過；過期自動忽略；近 5 天已入選同標題不重複。
- 新增：在 list 加一筆（`id` 不重複），`report` 首行為標題、含「摘要／受益股／受害股／核心影響／影響時序（短中長）」，未查證個股不寫代號；`report` 用到的數字也要出現在 `summary` 或 `notes`。標「（族群推論）」者影片保留原鉤子。
- 撤除：刪掉條目即可。檢查：`python3 manual_events.py YYYY-MM-DD`。
- 部署：**手動**（scp 前把 `HERMES_USER` 換回）。`event_selector.py`、`fallback_coordinator.py` 沒有 cli_guard，不可加入 `hermes_deploy.py` 的 MAP（它用 `--help` 驗證會真的執行）。
- 還原程式：hermes 上 `*.bak-20261227-manual`；`deep_analyzer.py` 用 `hermes_deploy.py rollback 20261227-092526`。

## 台股傳導守門（2026-12-28）
`event_selector.tech_trivia`：標題只靠 gpu／fpga／asic 命中強關鍵字、且沒有事件訊號 → 不算相關，選題 log 印 `[台股傳導守門]`。人工定稿事件與 GN 要聞路徑不受此守門。測試 `video/tools/test_news_gates.py`。
