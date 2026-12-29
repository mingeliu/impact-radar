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
- **2026-12-27 重新查證（推翻先前「新增 ≥1.02MB 就失敗」的說法）**：用 GitHub check-runs 對 origin/main 近 45 個 commit 逐一比對（blob hash 對上一次成功部署的新增量）：
  - 45 次中只有 2 次失敗：`110c61a5` 與其空 commit 重試 `d64221c8`（兩者 tree 完全相同，重試也失敗 → 與增量無關、由 tree 內容決定；另一方面也排除偶發）。
  - 多次成功的部署新增量遠超 1MB（如 `c27ecee1` 約 5.9MB、`a0b57a2a` 約 2.6MB、多筆約 2MB），所以「單次新增 ≥1.02MB 必失敗」不成立。
  - 失敗 tree：1028 檔、總計 32.39MB；成功 tree 最大 31.73MB（`e1fc4334`）。`a48ae9ec` 把 4 張 PNG（共約 1.65MB）改 JPG 後成功。可能性（未驗證）：整體 tree 總量門檻（介於 31.73–32.39MB）、或那 4 張 PNG 個別觸發。check-run 輸出沒有 build log，無法區分。
  - 追加資料點：`b1e9821b`（tree 32.14MB、1045+21 檔）成功；若為總量門檻則落在 32.14–32.39MB 之間，區間很窄，尚不足以定論。
  - 結論：根因**仍未確認**；0.9MB 增量上限只是保守的經驗值，不是已證實的平台限制。
- 低成本續查方式：下次再失敗時，從 check-run 的 Build ID 連結（Cloudflare dashboard → Workers → impact-radar → Builds）讀 build log（需使用者登入，我方未碰憑證）。在那之前不刻意製造失敗。可選驗證：把總量逼近 32MB 前先刪舊 evidence 圖。
- **2026-12-30 更新（取代上列推論與 0.9MB 預算）**：建置失敗根因是 `.git` 未排除、pack 超過單檔 25 MiB（見 STATUS 2026-12-28）。
- 守門：`video/tools/check_asset_budget.py`（唯讀）檢查 `--head` 整棵樹（扣掉 `.assetsignore`），不看單次增量。有風險印 `RISK …`、exit 1；`--warn-only` 恆 exit 0；`ALLOW_BIG_ASSETS=1` 明確放行。
  - `.assetsignore` 沒排除 `.git`（含 `!.git` 反向納入）。
  - 單檔 ≥20 MiB（平台上限 25 MiB）。
  - 檔數 ≥18,000（免費方案上限 20,000）或合計 ≥200 MiB（自訂異常值，平台未列總量上限）。
- 本機 pre-push hook：`video/tools/install_hooks.sh` 安裝（`.git/hooks` 不入版控，新 clone 或 hook 改版需重裝）。
- hermes 的 `site_push.py` 於 `git push` 前只做 warn-only（經 Telegram 告警），不擋，避免站台更新停擺。
- hermes 的 `check_asset_budget.py`（`~/my_knowledge_vault/scripts/`）**不在 `hermes_deploy.py` 鏡像清單**，改版需手動 scp 並比對 sha256。
- 測試：`python3 video/tools/test_asset_guard.py`（暫存目錄，不連網、不發訊息）。
- 推送後仍須查 `gh api repos/<repo>/commits/<sha>/check-runs`，不能只信 push 成功。

## 5. 真跑唯讀查核 `verify_run.py`
- 用法：`verify_run.py {morning|trend|all} [YYYY-MM-DD] [--notify]`；報告寫 `~/work/analytics/reports/verify-DATE-MODE.md`，有 FAIL 則 exit 1；`--notify` 僅 FAIL 時 Telegram。唯讀、不發布、不補發。
- 排程（新增，無既有重複）：`impact-radar-verify-morning.timer` 08:10、`impact-radar-verify-trend.timer` 15:05（樣板 `impact-radar-verify@.service`）。
- 檢查：新版式是否生效（renderer=redesign、style RA/RT，否則 FAIL「退回舊版式」）、1080x1920、時長 ≤89.9s、LUFS（新版式 -16±0.6、TP≤-1；舊 -24）、標題/台詞有無程式碼雜訊、趨勢 hook 以「新趨勢：」開頭、`phone_scan` 手機字級（副標≥22、標題≥30、數字≥48、次要≥16、頁尾≥13，以 390/畫布寬換算）、alerts.log 是否有版式退回紀錄、YT（marker→videos.list、公開、AI 揭露、Shorts 同標題重複）、FB/IG（四平台各 1 支、marker=1、首則留言存在，經 hermes `verify_fb_ig.py` 唯讀 Graph GET）、Threads 當日 VIDEO 數。
- 對 2026-12-26 試跑：新版式相關 FAIL 屬預期（當天仍是舊版式）；12-26-e2 標題含亂碼為已發布舊影片。
- 2026-12-27 預期：05:30 晨報 style=RA、14:00 趨勢 style=RT；查核報告 08:10／15:05 產出。真跑前尚未驗證新版式在排程環境的實際表現，以該報告為準。

