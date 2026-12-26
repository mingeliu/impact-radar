# 入口守門、Build 資產上限、真跑唯讀查核（2026-12-27）

## 1. 事故與根因
- 2026-12-26 對 `trend_video_daily.py` 下 `--help` 當成探測，該腳本不解析參數，直接跑完整發布流程（所幸各 marker 皆已存在，未重複發布）。
- 根因：產線入口腳本沒有參數解析，任何參數都被忽略並執行正式流程。

## 2. 修法：`cli_guard.py`（中央守門）
- 每個入口腳本在 docstring 後第一行呼叫 `guard(__doc__, flags, value_flags, pos, ...)`，僅 `__name__ == '__main__'` 時生效（被 import 不受影響）。
- `--help`/`-h`/`help`：印出 docstring、exit 0，零副作用。
- 未知旗標、位置參數數量或格式不符：印用法到 stderr、exit 2，不執行。
- 發布需明確參數（例：`fb_video_publish.py … --publish`；`social_publish.py --publish`；`pipeline.py --publish-only --event N`）。
- 涵蓋：本機 38 支入口（`video/` 內對應檔）、`etf_refresh.sh`（bash 守門）、hermes 17 支（`~/my_knowledge_vault/scripts/`、`fb-publishing/.../publish_fb.py`、`~/video_publish/`、`~/.hermes/scripts/`；各檔備份 `.bak-20261227-guard`）。`pipeline.py` 用 argparse，原本即安全。hermes 側僅 `video/ops/` 有 site_push、cred_probe 鏡像，其餘不在 repo。
- 新增入口腳本時必須加守門，並加進 `tests_cli_guard.py` 的清單。

## 3. 隔離測試 `tests_cli_guard.py`
- 以 `sys.addaudithook` 記錄 socket.connect、子行程、寫入模式 open、remove/rename/mkdir、rmtree/move；另對 state/logs/out/data/posts/reply_queue 目錄樹做前後雜湊。
- 每個入口跑 `--help`、`-h`、未知旗標、`--publish --help`。
- 有負向對照（故意忽略 --help 並寫檔/連線/fork 的假腳本須被偵測到），確保測試本身有效。
- 另有 37 組真實產線參數須放行（防誤擋）。
- 結果（2026-12-27）：38 入口 0 失敗、目錄樹全不變、對照組三類副作用皆被抓到、37 組合法參數 0 誤擋。hermes 側：`--help`/`--bogus` 退出碼 0/2，且 `--help` 後 home 下除無關的 `kanban.db-shm` 外無檔案變動。
- 執行：`python3 -I ~/work/impact-radar-video/tests_cli_guard.py`（零副作用，可隨時跑）。

## 4. Cloudflare Workers Build 資產上限
- 事實（2026-12-26 觀察）：單次部署新增資產 ≥ 約 1.02MB 會在約 21 秒失敗，線上維持舊版；≤ 0.91MB 成功。根因未確認。
- 守門：`video/tools/check_asset_budget.py`（唯讀）計算 `base..head` 新增/修改檔案的新版大小總和（略過 `.assetsignore`），上限 900000 bytes。超限印 `OVER …`＋前 5 大檔、exit 1；`--warn-only` 恆 exit 0；`ALLOW_BIG_ASSETS=1` 明確放行。
- 本機 pre-push hook：`video/tools/install_hooks.sh` 安裝（`.git/hooks` 不入版控，新 clone 需重裝）。逐 ref 檢查，超限擋下 push。
- hermes 的 `site_push.py` 於 `git push` 前只做 warn-only（經 Telegram 告警），不擋，避免站台更新停擺。
- 驗證：只用本機 bare remote 測試（1.2MB 擋、0.5MB 過、`ALLOW_BIG_ASSETS=1` 放行、兩個 0.5MB commit 合併推送 1.0MB 擋、分開推過），未動 GitHub／線上 build。
- 推送後仍須查 `gh api repos/<repo>/commits/<sha>/check-runs`，不能只信 push 成功。

## 5. 真跑唯讀查核 `verify_run.py`
- 用法：`verify_run.py {morning|trend|all} [YYYY-MM-DD] [--notify]`；報告寫 `~/work/analytics/reports/verify-DATE-MODE.md`，有 FAIL 則 exit 1；`--notify` 僅 FAIL 時 Telegram。唯讀、不發布、不補發。
- 排程（新增，無既有重複）：`impact-radar-verify-morning.timer` 08:10、`impact-radar-verify-trend.timer` 15:05（樣板 `impact-radar-verify@.service`）。
- 檢查：新版式是否生效（renderer=redesign、style RA/RT，否則 FAIL「退回舊版式」）、1080x1920、時長 ≤89.9s、LUFS（新版式 -16±0.6、TP≤-1；舊 -24）、標題/台詞有無程式碼雜訊、趨勢 hook 以「新趨勢：」開頭、`phone_scan` 手機字級（副標≥22、標題≥30、數字≥48、次要≥16、頁尾≥13，以 390/畫布寬換算）、alerts.log 是否有版式退回紀錄、YT（marker→videos.list、公開、AI 揭露、Shorts 同標題重複）、FB/IG（四平台各 1 支、marker=1、首則留言存在，經 hermes `verify_fb_ig.py` 唯讀 Graph GET）、Threads 當日 VIDEO 數。
- 對 2026-12-26 試跑：新版式相關 FAIL 屬預期（當天仍是舊版式）；12-26-e2 標題含亂碼為已發布舊影片。
- 2026-12-27 預期：05:30 晨報 style=RA、14:00 趨勢 style=RT；查核報告 08:10／15:05 產出。真跑前尚未驗證新版式在排程環境的實際表現，以該報告為準。