## 6. hermes 守門檔版控／同步（2026-12-27）
- hermes 上已加守門的腳本鏡像到 `video/hermes/{vault-scripts,video_publish,hermes-scripts,fb-publishing}/`（共 17 支，約 400KB），去識別化規則同其他 `video/`（`minge_hermes` / 主機位址換成佔位符）。
- 同步腳本 `video/tools/hermes_sync.sh`：`check` 唯讀比對（有差異 exit 1）；`pull` hermes→repo 單向覆寫；`--help` 零副作用、未知參數 exit 2。主機從本機 `pipeline.py` 取得，不寫入 repo。
- 只收含 `cli_guard` 的 `.py`；排除 token／secret／.env／.bak／.json／.log／.db；去識別化後仍含 `ghp_/AIza/gho_/EAA…`、主機名樣式則拒收。
- 方向：hermes→repo 用 `hermes_sync.sh pull`（成功後自動 `hermes_deploy.py init` 寫基準）；repo→hermes 用 §7 的 `hermes_deploy.py`。
- `cli_guard.py` 本體在 `video/impact-radar-video/`，hermes 4 個目錄各一份相同拷貝（sha 相同）；2026-12-27 起也鏡像進 `video/hermes/<子目錄>/cli_guard.py` 並納入 §7 的 check／init／apply（共 21 檔）。

## 7. repo → hermes 部署機制 `video/tools/hermes_deploy.py`（2026-12-27）
- 子命令：`check [--notify]`（唯讀）、`apply [--only 子目錄/檔名]`、`init`、`rollback [時間戳]`；`--help` 零副作用、未知參數 exit 2。
- 狀態判定（以 sha256 比對；基準存在 hermes `~/.hermes/deploy_state/<子目錄>__<檔名>.sha`，記「上次同步時 hermes 檔案的 hash」）：
  - `SYNC` 一致；`AHEAD` hermes 未動、repo 領先 → 可部署；`DRIFT` hermes 現況≠基準 → **一律不覆寫**，只報告；`NOBASE` 內容不同且無基準 → 不覆寫；`MISSING` hermes 無此檔 → 不新建。
- `apply` 流程（逐檔）：先 check → 備份到 `~/.hermes/deploy_backup/<時間戳>/` → 上傳暫存檔 → 在 hermes 驗證暫存檔（`py_compile` 與 `python3 -I … --help` exit 0，靠入口守門）→ chmod 同原檔、mv 換上 → 回讀比對 → 更新基準。任一步失敗：還原備份、刪暫存檔、列出卡在哪步，其餘檔案繼續。
- 還原：`rollback` 把最近一次（或指定時間戳）備份複製回去並清掉基準（之後需 `init`／`pull` 重建）。
- repo 鏡像是去識別化版；部署時只還原 `HERMES_USER→帳號`（本鏡像無主機位址佔位符）。
- 自動化：**只排程 check**（`impact-radar-hermes-sync.timer` 每日 09:20，有 SYNC 以外狀態才經 hermes Telegram 通知；樣板在 `video/systemd/`）。`apply` 刻意不排程——部署正式腳本需人工觸發。注意 check 看的是本機工作樹，工作樹有未 commit 的鏡像修改也會顯示 AHEAD。
- 沙盒實測（`HSYNC_REMOTE_BASE=~/hsync_sandbox`，hermes 上的副本，結束後已刪；正式檔未動）：
  - 全新 → 17 SYNC；`init` 寫 17 基準。
  - T1 repo 加一行 → AHEAD → apply 部署成功、回讀一致、暫存檔無殘留、備份存在。
  - T2 rollback → 檔案回原樣、基準清除（顯示 NOBASE）。
  - T3 hermes 本地改一行＋repo 也改 → 判 DRIFT，apply「無可部署項目」，hermes 本地修改保留。
  - T4 repo 版本含語法錯 → 驗證失敗、還原、hermes 檔案不變。
  - T0 實測過程抓到並修正兩個 bug：`chmod --reference=~/…` 的 `~` 不展開（改空白分隔）、驗證結果以 exit code 字串判斷不可靠（改明確 VERIFY_OK/FAIL）。
  - 正式環境：只做 `check`／`init`（寫基準檔到 hermes `~/.hermes/deploy_state/`），17 SYNC；未部署任何檔案。


### 7.1 驗證強化與 T5（2026-12-27 後續）
- 問題：守門入口讓 `--help` 先退出，所以「`--help` 通過但執行才壞」的檔案原本擋不住。
- 新增靜態 smoke（遠端以 AST 分析暫存檔，**不執行目標檔、無副作用**）：(a) 頂層、未包在 try 內的 `import` 必須找得到模組（搜尋路徑含目標目錄與四個鏡像目錄）；(b) 簡化版 undefined-name：全檔從未綁定的名稱視為失敗（不分作用域，可能漏報、不會因作用域誤報；hermes 無 pyflakes，本機也無，未安裝）。
- `cli_guard.py` 是模組不是入口，改用載入暫存檔後呼叫 `guard('--help')`／`guard('--zzz')`，必須分別以 SystemExit 0／2 結束才放行。
- 沙盒實測：
  - T5a 部署含 `import no_such_module_xyz`（`--help` 仍 OK）→ smoke 擋下、還原、hermes 檔案不變。
  - T5b 含未定義函式呼叫 → 擋下、還原。
  - T5c 含 `raise RuntimeError`（執行期才炸、靜態無法看出）→ **擋不住**，已部署；退路是 `rollback` 與人工 apply。這是明確限制：邏輯/執行期錯誤只能靠測試與人工，不是部署檢查能保證。
  - T7a cli_guard 無害修改 → 部署成功；T7b guard 被改成不退出 → 驗證失敗、還原；T9 hermes 本地改 cli_guard 後 repo 也改 → DRIFT 不覆寫、本地修改保留。
  - T8 `global_impact_radar_unified.py` 白名單檔仍可部署。
  - 過程修掉一個 bug：暫存檔副檔名 `.new.<ts>` 讓 `spec_from_file_location` 回傳 None，改用 `SourceFileLoader`。
- 誤報檢查：對 hermes 上 57 支 `.py` 跑 smoke，鏡像內 21 檔只有 1 個失敗（見下）；其餘失敗為不在鏡像內的腳本，缺 `dotenv/pandas/yfinance/PIL/markdown`（hermes 系統 python 無這些套件，推測它們用別的 venv 執行，未驗證）；這些檔不屬部署範圍，若將來納入須先處理依賴搜尋路徑。
- 既有缺陷已處理（2026-12-27 後續）：見 §7.2。
- 正式環境：只做 `check`／`init`（21 檔 SYNC），未 apply。
- 排程證據（`systemctl --user list-timers`）：`impact-radar-hermes-sync.timer` 下次 2026-12-27 09:20；手動 start 對應 service 結果 `Result=success`、`ExecMainStatus=0`。同列：verify-morning 08:10、verify-trend 15:05。

### 7.2 EXECUTOR_SCRIPT 缺陷查證與修正
- 查證：`global_impact_radar_unified.py` 的 `openclaw_shell_call()` 只被 `call_ai()` 在 `provider_name == "o2"` 時呼叫；但 `LLM_PROVIDERS` 只有 `"hermes"` 一個鍵（檔內無任何地方新增 "o2"），所以該路徑目前**是死碼、未啟用**（hermes 排程每次實際走 `hermes_llm_call`）。若日後加回 "o2" 就會 NameError。`openclaw_executor.sh` 在 hermes 上仍存在（`~/my_knowledge_vault/scripts/`）。
- 處置（選「正確定義」而非刪除，改動最小、不移除功能）：在 `LLM_PROVIDERS` 前加 `EXECUTOR_SCRIPT = os.path.expanduser("~/my_knowledge_vault/scripts/openclaw_executor.sh")`，與 `new_trend_collector.py` 同定義。`hermes_deploy.py` 的 `SMOKE_ALLOW` 已清空。
- 狀態：**只改 repo 鏡像**；hermes 實機尚未套用（`check` 顯示該檔 AHEAD，其餘 20 檔 SYNC）。依紅線不在 12-27 真跑前動正式腳本，套用請人工 `hermes_deploy.py apply --only vault-scripts/global_impact_radar_unified.py`（因未啟用路徑，不套用也不影響產線）。每日 09:20 check 在套用前會因此回報一筆 AHEAD。
- 沙盒回歸（hermes 上副本，已刪）：unified 修正版在無白名單下通過 smoke 並部署（回讀 `EXECUTOR_SCRIPT` 存在）；T5a（不存在模組）、T5b（未定義名稱）仍被擋下並還原；T5c（執行期 raise）仍擋不住，同 §7.1 限制。
