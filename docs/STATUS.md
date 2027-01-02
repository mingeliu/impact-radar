# impact-radar 目前狀態（以下各節新到舊；首段摘要是 2026-12-20 舊狀態，現行時程見 ARCHITECTURE §4）

> 結論：晨報主產線、深度版 v2、新趨勢頁、兩條影音線（晨報 06:00 產製最多 3 則、07:10／07:25／07:40 各發一則、新趨勢 14:00）與四平台發布（YouTube／FB／Threads／IG）**程式與排程皆已就緒並啟用**；但 04:00 新選題路徑、14:00 新趨勢影片、Threads／IG 真發布**尚未有過真實排程執行**，首次驗證在 2026-12-21。文件、`video/` 本機程式、憑證清單皆已入庫；hermes 與 claude-a1 兩台憑證已加密備份並還原驗證。
> 架構與還原方式見 `ARCHITECTURE.md`。本文件不含任何金鑰值。

## 2027-01-02 週長片記憶體護欄修復、渲染與 post_check 修補、01-03 場次補產排程上傳（task_be0248fef17b；claude-a1 已部署）
- **根因一（記憶體護欄，前手已修 `634d26aa`）**：單一起跑門檻 6.5GB 高於本機常駐占用後的平時可用量（~6.4GB），`#1` 逾時改 `#6` 仍同因卡住。已改分階段門檻（配音 4.5GB／渲染 3.0GB）、產腳本不等記憶體、`MemoryShort` 不重試不換題。
- **根因二（渲染漏匯入，本次修 `5c53e431`）**：前手背景補產 `#1` 完成腳本與 145 句 BV2 配音後，於 `longform_render.build()` 報 `NameError: name 'subtext' is not defined`（12-30 `fe223c8d` 漏 `import subtext`）。順手修 `post_check.narration_lines()`：長片改讀 `script.json` 的 `lines`（原找 `lines.txt` 會誤報字幕截斷 FAIL）。
- **補產與複看**：沿用 145 句 BV2 wav 完成渲染（`580.6s`、`1920x1080`、`-14.1 LUFS`、真峰值 `-1.8 dBFS`）；抽幀 7 張＋縮圖逐張看過，標題／章節／數據卡／無標點字幕／底部揭露皆完整無黑邊；`frame_words` 0 命中；內容與佇列 `#1`（`玻璃基板台廠進度：誰在量產、誰還在驗證？`）11 條查證事實一致。
- **排程上傳與回讀**：`https://youtu.be/3L99_ZwgiwM`（`id=3L99_ZwgiwM`），API 回讀 `privacy=private`、`publishAt=2027-01-03T11:00:00Z`（`2027-01-03T19:00:00+08:00`）、`seconds=581`、`upload=processed`、`processing=succeeded`、`ai_disclosure_in_desc=true`；佇列 `#1` 已標 `uploaded`（`82e4b712`）；正式 `post_check` PASS（FAIL 0／WARN 0）。自訂縮圖 API 回 403（非阻斷），`thumb.png` 保留本機。
- **驗證與回復**：`tests/test_longform.py`、`test_longform_marker.py`（19 項）、`test_subtitle_post_check.py` 全過；本機部署與 repo `cmp` 一致、`hermes_deploy.py check` 全 SYNC。備份 `~/work/backups/longform-20270102/`。
- **待驗／未驗證**：配音聽感未由真人聽過；01-03 19:00 自動公開與 19:20 `verify` 標 `done`；自訂縮圖（403 未上）；下週六 17:00 排程端對端實跑。
- 報告：claude-a1 `~/work/reviews/longform-20270102.md`。

## 2027-01-02 影片語音音量調高到 -14 LUFS（task_fe0753b2675a；claude-a1 已部署）
- 改前：成品 -16.0 LUFS／真峰值 -1.3～-1.8。改後目標 -14 LUFS、真峰值 ≤ -1（`ARCHITECTURE.md` 響度段）。音色未改。
- **沒有背景音樂**：成片音軌只有旁白一軌，所以沒有「壓低背景音樂」可做。
- 同素材對照（原始渲染檔重做）：01-02 三則與 12-28 新趨勢 -14.0～-14.1 LUFS、真峰值 -1.7～-1.8，畫面串流雜湊相同。樣本 `~/work/reviews/vol-20270102/`。聽感未由人聽過。
- 已發布影片未改。**本週長片（01-03 場次）不在本次範圍**：改檔時產製程序已在跑、仍用舊的 -16 檢查（`redesign.loud16` 暫留給它，之後可刪）；該程序 18:00 第 1 次因記憶體不足失敗、重試中，能否產出未知。
- 驗證：新 `video/tools/test_loudness.py` 通過；全部 33 支中只剩 `test_frame0.py` 失敗（`narration.check_stocks` 擋下 12-28 舊素材的泛稱，本次未動該模組）。
- 回復：claude-a1 `~/work/backups/vol-20270102/` 覆回。
- **待驗**：01-03 05:30 晨報、14:00 新趨勢真實出片響度與聽感。
- 報告：claude-a1 `~/work/reviews/vol-20270102.md`。

## 2027-01-02 01-03 晨報第一則：AI 光模組高頻石英四檔進度對照（task_980faf523115；已部署）
- 只在 01-03 生效：`manual-20270103-quartz-optical`（第一則，版式 B 4 列，預定 07:10）；其餘兩則照自動選題，同題候選由 `exclude_regex` 剔除。未發布、未改排程與程式。
- 口徑：312.5MHz 元件價值估 2–2.5 倍、600MHz 以上估 5–7 倍（基準 800G／156.25MHz）是本土投顧推估、非實現。晶技 3042 已認證（媒體轉述投顧報告，未查到公司公告）、泰藝 8289 已出貨、希華 2484 小量交貨、台嘉碩 3221 認證中；不可寫成四家都接單。「客戶捧現金」僅泰藝單一轉述，未寫入。
- 來源：FTNN 12-28（news/608788）、鏡週刊／三立（setn_1963408）、MoneyDJ 11-13。
- 版式 B：`config.json` `layout_board` 加 `2027-01-03`（claude-a1 與 repo 同雜湊 `599d18d717ac26d2`）。
- 驗證：hermes `manual_events.json` 與 repo 同雜湊（`5ea1668ab2b37474`），01-03 生效、01-02／01-04 不帶入；暫存目錄股價注入（四檔）、`validate --pre` 通過（01-02 兩則墊檔）；未發布預覽片 62 秒抽幀看過；4 支相關測試通過；`hermes_deploy.py check`、`hermes_sync.sh check` 一致。
- 撤除：01-03 03:00 前刪該條目並 scp、刪 `layout_board` 的 `2027-01-03`；備份 hermes `~/.hermes/deploy_backup/20270102-quartz/`、claude-a1 `~/work/backups/topic-quartz-20270102/`。
- **待驗**：01-03 03:00 選題、05:30 出片、07:10 發布；當日網頁（尚未建置）；配音未聽。
- 報告：claude-a1 `~/work/reviews/topic-quartz-20270102.md`。

## 2027-01-02 IG 字卡空白＋影片泛稱受益／承壓（task_f6e8bfbc1251；claude-a1 已部署，01-03 起生效）
- IG 晨1／晨3 `ig_package` 空白：不是漏記。兩則沒有帶代號的個股，`ig_card()` 回 None，字卡沒蓋。現在這種晨報只蓋結論句；沒蓋字卡一律記 `none`。
- 回填：`2027-01-02`、`2027-01-02-e3` 的 `state/*.ig.json` 與 `analytics/posts.csv` 記 `none`（兩支已發布影片確實沒有字卡）。備份 `~/work/backups/anom-0102/`。
- 影片：01-01 守門只管標題／說明，旁白與回顧卡仍唸「長線持股人／追高重押者」。現在同一個股標準套到旁白與畫面，並加守門 `narration.check_stocks`（`ARCHITECTURE.md` §3.14）。族群型題目（如「AI伺服器供應鏈」）的影片不再出受益族群卡。
- **已發布的 01-02 影片與貼文未改**。片尾追蹤句「先看誰受惠、誰承壓」是固定口號，未改。
- 驗證：32 支測試 31 過，`test_frame0.py`「關鍵詞不截詞」為既有；54K（看板版）與第三則（A 版）用當日素材渲染抽幀看過，沿用舊配音、聽感未驗。
- **待驗**：01-03 05:30 出片與 07:10 起 IG 發布；14:00 新趨勢 marker 寫入。
- 報告：claude-a1 `~/work/reviews/anom-0102.md`。

## 2027-01-01 01-02 晨報第二、三則：台積電傳漲價、輝達傳投三星電機基板（task_f6acfaa9d8b9；hermes 已部署）
- 只在 01-02 生效：`manual-20270102-tsmc-price`（第二則，預定 07:25）、`manual-20270102-nvda-semco-substrate`（第三則，預定 07:40）；加上第一則 54K，三則全是人工事件、不含自動選題。未發布、未改排程與程式。
- 口徑：台積電 Q1 先進製程漲 5–10% 是**傳出、非公告**（中央社 udn 9974879）；「AI 客戶接受、Android 手機晶片廠難轉嫁」是台經院劉佩真分析。輝達約 68 億美元投三星電機基板是**韓媒消息、非公告**（中央社 202701013003 引韓國經濟日報）；2.5 倍是三星電機＋揖斐電＋欣興**三家合計**（2026-10 GTC 柏林宣布、3 年內），不可寫成欣興拿新訂單。
- 驗證：hermes 與 repo 同雜湊（`2ecebcf6f72e4240`）；01-02 載入三則、01-01 原三則、01-03 無；暫存目錄演練選題順序、股價注入（2330）、`validate --pre` 通過；`hermes_deploy.py check` 全 SYNC、`hermes_sync.sh check` 一致；未發布預覽片（61／57 秒）抽幀看過。
- 撤除：01-02 03:00 前刪該兩條目並 scp；hermes 備份 `~/.hermes/deploy_backup/20270101-tsmc/`、claude-a1 `~/work/backups/topic-tsmc-20270101/`。
- **待驗**：01-02 03:00 選題、05:30 出片、07:25／07:40 發布；當日網頁；配音聽感未聽。
- 報告：claude-a1 `~/work/reviews/topic-tsmc-20270101.md`。

## 2027-01-01 網站新趨勢頁／FB 主文改自然敘事（task_5ff07811b5ad；hermes＋claude-a1 已部署）
- 頁面與 FB 摘要拿掉「四維度分析／四個重點／I.～IV. 章名」，守門與影片同一支 `frame_words.py`（`ARCHITECTURE.md` §3.15）。舊 57 篇只換版面、內文不動；已發布的 FB 貼文未改。
- 驗證：`test_flow_web.py` 全過；33 支測試 32 過（`test_frame0.py`「關鍵詞不截詞」為既有）；390px 截圖看過；`hermes_deploy.py check` 全 SYNC、`hermes_sync.sh check` 一致、手動兩檔雜湊一致。
- 回復：hermes `~/.hermes/deploy_backup/20270101-flowweb/`（`trend_page.py`、`new_trend_publisher.py`、`new_trend_collector.py`）、claude-a1 `~/work/backups/flowweb-20270101/`。
- **待驗**：01-02 04:00 分析、12:45 發佈（FB 摘要實際貼出）。
- 報告：claude-a1 `~/work/reviews/flow-web-20270101.md`。

## 2027-01-01 影片敘事不報幕（task_f97a72539f6b；claude-a1 已部署，01-02 起生效）
- 今天四支已發布影片含框架字眼：晨報三支「先留一個問題／答案最後揭曉／答案揭曉」（旁白、字幕、大字卡）；新趨勢另有「第一～四維度」、「維度 N/4」章節條、「4 個維度拆解」、「完整四維度分析」。**已上架的影片與貼文未改**。
- 改法：章節結構只留程式內部；中段自然問句、結尾直接結論；新增守門 `frame_words.py`（命中即不出片並告警）。詳 `ARCHITECTURE.md` §3.15。配音聲音未改。
- 驗證：32 支測試 31 過，`test_frame0.py`「關鍵詞不截詞」FAIL 為改動前既有；三支素材舊新對照渲染抽幀看過（沿用舊配音 wav，只驗畫面）；`hermes_deploy.py check` 全 SYNC、`hermes_sync.sh check` 一致。
- 回復：claude-a1 `~/work/backups/flow-20270101/` 覆回（整批一起覆回；`frame_words.py` 是新檔，留著無害）。
- **待驗**：01-02 05:30 晨報、14:00 新趨勢真實出片；新句子的配音與聽感沒有人聽過。
- 報告：claude-a1 `~/work/reviews/flow-20270101.md`。

## 2027-01-01 影片斷點改依內容調整（task_aeb6c0bf4256；claude-a1 已部署）
- 原本：句後只有 0.45（鉤子後／名單前）、0.55（含任何數字）、0.2 三級；結論前多為 0.2，句內完全靠配音自帶停頓。
- 現在：數據密集句後 0.8、結論句前 0.7、轉折前 0.5；句內在標點的既有靜音補到 0.35–0.6；一般句仍 0.2。參數 `config.json` `pause`，`false` 關閉（`ARCHITECTURE.md` §3.11）。聲音未改（只補靜音）。
- 片長（16 支現存 wav 模擬）：+0.5～3.3 秒（0.9～5.6%），最長 69.6 秒。`fit_len` 同步用新停頓估長。
- 驗證：`test_pause.py` 15 項 PASS；語音辨識抽查補靜音位置落在標點；版式 A／看板舊新對照出片（音軌與建置時間軸差 <0.02 秒、抽幀看過），新趨勢只建置未出片。hermes 24 檔 SYNC、`hermes_sync.sh check` 一致。
- 回復：`config.json` `"pause": false`，或 `~/work/backups/pause-20270101/` 覆回。
- **待驗**：01-02 05:30 真實出片；聽感未由人聽過。
- 既有問題（非本次）：`tests/test_frame0.py`「關鍵詞不截詞」1 項 FAIL，改動前即如此。
- 報告：claude-a1 `~/work/reviews/pause-20270101.md`。

## 2027-01-01 01-02 晨報第一則：13 大投顧 2027 高點中位 54K（task_a5b2105f5f43；已部署）
- 只在 01-02 生效：`manual-20270102-broker-54k`（第一則，版式 B 4 列，預定 07:10）；其餘兩則照自動選題。未發布、未改排程與程式。
- 口徑：經濟日報 9974065 的 13 大投顧（高點 50K–57K 中位 54K、低點 32K–48K 中位 37K，封關 38835 → +39%／-4.7%）。工商時報 12 家（高點 52K–57K）是另一份彙整，不可混用。4.7% 是中位低點，區間最低估 32K＝-17.6%（文內已寫明）。台新：上半年偏磨；不可寫成一致立刻上攻。
- 版式 B：`config.json` `layout_board` 加 `2027-01-02`（claude-a1 與 repo 同步）；備份 `~/work/backups/topic-54k-20270101/`。
- 驗證：hermes `manual_events.json` 與 repo 同雜湊（`9ef763a7567fff40`），01-02 生效、01-01／01-03 不帶入；`validate --pre`（暫存目錄，本則＋01-01 兩則墊檔）通過；`hermes_deploy.py check` 24 檔 SYNC、`hermes_sync.sh check` 一致；未發布預覽片 69 秒抽幀看過。
- 撤除：01-02 03:00 前刪該條目並 scp；hermes 備份 `~/.hermes/deploy_backup/20270101-54k/`。
- **待驗**：01-02 03:00 選題、05:30 出片、07:10 發布；當日網頁（尚未建置）；配音未聽。
- 報告：claude-a1 `~/work/reviews/topic-54k-20270101.md`。

## 2027-01-01 晨2／晨3 貼文修正、S.6088 稿查核（task_85c4b015f4eb）
- 已改並回讀：YouTube `QMgkM6_Bo5A`、`N_VOgRSqscw` 標題／說明／標籤；FB Reels `1485384316909291`、`1739996764352016` 說明。泛稱受益／受害已移除。
- 改不到（仍有泛稱）：IG 晨2／晨3 說明、Threads 四則、影片畫面與配音。未刪文。
- S.6088 稿：移除無出處推論；改掉錯掛給「中央社訪問的學者」的說法（實際受訪者是 Counterpoint 黃紹庭）；補 12/18 實體清單（與本法案分開）。hermes 已換檔、網頁重建回讀；14:00 影片讀新稿。
- 備份 claude-a1 `~/work/backups/fix-20270101-posts/`。12:45／14:00 發布另行查核。

## 2027-01-01 01-01 異常修正＋出口管制趨勢題（task_dccb4cf8377a；claude-a1＋hermes 已部署）
- 大字卡 WARN：`post_check` 誤報（提問卡裝飾「？」黏到第一行），畫面本身無標點；已修。
- 泛稱受益／承壓：只有帶代號的個股才寫進影片標題、說明與鉤子（`ARCHITECTURE.md` §3.14）。**已上架的晨 2／晨 3 標題、說明未改**。
- 01-01 網頁第三則已補「上市櫃」與浩鼎 520.37%、競國 270.73%（不在經濟日報名單）；hermes 備份 `deploy_backup/20270101-top10-wording/`。
- 趨勢注入：hermes `new_trend_analysis/2027-01-01/01_raw_0_export_control.txt`（S.6088，眾院 331:0、川普不簽不否決）。寫「即將生效」，1/1 與 1/2 兩說並列。網頁 `/trend/2027-01-01` 已上線（390px 實看）；預覽片抽幀看過後移出，14:00 排程重新產製。
- 撤除趨勢題：12:45 前把該檔移到 `~/.hermes/deploy_backup/` 並重建網站。
- **待驗**：12:45 FB 發佈、14:00 影片與四平台發布；01-02 起晨報標題守門的實際產出；S.6088 正式生效公告（未查到）。
- 報告：claude-a1 `~/work/reviews/fix-20270101.md`。

## 2027-01-01 ETF 落地頁加「下一期除息公告」（task_ada07dec517a）
- 0056 2027Q1：最後買進 01-21、除息 01-22、發放 02-23、預估每單位 1.72、實際待公告（01-20）；已用中央社 202612310217 核對。0050／00878／00919／00918 下一期列「待公告」。
- 資料在 `video/etf-calendar-builder/announced.json`（人工維護），頁面、`go/*`、Excel 新工作表「下一期公告」、`data.json` 由 `build_etf.py` 產生；歷史 CSV 不放預估值。公告日前資料源若先出現同期列，不當實際金額。
- 改 `announced.json` 或程式後要複製到 `~/work/etf-calendar/`（06:20 timer 跑那份）、重建、commit／push。備份 `~/work/backups/etf-refresh-20270101/`。
- llm-wiki 的免費版 xlsx／一頁版未直接上架（下載檔仍是本站建置版）；**付費包不得放上公開站**。
- **待辦**：01-20 實際金額公告後填入——資料源有該列才會自動帶出，timer 只在歷史 CSV 有變時推送；當天需人工確認並更新查證日期。
- 報告：claude-a1 `~/work/reviews/etf-refresh-20270101.md`。

## ⚠️ claude-a1 產線目錄不可刪清單（清磁碟前必讀）
事故根因（2026-12-29 查明）：12-28 晚磁碟 92% 清理時，下列前三個目錄被誤判為試點目錄刪除。
- **不可刪**（皆在 `~/work/`）：`impact-radar-video`（含 `venv`、`vendor`、`state`）、`trend-video-sched`、`impact-radar-video-hyperframes`、`social-publish`、`analytics`、`etf-calendar`、`tts-env`、`repos/impact-radar`。完整必要路徑以 `video/tools/dir_guard.py` 的 `REQUIRED` 為準（涵蓋前三個目錄；2026-12-29 實跑 18 項齊全）。
- **清理前查證**（任一步有命中就不刪；名字像試點／暫存不算依據）：
  1. timer／service：`systemctl --user list-timers --all`，再 `grep -rn "<目錄名>" ~/.config/systemd/user/`
  2. cron：`crontab -l | grep "<目錄名>"`
  3. 程式互相引用：`grep -rn "<目錄名>" ~/work/repos/impact-radar/video ~/.local/lib/impact-radar`
  4. 使用中的檔案：`lsof +D <目錄> 2>/dev/null`（只看得到自己權限內的程序；沒命中不代表沒人用，排程未執行時本來就沒有開啟檔）
  5. 要移走時丟資源回收筒（`gio trash`），不 `rm`；移完跑 `python3 -I ~/.local/lib/impact-radar/dir_guard.py --no-notify`

## 2026-12-31 01-01 晨報第三則：2026 台股十大飆股（task_2fcac8ee0063，全權授權；已部署）
- 只在 01-01 生效：`manual-20270101-top10-gainers`（第三則，預定 07:40）。01-01 三則全是人工事件，不含自動選題。未發布、未改排程。
- 口徑：經濟日報 9973507；10 檔漲幅＝2025-12-31→2026-12-31 收盤價比（**未還原除權息**），以證交所／櫃買中心收盤行情逐檔相符。全市場複算另有浩鼎 4174（520.37%）、競國 6108（270.73%），兩檔 2026 年辦過減資、不在經濟日報名單（排除原因該報未說明，屬推論）。不可混用還原股價口徑（聯友金屬他媒 548.8%）。
- 受益／承壓只寫族群推論（年初持股人／短線搶進者），十檔不列為受益股；因此網頁個股表為空，十檔寫在摘要。
- 版式 B（`config.json` `layout_board` `2027-01-01-e3`，claude-a1 與 repo 同步）；`redesign_board.py` 新增：排行超過 6 列改兩欄、結論條超過 2 行併兩行（舊行為不變）。
- 驗證：hermes 暫存目錄演練三則順序與 `validate --pre` 通過；建站解析三則標題正確、時序各 3 段；線上渲染器＋配音出片抽幀看過（62 秒）；`hermes_deploy.py check` 24 檔 SYNC、`hermes_sync.sh check` 一致。
- 撤除：01-01 03:00 前刪該條目並 scp；hermes 備份 `~/.hermes/deploy_backup/20261231-top10/`；claude-a1 備份 `~/work/backups/topic-top10-20261231/`。
- **待驗**：01-01 03:00 真實產出、05:30 影片、07:40 發布；網頁頁面與配音未看／未聽。
- 報告：claude-a1 `~/work/reviews/topic-top10-20261231.md`。

## 2026-12-31 大字卡千分位截頭＋詞表保留 Google（task_ff38eb03fedd；claude-a1 已部署）
- 根因：`hfvideo.NUM` 不認千分位逗號，「9,871.67點」從「871」開始匹配（億、元同樣中）；另有字數上限會丟掉較長的逗號數字。修 `hfvideo.py`、`redesign.py`、`redesign_board.py`。
- `zh_glossary.json` 移除 Google→谷歌（旁白、字幕、標題保留原文）；`retention.py` 公司名單補 `Google`。其他詞不變。
- 同類缺陷：`social-publish/platform_copy.py` 把「9,871點」切成「9，871點」進 YT 標題（已修）。Google 原文字較長使 A 版開場鉤子變 5 行、大數字壓到字幕：`redesign.hook_fit` 5 行以上縮字（4 行內不變）。
- 守門 `video/tools/test_number_card.py`（舊版大字卡部分 35 項 FAIL、新版全過）。回復：`~/work/backups/numcard-20261231/`。hermes 端無程式改動。
- 01-01 兩則事件內容未動；**待驗**：01-01 05:30 真實出片與發布；Google 的配音念法沒有聽過。

## 2026-12-31 01-01 晨報兩則人工事件：TPU 產量傳聞、台股年漲紀錄（task_767618a20244，全權授權；已部署 hermes）
- 只在 01-01 生效：`manual-20270101-tpu-volume-mediatek`（第一則，版式 A）、`manual-20270101-taiex-year-record`（第二則，版式 B 排行板）。未發布、未改排程與程式。
- TPU 口徑：產量追平（路透引述知情人士）、Meta 租 Crux AI 產能、聯發科 160 億美元（公司預期）、60→400 萬顆（小摩估，二手轉引）不可混比，皆未實現。鉤子句首加「傳」。
- 年漲：12-31 收 38835.27，全年 +9871.67 點（34.08%），**未達萬點**；紀錄指年度漲點。
- 版式 B：claude-a1 `config.json` `layout_board` 加 `2027-01-01-e2`（4 列）；repo `video/impact-radar-video/config.json` 同步；備份 `~/work/backups/topic-tpu-20261231/`。
- 撤除：01-01 03:00 前刪 `manual_events.json` 兩條並 scp；hermes 備份 `~/.hermes/deploy_backup/20261231-tpu/`。
- 出片時發現的兩項缺陷（大字卡千分位截頭、Google 轉「谷歌」）同日已修，見上一節。
- **待驗**：01-01 03:00 真實產出、05:30 影片、07:10／07:25 發布。
- 報告：claude-a1 `~/work/reviews/topic-tpu-20261231.md`。

## 2026-12-31 建站解析「影響時序」截斷修復（task_ce76c7c076c2；hermes 已部署、歷史頁已重建上線）
- 根因：`parse_timeline` 用 `[^短中長]+` 抓內文，句中任一「短／中／長」字（中國、短期、成長）即截斷，下一段時序也可能整段消失。改為取到下一個時段標記或行尾。
- 歷史影響：線上 40 個晨報日頁（2026-05-17～12-31）；時序 256 → 266 條。12:45 趨勢發佈整站重建（`8a0e782e`）後逐頁回讀，40 頁與 repo 一致；06-15、12-18 截圖實看。深度版、影片旁白不走此函式，不受影響。
- 驗證：`test_site_parse.py` 新增 4 項（舊版 FAIL、新版 PASS）；`hermes_deploy.py check` 全 SYNC；備份 hermes `deploy_backup/20261231-121208`。
- 仍在（非解析問題）：09-09 有一則原始報告本身就斷在「跨宗教文化觀光成」且缺「短」段。建站每次 `keywords` 順序隨機，約 200 頁無實質變動也會改檔（本次未處理）。
- 上一節「既有缺陷未修」就此結案。
- 報告：claude-a1 `~/work/reviews/trunc-20261231.md`。

## 2026-12-31 晨 3 口徑修正、大字卡、點擊口徑、趨勢注入（task_1f673118f96e，全權授權；claude-a1＋hermes 已部署）
- **晨 3 更正**：上游標題是「有人提議拿台積電開刀」，生成稿寫成「遭陸鎖定／擬」。已改網站（當日頁、個股頁、標籤頁，線上與本機建置一致）、YouTube `kCr1P9CK-28` 標題與說明、FB Reels 說明與影音版動態（回讀一致）。**改不到**：已上架影片畫面／配音、IG 說明、Threads 兩則（API 不支援編輯；未刪文、未補發）。備份 hermes `deploy_backup/20261231-e3-wording/`。
- **生成守門**：`report_guards.mark_unverified`（`ARCHITECTURE.md` §3.13），03:00 起生效。
- **大字卡**：去標點、按詞分行；今天三支舊片重新檢視為 WARN「大字卡標點」（片子未重出）。`posts.csv` 加 `post_check_items`／`post_check_at`。
- **點擊口徑**：非 bot ≠ 真人。12-31 非 bot 37 中 15 標「疑自動抓取」；xlsx 非 bot 3 筆全被標，真下載應讀 0（推論）。
- **趨勢注入**：hermes `new_trend_analysis/2026-12-31/01_raw_0_porcupine_act.txt`（豪豬法案已於美東 12-30 簽署）。**夜盤跌 720 點題未放**：一天只發一篇，且 14:00 出片時封關已收盤。
- 驗證：新增 `test_unverified_guard.py`、`test_bigcard.py`、`test_click_flags.py` 與既有測試通過；新碼沙盒渲染晨 1、晨 2、趨勢抽幀看過（未發布）。回復：claude-a1 `~/work/backups/fix-20261231/`、hermes `deploy_backup/20261231-112437`、`-112518`、`20261231-unverified/`。
- **既有缺陷未修**：建站解析「影響時序」遇到句中「中」字（如「中國」）會截斷。
- **待驗**：12:45 趨勢發佈、14:00 趨勢影片、01-01 03:00 守門實際產出與 05:30 大字卡。
- 報告：claude-a1 `~/work/reviews/fix-20261231.md`。

## 2026-12-31 完播率三招（task_3ebe772dae33，使用者提供；claude-a1 已部署、hermes 已部署）
- 做法與開關見 `ARCHITECTURE.md` §3.12；`config.json` 設 `"retention": false` 整組退回。配音聲音未改。
- 同素材 A／B（12-31 晨報三支＋12-30 新趨勢；A＝舊碼成片）主舞台超過 3 秒無變化：7／7／6／6 段 → 0／1／0／0 段（那 1 段是取樣落在淡出格的誤判，抽幀確認有換卡）。
- **片長**：晨報 64.8→64.1、65.0→66.9、56.5→62.3 秒；新趨勢 58.6→64.4 秒（多了問題句，且鉤子變短後多收一句原本被字數預算裁掉的內文）。
- 部分畫面是同一段文字靠反色／進度點換畫面，不是新內容。**完播率成效沒有量過**。
- 驗證：`test_retention.py` 與既有測試通過；`test_frame0.py`「關鍵詞不截詞」一項在改動前即 FAIL，未處理。
- 回復：claude-a1 `~/work/backups/completion-20261231/`（另刪 `retention.py`）；hermes `python3 video/tools/hermes_deploy.py rollback`。
- **待驗**：今日 14:00 新趨勢首次真實排程、2027-01-01 05:30 晨報；04:00／03:00 新 prompt 的實際產出。
- 報告：claude-a1 `~/work/reviews/completion-20261231.md`。

## 2026-12-30 12-31 晨報第二則注入：封關前籌碼背離（task_443847cf8f22，全權授權；已部署 hermes）
- 事件 `manual-20261231-close-chips-divergence`，只在 12-31 生效、排在矽晶圓題之後（第二則，預定 07:25 發）；未發布、未改排程與程式。未放新趨勢批次：12:45／14:00 時 12-31 已收盤，12-30 數字過時。
- 鉤子改為「指數漲301點站回39,000，外資提款164億、淨空單10.45萬口，封關前誰撐盤？」：原稿「封關日」有誤（封關日是 12-31，資料是 12-30）、「空單」應為淨空單、原長度會讓 YT 標題截斷。
- hermes `manual_events.json` 與 repo 同雜湊（`c911484eb72834fb`）；備份 `~/.hermes/deploy_backup/20261230-191730-closechips/`。撤除：03:00 前刪掉該條目。
- 核對：證交所（指數、三大法人、成交值、台積電、休市表）、期交所（淨空單）、Newtalk、中央社 202612300162；taiwannews 6494628 回 403 未讀到。
- 驗證：hermes 暫存目錄演練 12-31 排第二、01-01 不入選；股價注入、`validate --pre` 通過；旁白、YT 標題組稿與建站解析看過（受益股只有 2330）。
- 演練副作用（已處理）：`fallback_coordinator` 會呼叫根目錄寫死的 `inject_prices.py`，在正式目錄建出空的 `2026-12-31`，已移到上述備份區。
- **待驗**：12-31 03:00 真實產出、05:30 影片、07:25 發布；網頁版面與配音未看。

## 2026-12-30 下午資料同步落後＋大字卡截半（task_68e3cac1158a，全權授權；claude-a1 已部署）
- **同步根因**：`threads_posts.csv`、`clicks_long.csv` 只在 23:40 完整收數寫入，查核後的 `--posts-only` 只寫 `posts.csv`。現在三檔都寫（08:10／15:05／23:40）；15:18 手動跑一次補齊（threads 今日 8 列、clicks 含下午段），llm-wiki `3786c13b`。
- **大字卡根因**：退路取字幕段前 6 字（「我判斷這條」「AI智慧」「Mistra」）。改為 pick_kw 詞組，否則整個子句分行縮字；看板版只收完整子句。長子句卡片與字幕內容重疊較多。
- 驗證：`test_card_word.py`、新增 `test_posts_only.py` 與既有測試全過；線上渲染器用 12-29 趨勢、12-29 e3（看板）、12-30 e2（A）既有配音重出抽幀看過（未發布）。回復：`~/work/backups/sync-fix-20261230/`。
- **未驗證**：08:10／15:05 單元實際觸發新步驟（明日首次）、12-31 晨報實際產出的大字卡。

## 2026-12-30 AI 揭露行下移（task_2dae100434f4，使用者截圖指正；claude-a1 已部署）
- 直式三版型（晨報 A/B、看板、新趨勢 RT）揭露行由 y1420–1478 移到 y1600–1655（下方空白 442→265px），40→38px（390px 寬手機約 13.7px）；常數 `redesign.FOOT`。配音、字幕、其他版面未改。
- 驗證：`video/tools/test_foot_pos.py`（舊版 4 版面皆 FAIL、新版皆 OK）；線上程式用今日既有配音重出三支片抽幀看過（未發布）；截圖與報告 `~/work/reviews/disclosure-pos-20261230*`。
- **未驗證**：各平台 App 實機遮擋——新位置低於原假設的內容安全區底線 y1500，標題／說明較長時可能蓋到揭露行（各平台文案另有 AI 揭露）。
- 今日 14:00 已發的新趨勢片與三支晨報仍是舊位置；自 12-31 05:30 產製起生效。回復：claude-a1 `~/work/backups/disclosure-pos-20261230/`。

## 2026-12-30 12-31 晨報人工事件注入：矽晶圓漲價鏈（task_437cfbc03755，全權授權；已部署 hermes）
- 事件 `manual-20261231-silicon-wafer-price`「矽晶圓全尺寸漲價，台積電之後輪到它？」只在 12-31 生效、排第一則；今日 14:00 DRAM 影片未動，未發布、未改排程與程式。
- hermes `manual_events.json` 與 repo 同雜湊（`eeb70405dff93300`）；備份 `~/.hermes/deploy_backup/20261230-133455-wafer/`。撤除：03:00 前刪掉該條目。
- 查證：徐秀蘭談話日期是 **12-21**（非 12-29）；漲幅未公布；預付僅部分客戶；華視來源回 403 未讀到，改以經濟日報、自由財經、中央社交叉核對。12-30 收盤：6488 571、6182 61.3、5483 161.5、3532 199（四檔衝高回落，已寫入內文）。
- 驗證：hermes 實機選題（暫存目錄）12-31 排第一、01-01 不入選；股價注入 4 檔、`validate --pre` 通過、建站解析出 4 檔受益股；旁白 357 字、YT 標題組稿已看。
- **待驗**：12-31 03:00 真實產出（注入股價預期為 12-30 收盤）、05:30 影片渲染、07:10 起發布；網頁版面與實際配音未看。受害方為族群項、無代號，網頁受害股表為空（同前幾則人工事件）。

## 2026-12-30 字幕去標點、節奏 v2、上架後逐支檢視（task_3ca4ed6c5d70，使用者指示；claude-a1 已部署）
- 字幕與結論條不帶標點；旁白稿與配音未改。順帶修掉繁體詞被拆行（金／鑰、地／緣、雷／達）。規則見 `ARCHITECTURE.md` §3.11。
- 節奏 v2 已啟用（退回：`~/work/impact-radar-video/config.json` 設 `"rhythm": "v1"`）。同素材三支 A／B 總長差 ≤0.2 秒，字幕區空白 4.1～4.2 秒 → 1.5～2.6 秒。**觀看成效沒有量過**。
- 上架後檢視 `post_check.py`（晨報／新趨勢／長片發布後自動跑），SOP `POST-PUBLISH-CHECK.md`；紀錄 `~/work/analytics/post-check/`。
- 驗證：`python3 -B video/tools/test_subtitle_post_check.py` 與既有測試全過；線上程式走正式入口出三支片（未發布）。回復：claude-a1 `~/work/backups/subtitle-rhythm-20261230/`（另移走 `subtext.py`、`post_check.py`）。
- **未驗證**：今日 14:00 新趨勢首次真實排程（含發布後檢視，15:05 查核會帶出結果）、12-31 晨報三支、週末長片；Telegram 告警沒有實發測試（只確認 hermes 端函式可呼叫，行為測試用替身）。
- 中段大字卡詞組截半已於同日下午修復（見最上節）；片頭大標保留標點。
- 今日三支晨報在部署前已發，沒有檢視紀錄（15:05／週報顯示 WARN 屬正常）。

## 2026-12-30 追蹤鉤子＋標題公式（task_b96ec4385f69，使用者核准；claude-a1 已部署、hermes 24 檔 SYNC）
- 每支影音結尾聲明後加一句追蹤理由（旁白、字幕、結尾卡、YT／IG／Threads／FB 文案同一句）；YT 標題改「衝突＋台股傳導＋數字」。規則見 `ARCHITECTURE.md` §3.10。
- 句型只採研究筆記（llm-wiki `impact-radar-viral-research.md`）的連載型；對答案／認錯／拆下一族群句型產線沒有後續動作，未採用。
- 失敗沿用原結尾；關閉：`~/work/impact-radar-video/config.json` 設 `"follow_hook": false`（只關句子，標題公式仍在）。
- 驗證：`python3 video/tools/test_follow_hook.py` 與既有測試全過；實跑目錄用正式 TTS（只重配結尾句）＋渲染器出樣片（晨報 54.5 秒、新趨勢 59.6 秒），抽結尾格看過，未發布。
- A/B：`posts.csv` 加 `follow_variant`、`experiments.jsonl` 加 `follow_variant`／`follow_line`；2027-01-07 23:40 收數自動產 `~/work/analytics/reports/follow-hook-2027-01-07.md`。限制：沒有同期對照組、追蹤數個位數、與標題改版分不開。
- 回復：claude-a1 `~/work/backups/follow-hook-20261230/`（另刪 `follow_hook.py`、`follow_review.py`）、hermes `python3 video/tools/hermes_deploy.py rollback 20261230-120924`。
- 待驗：今日 14:00 新趨勢影片首次帶句子與新標題（15:05 查核）、12-31 05:30 晨報產製與 07:10 起發布、FB 動態貼文實發文字。

## 2026-12-30 B 欄歸因補齊（task_5da0d55e68a9，muse-b 審核結論）
- 導流連結帶 `topic=`，計數 Worker 依題材記數（舊連結、舊資料保留）。
- `first_comment` 缺 92 列＝非 FB 列（不適用），非漏記；另 30 則 12-26 前 FB 貼文實查未發。
- `posts.csv` 原本只有 23:40 寫，晨批最長晚 16.5 小時；改為晨報／新趨勢查核後即寫（排程時間未改）。
- 下載差 1：12-26 舊列未排除 `test`，改為每次重算。
- 驗證（11:45）：線上 Worker 已部署（`82bd1a0f`），無頭瀏覽器由落地頁 `topic=T0101` 下載，xlsx／csv 皆記 `fb`／`T0101`（bot=1）；今日晨批 18 列已寫入；`outcomes_daily` 12-26～29＝2/1/0/0；hermes 24 檔 SYNC。
- 定義與限制：`TWO-COLUMN-CHECK.md`「題材歸因、首則留言、即時入庫」。備份 claude-a1 `~/work/backups/attribution-20261230/`。
- 待驗：今日 14:00 影片帶 `topic`、15:05 與明日 08:10 的即時入庫。

## 2026-12-30 查核後續：排序選題啟用、個資清除、重點卡（task_b443e9fef515，使用者全權授權）
- **專案例外（定案）**：impact-radar 不限制中國大陸產品／模型，配音口音除外。
- **新趨勢「評分排序選題＋台灣來源」已啟用**（移除 hermes 兩個 `_off` 檔；上一節「待使用者決定」作廢）。還原：`touch ~/.hermes/gate_pick_off ~/.hermes/tw_sources_off`（原檔與 pool 備份 `~/.hermes/deploy_backup/20261230-gate-enable/`）。
- 實機 `--dry-run` 11:25：台灣來源 106 則、候選 125、過線 36、選 CES 台廠題（82.5 分）；去重照剔除 3 題；pool 與 12-30 目錄 sha256 前後一致；發佈器與影片取件仍是 DRAM 注入題。
- **個資**：現行樹移除個人信箱（`CREDENTIALS.md`、`unified.py` 的 git commit 信箱）、hermes 帳號名、Tailscale 位址、IG 代稱；部署工具改由本機 `pipeline.py` 推導主機。hermes 站台 repo 之後以 `noreply@example.invalid` 簽 commit。**歷史未改寫**：仍有約 342 筆 commit 的作者／提交者是個人免費信箱，檔案舊版本亦含上述值；清除需 `git filter-repo`＋強推（不可逆、兩台 clone 要重建），未做。
- **重點卡**：不再單獨顯示 `AI`／`IC`／`第N維度`／`一點`；新趨勢長卡自動縮字、結尾卡不再折行。測試 `tests/test_card_word.py`；DRAM 稿以正式渲染器出靜音樣片抽幀看過（未發布）。
- **未驗證**（不等待）：今日 12:45、13:00、14:00（15:05 `verify_run` 查）；12-31 04:00 新版 collector 首跑與台灣新聞題走完分析→發佈（明日查）。
- 觀察：排序會偏向台股新聞，可能與當天晨報同題（去重只比對前 7 天新趨勢稿，不比晨報）。

## 2026-12-30 全產線主動查核（task_1a2dfeb2e1f8）
完整查核表：claude-a1 `~/work/reviews/audit-20261230.md`。
- **更正下一節（同題去重）與 12-20「影子閘門／台灣來源」**：裝在 `vault-scripts/new_trend_collector.py`，但 04:00 cron 跑的是 `~/.hermes/scripts/` 那份，兩者**從未在正式排程生效**。本次移植到 `hermes-scripts/` 並部署（備份 `deploy_backup/20261230-111806`）：去重＋影子紀錄啟用、`--dry-run` 可用；排序選題與台灣來源以 `gate_pick_off`／`tw_sources_off` 關閉，**待使用者決定**。
- **施工失誤（已復原）**：11:17 以 `.sh --help` 測試，wrapper 不轉參數而真跑，多出一篇 jwasham 分析稿（多一次 LLM 呼叫、未發布）。已移到 hermes `deploy_backup/20261230-trend-accident/`、pool 標記還原、發佈器實跑仍選 DRAM 注入題；`gate_log/2026-12-30.jsonl` 留有一筆該次紀錄。兩支 wrapper 已改為轉傳參數。
- **告警缺口已補**：本機單元失敗無外送（12-29 etf／threads-queue／credwatch 靜默失敗）→ `OnFailure` 告警；hermes cron 失敗／逾時 → `health_alert.py`；整天沒出片 → `verify_run.py` 改 FAIL。
- **誤報已修**：新趨勢 15:05 查核每天把晨報 3 則算成重複；無事件日 health_alert 報「無產出」。
- llm-wiki 同步增列 `metrics_long.csv`、`experiments.jsonl`、`outcomes_daily.csv`（commit 3dc089dd）。
- 晨報／深度／新趨勢頁補「內容由 AI 自動整理」頁尾（下次建站生效，**尚未在線上看過**）。
- LLM：12-30 03:00 主模型 404→DeepSeek 成功；04:00 主模型成功；11:1x 單次探測主 200、第三層 200。屬間歇性。
- ~~備援 DeepSeek 與禁中國模型規則衝突~~ **此判定有誤**：impact-radar 是使用者明示「不限制大陸產品」的例外專案（配音口音除外），DeepSeek 第二層備援維持。
- **未驗證**：12:45／13:00／14:00 今日排程、12-30 三支 B 版欄位（23:40 收數）、12-31 04:00 新版 collector 首跑。

## 2026-12-30 新趨勢近 7 天同題去重（task_c5f1e8113efb）
- **根因**：`trending_topics.json` 只留 20 筆，被擠掉的題目失去 `analyzed` 標記，下次收集又當新題（qwen-code 12-26／28、GLM-4.5 12-24／27、Sentinel 12-22／29）。
- **做法**：`new_trend_collector.py`（`vault-scripts/`）挑題前比對前 7 天定稿檔；規則見 `ARCHITECTURE.md` §3.2。排程、發佈器、影片、注入檔未改。
- 測試 `python3 -I video/tools/test_trend_dedup.py`（15 項）。已部署 hermes（24 檔 SYNC），還原 `python3 video/tools/hermes_deploy.py rollback 20261230-094741`。
- 實機 `--dry-run`（09:48）剔除 GLM-4.5、qwen-code、tabby；pool 與 12-30 定稿檔 sha256 前後一致。
- 待驗：12-31 04:00 首次真實排程（log 應有 `[去重] 剔除` 或正常選題）。
- 限制：換標題、換網址的同一事件擋不到。

## 2026-12-30 新趨勢一次性注入：記憶體漲勢收斂（task_ae93e9279d64，全權授權）
- hermes `new_trend_analysis/2026-12-30/01_raw_dram_contract_1q27.txt`（09:22 放入，sha256 前 16 碼 `fbad736e82c23cfc`）；只影響 12-30 的 12:45 發佈、網頁與 14:00 影片。原自動檔 `winfunc/deepreasoning` 保留、本日不發。晨報未注入、排程與程式未改。
- 查證：TrendForce 20261229-13374 與經濟日報 9969316 可讀、數字一致（首季實際 93%～98% 僅見經濟日報轉述）。主題行比指定鉤子多「集邦估」三字，避免讀成已下跌。
- 驗證：hermes 實機發佈器與 `trend_page` 選到注入檔、門檻通過；影片取件指令回同一檔；旁白組稿與手機版網頁（本機建置）已看過。
- **待驗**：12:45 真實發佈（`/trend/2026-12-30` 與 FB）、14:00 影片（未實際配音渲染）。
- 用法與撤除：`video/hermes/trend-injection/README.md`。

## 2026-12-30 受害股表誤列受益股＋Threads 配對空白（task_a889dcc79a83，已部署 hermes）
- **受害股表**：`04_final.txt` 本身正確，錯在建站解析 `build_static_site.extract_section` 把冒號當可省略，FB 鉤子「受益受害股一次看」被當成受害股段落起點。改為標題必須帶冒號或獨立成行；另在 `parse_report` 加同股互斥（`drop_cross_listed`，取捨同 `dedup_cross_listed`）。文字層去重漏掉的原因：重複是建站時才產生的。
- **歷史頁**：220 份報告新舊解析比對，18 天有變動（受害股混入受益股、同股兩列、舊格式漏列），已隨 12-30 重建一併更正（站台 `783078dd`）。影音／Threads／IG 文案與 FB 主文不受影響，未重發。
- **手動重建注意**：直接跑 `build_static_site.py` 會把當日新趨勢頁提早生出來；本次推送前已還原 `trend/`、`sitemap.xml`，12:45 排程照常發布（提早生出的檔在 hermes `~/.hermes/deploy_backup/20261230-trend-early/`）。
- **Threads 配對**：原定 12-29 07:50 首次凍結的是 12-28 的 4 對，但其 `state/` marker 隨目錄事故消失，且 12-28 21:50～12-29 08:50 腳本缺 `cli_guard.py` 崩潰。`threads_pairs.py` 改為 marker 缺的 key 由 `posts.csv`＋`threads_posts.csv` 補。
- 補跑結果（12-30 09:10）：`threads_pairs.csv` 4 列，皆「逾時」（43～50 小時才讀到，不計勝負）。有效樣本 0；12-29 的對子應在 10:50／14:50 排程凍結（**尚未驗證**）。
- 測試 `python3 video/tools/test_site_parse.py`（10 項）、`python3 -I video/analytics/test_threads_pairs.py`。備份 claude-a1 `~/work/backups/fix-20261230/`、hermes `~/.hermes/deploy_backup/20261230-091108/`。

## 2026-12-30 資產預算與當日頁誤報清理（task_5c8d2a5e4fb7，已部署 hermes、24 檔 SYNC）
- **誤報一**：12-30 一般連動更新 218 檔、2.27MB 觸發 0.9MB 增量預算。預算來自已推翻的假說，已移除；改查整棵樹的三項風險（`.git` 未排除、單檔 ≥20 MiB、檔數 ≥18,000 或合計 ≥200 MiB）。仍只告警不擋 hermes 建站；本機 pre-push 會擋。
- **誤報二**：「當日頁未更新」03:03:14 告警，Workers Build 03:03:11 才完成（commit 03:02:18）。原重試合計 50 秒，改為 180 秒（`global_impact_radar_unified.py`）。
- 現況：資產 1,144 檔、34.0MB、最大單檔 1.26MB，hermes 站台實跑回 `OK`。
- 測試 `python3 video/tools/test_asset_guard.py`。說明見 `docs/CLI-GUARD-AND-VERIFY.md` §4。
- 備份：claude-a1 `~/work/backups/asset-budget-20261230/`、hermes `~/.hermes/deploy_backup/20261230-074216/`。
- 待驗：12-31 03:00 真實排程（不應再出現這兩則告警）。

## 2026-12-29 週長片防重複上傳（task_3e5bdc9f2d53，已部署 claude-a1；hermes 無長片鏡像）
- **範圍**：`longform_weekly.py`（週六排程，`private`＋`publishAt` 週日 19:00 在這支）與 `yt_upload_long.py`（手動單次、直接 public）。公開時間、回讀驗證、標題沿用第二道保護不變。
- **做法**：上傳前寫 `yt.json.intent`（單次版 `yt_long.json.intent`），寫不進不傳；marker 原子寫入，寫不進回 rc 1、alerts.log＋Telegram、保留 intent；重跑查自己頻道上傳清單（含 private／排程；翻頁到早於 intent 為止），回查失敗不上傳。
- **跨週**：`run` 開頭先處理其他場次遺留的 intent：查到就認領入佇列（原場次日期，狀態 `uploaded`）並告警請人確認公開狀態；查不到就清除。有 intent 的場次產製失敗時不換題、不清工作目錄。
- **舊碼問題（stub 重現）**：單次版重跑多傳一支；週更下週重跑且中間超過 50 支上傳時同題再傳；結果不明後換題會在同一場次傳第二支；marker 留下空檔後重跑一直失敗。
- **人工處理**：持續回查失敗 → 到 YouTube Studio 確認沒有該片，再刪 `out/long-weekly-DATE/yt.json.intent` 重跑。
- 測試 `python3 video/tools/test_longform_marker.py`（19 項）。備份 `~/work/backups/video-marker-20261229/longform/`。
- 待驗：首次真實排程 2027-01-02（六）17:00。
- 12-29 14:00 新趨勢首跑查核：本任務完成時尚未到時間，**未驗證**。

## 2026-12-29 影音線防重複發布（task_7e241d9a7733，已部署 claude-a1 產線目錄與 hermes、24 檔 SYNC）
- **範圍**：晨報 07:10／07:25／07:40 與新趨勢 14:00 的 YouTube、FB Reels、影音版動態、首則留言、Threads（含提問文）、IG。舊碼在 stub 平台上，marker 寫不進重跑會多發：YouTube、Reel、動態、留言、Threads 提問文各多一則。
- **做法**（比照主文線）：發布前寫 `<marker>.intent`，成功後原子寫 marker 補 ID 並刪 intent；marker 寫不進 → 回失敗、告警（alerts.log＋Telegram）；重跑先回查平台，查到認領、確定沒發才補發、**回查失敗不發**；intent 寫不進不發。
- **回查依據**：YouTube 上傳清單同標題；FB Reel 用同一 `video_id` 查狀態（已上傳未發布就沿用同一支完成發布）；動態／留言比對內文；Threads 貼文清單＋container 狀態；IG 媒體清單＋container 狀態。
- **告警後的人工處理**：排除磁碟等原因後重跑原指令即可。若持續「回查失敗」：先到該平台確認沒有這則貼文，再刪對應的 `.intent` 重跑。`.intent` 位置：本機 `state/`（YouTube、Threads）、hermes `~/video_publish/staging/KEY/`（FB、IG）。要刻意重發：刪 marker（有 `.intent` 一併處理）。
- 結束碼：FB 發布腳本 4＝已發布但 marker 寫入失敗、3＝動態失敗或 Reel 仍在發布中。
- 測試 `python3 video/tools/test_video_marker.py`（58 項）。備份 claude-a1 `~/work/backups/video-marker-20261229/`、hermes `~/.hermes/deploy_backup/20261229-{115347,115411,115434}/`。
- 待驗：部署後首次真實排程（12-29 14:00 新趨勢、12-30 07:10／07:25／07:40 晨報）。週長片同日已補（見下節）。

## 2026-12-29 Codex 複審殘餘兩項（task_d4f7cb30c811，已部署 hermes、24 檔 SYNC）
- **部署守門**：建置／commit／push 任一步失敗 → 寫 `<當日目錄>/deploy_failed_{main,deep}.txt`、告警、不發文；發文前另比對「線上頁內容＝本次建置檔」（取代 HEAD 200）。`publish_fb` 06:30 遇部署失敗或內容不符會重建重推一次。新趨勢頁同改內容比對。
- **防重複發文**：發主文前寫 `<marker>.intent`；marker 寫入失敗回失敗並告警；重跑先回查粉專貼文，已發就認領（補 marker／留言）不重發，確定沒發才重發，回查失敗不發。
- **人工處理**：深度版部署失敗 → 重跑 `deep_analyzer.py`（成功即清旗標）；晨報 → 重跑 `publish_fb.py DATE`。
- 測試 `python3 video/tools/test_link_gate.py`（14 項）。備份：claude-a1 `~/work/backups/codex-residual-20261229/`、hermes `~/.hermes/deploy_backup/20261229-113430/`。
- 待驗：部署後首次真實排程（當日深度版、12-30 03:00／06:30 晨報）。影音線的同類缺口同日已補（見下節）。

## 2026-12-29 後續：TLS 收尾與晨報首格版型（task_500ffd80f996）
- `deep_analyzer.py`、兩份 `new_trend_collector.py` 恢復 TLS 驗證（`0fb31a1b`，已部署 hermes、24 檔 SYNC）；repo 內 py／sh／js 已無停用寫法。hermes 實測 GitHub／HN／arXiv／NIM 通過；`openclaw01/02` tailscale 網址 DNS 解析不到（正式排程的 collector `OPENCLAW_ENABLED=False`）。
- `gh_trending_page`、`arxiv_cs` 回 0 筆：新舊 TLS 設定結果相同，屬既有解析問題，未修。
- 晨報排行版首格：大標四行以上改用單列大數字（`cf228cfc`，本機產線已同步；舊檔 `redesign_board.py.bak-20261229-hook`）。以今日素材副本重新渲染、390px 抽幀看過；今日已發影片未重發。5 行以上時其他畫面仍會壓版（既有）。
- Codex 複審無法直接派（Codex 只在 agy-vm 登入）：任務書在 claude-a1 `~/work/reviews/codex-review-brief-20261229.md`。

## 2026-12-29 claude-a1 產線目錄消失與還原（task_4ffb3037677d）
- **事故**：`~/work/impact-radar-video`、`trend-video-sched`、`impact-radar-video-hyperframes` 消失。時間窗 12-28 20:50（threads-pairs 正常）～21:50（首次找不到檔）；`~/work` mtime 21:47:31。影響：05:30 產製、07:10／07:25／07:40 發布、linkcheck、verify、threads-pairs、23:40 收數失敗。
- **來源：未查到。** ccagent 的 agent 紀錄在 12-28 20:50–21:55（台北）內沒有針對這些目錄的刪除指令（唯一刪除是 stock_app 清自己的掃描暫存）；無法讀其他使用者／root 的 journal，也看不到腳本內部的刪除。`~/work` 為 group `prereview` 可寫。
- **還原**：程式取自 repo（佔位符換實值）；hyperframes 以原版本重建（Node v22.24.0 驗 SHA256、hyperframes 0.10.50、gsap 3.15.1）；jieba 0.42.1；`impact-radar-video/venv`（imageio-ffmpeg 0.8.2、pillow 13.0.0，原先 repo 未記載，缺它時 RA 版型退回 01、響度不統一；已寫進 `install.sh`）；`ENABLED` 重建。**遺失**：歷史 `state/`、`out/` 成品、舊 `.bak-*`。`yt.json` 由 posts.csv／YouTube API 重建（標記 `reconstructed`）。
- **防再發**：`video/tools/dir_guard.py`（裝在 `~/.local/lib/impact-radar/`）＋`impact-radar-dirguard.timer` 每小時 :40，缺目錄即 Telegram；齊全則快照 state 到 `~/.local/state/impact-radar/`（7 份輪替）。Telegram 實發未測。限制：同帳號的刪除仍可能連守門一起刪。
- **補發（12-29 09:48／10:05／10:20）**：3 支皆 YT public／processed（YiFqkdQSDX4、HrCEZbTKzJY、q2KAyn1fSjA），當日 FB Reels 3、IG 3、Threads 各 3，無重複。新趨勢以 12-28 資料 `--no-publish` 試產通過。待驗：14:00 新趨勢、12-30 05:30 排程。
- 晨報排行版首格大標蓋住分頁列（刪除前就有）：同日已修，見最上節。
- **`collect.py`**：覆寫 posts.csv 前併入舊列／舊值，state 遺失不再清歷史（備份 `collect.py.bak-20261229-history`）。

## 2026-12-29 發文連結守門與 TLS 驗證（Codex 審查兩項高嚴重度，commit 526aa161，已部署 hermes）
- 主文（`post_to_fb`）與深度版發文前 HEAD 查當日頁（約 4 分鐘重試）；非 200 中止、不寫 marker、寫 `~/.hermes/logs/alerts.log`＋Telegram。修好部署後重跑即可。建站函式未確認上線回 `None`。
- `global_impact_radar_unified.py`、`deep_analyzer_fb_publisher.py`、`new_trend_publisher.py` 恢復預設 TLS 驗證。其餘三支同日已補（見上節）。
- `assets/logo.png` 由 `copy_assets` 每次建站產生（佔位雷達圖樣）。
- 測試 `python3 video/tools/test_link_gate.py`。備份：claude-a1 `~/work/backups/codex-fix-20261229/`、hermes `~/.hermes/deploy_backup/20261229-090233/`。
- 既有問題（非本次造成）：LLM 主模型 12-28 起 03:00 探針 HTTP 404，實際靠 fallback 出稿。

## 2026-12-28 報告頁 404：Workers Build 連續失敗（task_2f782c7a34c8）
- **根因**：`wrangler.jsonc` 以 `./` 當資產目錄、`.assetsignore` 沒排除 `.git`，Workers Build 的 shallow clone 整包被當資產上傳；pack 超過單檔 25 MiB（26,214,400）就建置失敗。實測 shallow pack：最後成功 `c3d49d7d`＝26,172,327、首次失敗 `90b31cb8`＝26,716,867。自 12-27 23:08 起全數失敗，hermes 03:00 建站與 push 本身正常。
- **修復**：`ab97acd5` 在 `.assetsignore` 加 `.git`（備份 `~/work/backups/assetsignore-20261228/`）。實測 `/2026-12-28`、`/deep/`、`/trend/` 當日頁 200，`/.git/HEAD|config|index` 由 200 變 404。hermes 建站保留清單含 `.assetsignore`，重建不會洗掉。
- **附帶**：`.git` 先前公開可抓；`config` 無憑證、GitHub repo 本就 PUBLIC。
- **推翻舊推論**：2026-12-26／27 記錄的「大 PNG／單次新增量／tree 總量」建置失敗，與本根因相符（二進位檔壓不小、直接撐大 pack；當時的 pack 大小未回測）。`check_asset_budget.py` 的 0.9MB 預算已於 2026-12-30 移除（見上方該日節）。
- **守門**：`check_report_links.py`（`~/work/impact-radar-video/`，鏡像 `video/impact-radar-video/`）＋ user timer `impact-radar-linkcheck.timer` 03:20／06:15／07:00／12:55／13:08／14:30：查 Workers Build 結果、當日頁 200、`.git` 不公開；FAIL 寫 `alerts.log` 並經 hermes Telegram 通知。只告警、不擋發文。實測通過與失敗路徑；Telegram 只驗函式與設定存在，未送測試訊息。
- 未重發任何貼文；FB 既有留言連結現已可開。

## 已完成（含證據位置）
- 2026-12-08~10：hermes 盤點、選題／生成／守門修復（STRONG/WEAK 關鍵字、跨日去重、無事件日、標題數字守門、來源連結回填、導覽列）。報告：本機 `~/work/reviews/impact-radar-optimize-20261210.md`、`hermes-smooth-20261210.md`、`hermes-inventory-20261220.md`。
- 2026-12-18~20：影音線（BlueMagpie A 版、opuscar 版型）、深度版 v2、新趨勢頁（46 個歷史頁）、新趨勢影片、選題來源池＋影子閘門、Threads／IG 發布、三平台文案分版、公開影片網址（`media` 分支）。報告：`content-video-20261218.md`、`impact-radar-video-bluemagpie.md`、`deep-trend-impl-20261220.md`、`trend-video-schedule-enable-20261220.md`、`social-publish-threads-ig-20261220.md`、`social-host-test-20261220.md`、`fb-token-proof-social-publish-20261220.md`、`platform-copy-20261220.md`。
- 已驗證：dry-run（YT／FB）、Threads container 與 IG container 皆達 FINISHED（**未公開發布**）、`media` 分支 raw 網址可抓（HTTP 206）、影片 81.5 秒符合 FB Reels 上限、新趨勢影片配色經截圖與晨報區分。
- 三平台文案分版（`platform_copy.py`）：YouTube 搜尋型標題≤100 字結尾 `#Shorts`；IG 前 125 字含關鍵字、5–8 hashtag、封面圖；Threads 短文、1–2 hashtag、問句結尾；FB 不變。四平台 config 皆為發布模式，Threads／IG 從未公開測試發布。
- 文件與程式入庫：`docs/STATUS.md`、`docs/ARCHITECTURE.md`、`docs/CREDENTIALS.md`（只記位置與鍵名）、`docs/backup/`（暫存腳本）、`video/`（本機影音／social 程式，佔位符版）。
- 憑證備份（backup-vault，加密 restic，備份帳號 <備份帳號>）：hermes-vm（<hermes帳號>，每日 02:50）與 claude-a1（<a1備份帳號>，每日 02:30）皆完成首次上傳、consolidate 成功，並還原抽驗 sha256 全數一致（未印值）。細節與還原步驟見 `docs/CREDENTIALS.md`。
- 排程現況：hermes 5 個 cron job 皆 enabled；本機 `impact-radar-video.timer`（06:00，只產製）、`impact-radar-video-publish-{1,2,3}.timer`（07:10／07:25／07:40，只發布第 1／2／3 則）與 `trend-video.timer`（14:00，`ENABLED` 檔存在）皆啟用；`social_mode=publish`、`fb_mode=publish`、`yt_privacy=public`。

## 下一步（2026-12-21 起）
明日檢查時間表（台北時間，逐一看實際 log）：
| 時間 | 位置 | 檢查項目 |
|---|---|---|
| 02:30 | 本機 | 憑證備份首次排程執行（agent timer、Drive Inbox 有新檔、consolidate） |
| 02:50 | hermes | 憑證備份首次排程執行（同上；stage 樹 `~/backup-stage` 重建） |
| 03:00 | hermes | 晨報主產線 |
| 03:00 | hermes | （2026-12-21 起）只產文＋建站，不發 FB 主文（log 應有 `[DEFER]`，`fb_main_deferred.json` 存在、`fb_posted_main.txt` 不存在） |
| 06:00 | 本機 | 晨報影片只產製（`--no-publish`）：事件數（去重後，最多 3）逐則產製，確認 `state/DATE.video.json`、`DATE-e2`、`DATE-e3`（事件不足只有實際則數）；單則失敗不擋其他則 |
| 06:30 | hermes | FB 主文（cron `publish_fb.py`，沿用 03:00 建站網址，marker 防重複；log `~/.hermes/logs/fb_main_0630.log`） |
| 07:10／07:25／07:40 | 本機 | 第 1／2／3 則事件影音各自發布（`--publish-only --event N`）：YT／FB Reels／影音版動態貼文（連 YouTube）／Threads／IG；首次多則發布，留意各平台間隔與配額 |
| 04:00 | hermes | 新趨勢蒐集（新選題路徑首次） |
| 12:45 | hermes | 新趨勢發佈 |
| 13:00 | hermes | 深度報告 v2（新 prompt 首次真 LLM 輸出） |
| 13:15 | hermes | 深度版 FB 發文 |
| 14:00（約 14:20 完成） | 本機 | 新趨勢影片，四平台上線＋人工聽配音 |

另：1. 依上表逐一確認首次真實執行（看 log 與實際頁面）。
2. 14:20 後確認新趨勢影片四平台皆上線（YT、FB Reels、Threads、IG），並**人工聽一次**配音品質。
3. 觀察影子閘門 `~/.hermes/gate_log` 一週後決定是否讓閘門真正擋發布。
4. **2026-12-22 驗新時程**：06:00 產製（`state/DATE.video.json`、`DATE-e2`、`DATE-e3`）、06:30 主文（`fb_main_0630.log`、`fb_posted_main.txt`）、07:10／07:25／07:40 各則四平台影音（`logs/pipeline.log`）；03:00 log 應見 `[DEFER]`。08:00／11:00 文字貼文已停用（crontab 註解）。
5. 重發 Threads token，並刪除 `~/.fb_page_token_new`、`~/.fb_app_secret`（見未解 1；刪除前確認備份已含所需憑證）。

## 2026-12-28 週策略施工二（task_bcb5f2f742ae，muse-a 定案）
- 版式 B 排程：12-29（六家上市櫃資安公告時間軸）、12-30（CES 2027 台廠展出重點）＝hermes `manual_events.json` 定稿事件＋`config.json` `layout_board`；B 失敗退 A。超過 3 列的排行板改用加高區（原版面會壓字幕帶）。**撤除**：03:00 前刪掉 hermes `manual_events.json` 該條目即可。
- 選題守門（`event_selector.py`）：只靠 gpu／fpga／asic 命中且無事件訊號的標題剔除並印 `[台股傳導守門]`（歷史 151 則入選只多擋 2 則技術趣聞）。限制：僅標題層級判斷。還原：hermes `event_selector.py.bak-20261228-gate`。
- 數字守門（`report_guards.py`，已納入 `video/hermes/vault-scripts/` 與 hermes_deploy）：標題無來源數字改寫成來源區間或拿掉，不再保留錯數字、不擋發文。還原：`hermes_deploy.py rollback 20261228-111327`。
- Threads 提問文：改 `threads_pairs.py`（同 key、發後 24h、`impact-radar-threads-pairs.timer` 每小時 :50）；舊「提問／平述倍率」停用。
- 測試：`video/tools/test_news_gates.py`、`video/analytics/test_threads_pairs.py`。
- IG：不加量、不改設定。帳號狀態由使用者自行查看（IG App → 設定 → 帳號狀態）。
- 待驗證：12-29、12-30 03:00 實跑是否排第一、06:00 是否出 B 版。

## 2026-12-28 週策略檢討：實驗欄位補齊與 llm-wiki 同步（task_1f4d77dcae12）
- `posts.csv` 新增 `layout_arm`（A／B／退回A）、`ig_saved`、Threads 提問文列（`type=question_post`）；IG sends／saves 取不到寫 `null`。修正：ETF 下載不計 `test` 通道（歷史 12-26 那列仍是 3，實際 2，未回改）；FB 動態貼文 `/posts/` 網址取不到 post_id。
- 新增 `video/analytics/sync_wiki.py`：收數後把 `clicks_long.csv`／`posts.csv`／`threads_posts.csv` 推到私有 llm-wiki `notes/impact-radar-data/`（claude-a1 clone 在 `~/work/llm-wiki`）；失敗寫 `alerts.log` 並發 Telegram（告警路徑未實發測試）。
- 已部署 `~/work/analytics`（備份 `*.bak-20261228-fields`），`impact-radar-analytics.service` 實跑成功；hermes 端無改動。
- 待辦：版式 B 目前只排了 12-28 一支（`config.json` `layout_board`），不加題目則 01-04 對照必然樣本不足（各需 ≥3）。
- 完整報告：claude-a1 `~/work/reviews/impact-radar-weekly-strategy-20261228.md`。

## 2026-12-28 YT 標題主鉤子遺失＋晨報第 0 格空白（task_9e5d0a9f09a1）
- 根因：`platform_copy.yt()` 非 impact 型（提問／排行型）只有 6–14 字事件詞才進標題，否則換成受益股清單；與看板版渲染無關。
- 修復：主鉤子必留（超長只丟事件詞前綴或截短）；守門 `video/impact-radar-video/tests/test_yt_title.py`。已部署；`E4btIeV2j0U` 標題以 API 回改並回讀（改前快照 `~/work/reviews/yt-title-fix-20261228-before.json`）。
- 抽查順修：A 版／看板版第 0 格空白（首畫面自透明淡入）、時間軸關鍵詞硬切（`tests/test_frame0.py`）；已部署，12-29 06:00 產製起生效，今日已發影片不重發。
- 追加（task_bab209768306）：新趨勢 RT 版第 0 格同法修復並部署（12-28 14:00 起生效，待首次排程查核）；`tests/test_style_marker.py` 期望值更新（失敗屬測試過時，非產線缺陷）。

## 2026-12-27 入口守門／Build 資產上限／真跑查核（task_7e944551e774）
- 結果：產線入口全數加 `cli_guard`（`--help`/未知參數零副作用）；Build 資產上限檢查＋pre-push hook；唯讀查核 `verify_run.py` 與兩個 timer（08:10／15:05）。細節與證據見 `docs/CLI-GUARD-AND-VERIFY.md`。
- 未完成／待觀察：12-27 05:30（RA）與 14:00（RT）首次真跑，結果待 08:10／15:05 查核報告；Build 失敗根因仍未確認（見下節，增量上限說法已推翻）；email 收集與 YT Analytics 等使用者決策，未啟用。

## 2026-12-26 兩欄檢核上線（task_f76c22bcda50）
- A 欄（posts.csv 新增 post_id／topic_code／topic_ref）與 B 欄（outcomes_daily.csv 每日入庫；私訊／email／購買標「未量測」），週報改只看兩欄。細節見 `docs/TWO-COLUMN-CHECK.md`。
- 規格出處：llm-wiki notes/outcome-two-column-check.md（commit c358bf9）；開工時本機找不到，依任務摘要實作；明早 12-27 真跑與查核不受影響（只讀）。

## 2026-12-27 EXECUTOR_SCRIPT 缺陷處理（task_23dcee80b725）
- 查證為死碼（LLM_PROVIDERS 無 "o2"）；於 repo 鏡像補定義，白名單移除，沙盒 T5 回歸通過。hermes 實機**未套用**（待人工 apply，不影響產線），詳見 `docs/CLI-GUARD-AND-VERIFY.md` §7.2。

## 2026-12-27 部署驗證強化＋cli_guard 納管（task_1c5fab7c5ecd）
- 新增靜態 smoke（import 可解析、未定義名稱），沙盒 T5a/T5b 擋得住、T5c（執行期才炸）擋不住，限制已寫入 `docs/CLI-GUARD-AND-VERIFY.md` §7.1。
- `cli_guard.py` 4 份副本納入鏡像與 check/init/apply；正式環境 21 檔 SYNC，只 check/init。
- 發現既有缺陷：`global_impact_radar_unified.py` 用到未定義的 `EXECUTOR_SCRIPT`（未修，待決定）。

## 2026-12-27 repo→hermes 部署機制（task_52821f820868）
- `video/tools/hermes_deploy.py`（check／apply／init／rollback）：備份、漂移不覆寫、先 check 後套用、驗證失敗還原；沙盒實測 T1–T4 通過並修了 2 個 bug；正式環境僅 check／init（17 SYNC），未部署任何檔案。
- 自動化：只啟用每日 09:20 `check --notify` timer（`impact-radar-hermes-sync.timer`）；`apply` 刻意人工。細節見 `docs/CLI-GUARD-AND-VERIFY.md` §7。

## 2026-12-27 後續：hermes 守門檔版控、Build 根因續查（task_42bc3c60c365）
- hermes 守門檔 17 支已鏡像進 `video/hermes/`，同步腳本 `video/tools/hermes_sync.sh`（check/pull），見 `docs/CLI-GUARD-AND-VERIFY.md` §6。
- Build 失敗：**推翻「新增 ≥1.02MB 即失敗」**（45 個 commit 比對，多次成功部署新增 2–5.9MB；唯二失敗為同 tree 的 `110c61a5` 與空 commit 重試 `d64221c8`）。仍未確認根因，候選為 tree 總量（失敗 32.39MB／成功最大 31.73MB）或 4 張 PNG；需 Cloudflare build log（使用者登入）才能定論。0.9MB 增量上限僅保守措施。
- 12-27 真跑查核 timer（08:10／15:05）仍已啟用待執行；結果尚未產生。

## 2026-12-21 自然度改版（中英文／順暢度／語音／響度）
- 已做（待 12-22 起新稿驗證）：英文詞中文化（詞表）、新趨勢中文標題、旁白完整句檢查、成片響度統一 -24 LUFS（舊成品實測 -21.2）；測試檔三支皆過。
- **待使用者決定**：BlueMagpie 自然度 A/B 試聽檔（6 組：基準、語速＋停頓、音節時長變化 spread、風格描述、降低 guidance、綜合）在本機 `~/work/impact-radar-video/ab_test/20261221/index.html`；選定後才改 `synth_fixed.py`（產線聲音尚未更動）。
- 限制：中文化為詞表＋規則，詞表外英文專名保留原文；新趨勢標題為規則式抽取，品質不如 LLM 翻譯（若要更好需在 hermes 分析 prompt 加『中文標題』欄位，未做）。

## BreezyVoice-GGUF 試點與 CosyVoice3 評估（2026-12-21，使用者對 BlueMagpie 三組 A/B 都不滿意）
- 試聽檔（本機）：`~/work/impact-radar-video/ab_test/20261221-breezy/index.html`（breezy_zh_female／zh_male，同兩句、-24 LUFS，並附 BlueMagpie A 對照）。**未聽過、不代判好壞；產線聲音未改。**
- 耗時（CPU 2 執行緒、記憶體上限 4G，每句含模型載入）：zh_female 116 s＋216 s、zh_male 174 s＋266 s，約為音訊長度的 22～24 倍，峰值記憶體 1.45～1.82G；現行 BlueMagpie 配音整支約 17 分（實測 1006 s），Breezy 依本次倍率推估 60 秒片約 23～25 分（推估、未實測整支）。
- **12-21 追加（使用者回報 Breezy 頭尾異音、音調偏低）**：實測確認原始檔頭部有約 11～12ms 滿刻度爆音（zh_female 第 2 句、zh_male 第 1 句）、句尾 ~20ms 爆音（female 第 2、4 句、male 第 2 句）；已用 `post_breezy2.py` 去爆音＋頭 15ms 淡入／尾 100ms 淡出，並做音高 +1／+2 半音與『+2 半音保留 formant』版。試聽：`~/work/impact-radar-video/ab_test/20261221-breezy/trimmed/index.html`（女聲 30 秒長文案、女聲短文案、男聲短文案；皆 -24 LUFS）。
- 音高實測（自相關粗估）：Breezy zh_female f0 中位數約 179～184 Hz、zh_male 約 87～96 Hz、現行 BlueMagpie A 約 115 Hz；頻譜上 Breezy 女聲 4～8kHz 能量 16%、A 僅 1.4%。即**客觀上 Breezy 女聲並不比 A 低**，『偏低』的聽感可能來自男聲或語調／音色，需使用者聽後確認；音高 +1／+2 半音實測 f0 為 190／202 Hz。
- 結論待使用者聽後定；Breezy 的可調項為取樣參數（--temp／--top-p 等）與 `--override-kv`（flow 步數），本次只用預設、未測是否更自然；換聲音需改 `pipeline.synth_fixed`／分句／響度流程。
- CosyVoice3 只查未裝：見 ARCHITECTURE §8。

## 台股關聯強化（2026-12-21 夜，使用者核准，2026-12-22 03:00 起生效）
- 改動（hermes）：`~/my_knowledge_vault/scripts/global_impact_radar_unified.py` 的 `O1_PROMPT_COMPACT`（真實寫入路徑：晨報 wrapper → `fallback_coordinator.py` 逐事件 `unified.call_ai`）。備份 `global_impact_radar_unified.py.bak-20261221-twrel`。欄位格式不變（下游 parse／validate／站台／FB 解析零改動）：
  - 標題：台股角度開頭（台灣族群／供應鏈／台廠先），外國公司名只當事件一部分並保留搜尋詞，14-28 字完整句。
  - 核心影響＝傳導路徑（事件→產業／供應鏈環節→台廠訂單／營收／毛利，方向明確，≤150 字，禁「利多台股」）。
  - 個股原因約 15-28 字，須點出產品線／客戶／市占／訂單關係；無把握就少列（每側至少 1 檔）；不確定的占比金額一律不寫；間接關聯須寫「間接」。
- 改動（claude-a1）：`narration.py` 旁白改取「核心影響」前 1-2 完整句（合計≤120 字）取代第二句摘要，總長不變；無核心影響則退回舊行為。opus/hf 影片的 split_roles 實測相容。個股理由已由 opusvideo 版面卡片顯示，旁白不加唸（避免動 split_roles 結構與拉長 TTS）。測試 `tests/test_naturalness.py` 新增 2 項，sample `tests/sample_twrel_final.txt`。
- 驗證：以今日兩事件在 `GIR_TEST_MODE=1` 離線重播（scratch 目錄，已刪，未碰正式目錄與發佈），產出標題、傳導路徑、個股理由皆符合；無百分比／金額；guards.log 無截斷／無來源數字告警；narration 兩事件皆可 build，tests 失敗 0。
- 未驗證／風險：LLM 只拿標題，個股理由靠模型背景知識，仍有幻覺風險（代號／名稱配對有 validate_and_filter_stocks 擋，關係真實性無自動驗證）；首次真實全鏈為 12-22 03:00，06:00 起三支影片 TTS 端到端未測；核心影響在 normalize 被截斷於 200 字（prompt 要求 ≤150）。

## 2026-12-22 03:00 晨報閘門硬失敗事故（單事件日）
- 根因（非 e4cbbd8d prompt）：當日事件挑選只入選 1 則（相關性門檻寧缺勿濫）。`fallback_coordinator.py` 原本「僅多事件才加 `I.`」，單事件輸出無編號 → `validate.py` 以 `^[IVX]+\.\s` 計事件數＝0（事件數 FAIL），且單事件約 560-650 字 < 1000（字數 FAIL）→ 硬性失敗不發文；站台未建 → 06:00 影片取不到 hero 失敗，07:10/25/40 發布無 marker 跳過。prompt 產出本身格式完整（563-644 字，含傳導路徑與個股理由）。
- 修復（hermes，備份 `*.bak-20261222-single`）：coordinator 單事件也編 `I.`；validate 字數門檻單事件 500、多事件維持 1000。重跑 Step 3/4 後驗收全過，`publish_fb.py` 建站並部署 https://impact-radar.mingeliu.workers.dev/2026-12-22 。
- **未解（需使用者）**：FB session 已於 2026-12-21 15:00（台北）過期（`FB_ACCESS_TOKEN`／`FB_PAGE_ACCESS_TOKEN` 皆 code 190/463），FB 主文與 FB Reels／影音版全部會失敗，須重新授權換新 Page token（憑證本體不入檔）。換好後補發主文用 `publish_fb.py DATE`（marker 防重複）。
- 今日影片：07:53 手動補產 `pipeline.py --no-publish`，再以 `--publish-only --event 1` 補發。
- **再次被 hermes `push -f` 洗掉**：12-22 建站推送使 origin 失去 docs/ 與 video/（含 e4cbbd8d）；本 commit 自 e4cbbd8d 還原。根治需讓 hermes 站台推送不用 `-f` 或改用獨立 repo／分支（待使用者決定）。

## FB token 過期根因與長效化（2026-12-22）
- 根因：12-21 13:53 `~/.env` 的 FB token 被換成短效 user token 衍生的 Page token（expires_at=12-21 15:00），原本的不過期 Page token（12-20 19:56 簽發）被覆蓋。已還原；FB 主文／Reels／影音版動態／IG 今日已補發（FB 主文 post_id 1056878887509833_122109191492584066；IG media 17979354003232405）。
- 新增 `fb_token_tool.py`（install 長效化＋check 每日 02:30 監看＋Telegram 告警）；詳見 docs/CREDENTIALS.md「FB Page token」段。
- 未完成：data access 將於 2027-03-21 到期（約 03-07 起告警）；`~/.fb_page_token_new`（claude-a1）與過期備份 `.env.bak-20261222-expiredtoken` 確認後應刪。告警通道的 Telegram 實發尚未實測（只以 stub 驗證觸發邏輯）。

## 2026-12-22 未解項施工（影音版貼文／推站／流量／YT 授權）
- **影音版貼文**：`fb_video_publish.feed_msg()` 文內明列 YouTube 連結，秒數取 `meta.spec.duration`（今日 86 秒，無則不寫秒數）；今日已發貼文以 Graph 編輯文案補上連結並讀回確認。
- **推站 push -f 根治**：三支腳本（`global_impact_radar_unified`／`deep_analyzer`／`new_trend_publisher`）改用 `~/my_knowledge_vault/scripts/site_push.safe_push`（鏡像 `video/ops/site_push.py`）：pull --rebase＋一般 push；衝突只在建站產物時以本次 build 為準自動續行，碰到 docs/、video/ 或失敗就中止並 Telegram 告警，絕不強推。以臨時 git repo 測過（建站產物衝突自動解、docs 衝突中止、乾淨推送成功）。
- **docs/video 反覆被洗掉的真正根因**：`build_static_site.build_static_site()` 每次 `rmtree(SITE_DIR)`（僅保留 .git）重建，docs/、video/ 因此被刪，`git add .` 把刪除推上去（先前以為是 push -f 造成，其實 -f 只是讓它生效）。已修：重建前搬開 docs/、video/ 事後放回（備份 `build_static_site.py.bak-20261222-keepdocs`）。
- **流量／Search Console**：`build_static_site.py` 已能自動注入 `CF_WA_TOKEN`（Cloudflare Web Analytics beacon）與 `GSC_VERIFY`（meta 驗證），並退回讀 `~/.env`；尚未啟用，等使用者給值。步驟見 docs/CREDENTIALS.md「站台流量與統計」。
- **YouTube 統計授權**：備好 `yt_auth_url.py --stats`、`yt_stats.py`；須先於 GCP 發布應用程式再重新同意（與 12-26 refresh 到期合併），不自行發布。
- **新趨勢閘門口徑／Gemini 查證**：使用者未選，未施工；建議見本次回報。

## BertVITS2pp 試點（2026-12-23，使用者核准；不動產線／排程／marker，不發布）
- 位置：claude-a1 `~/work/tts-env/bertvits2pp/`（repo 釘 commit `f39efda6`、venv、`pretrained/`、`outputs/aishell3.pt`、`synth.py`／`post.py`／`run2.sh`），CPU torch 2.16、Python 3.12、aarch64 相容，記憶體護欄 systemd scope `MemoryMax=6G MemorySwapMax=0`＋自家 RSS 看門狗 5500MB。
- 試聽（40 字級、約 35 秒、-24 LUFS mp3）：`~/work/tts-env/bertvits2pp/out/aishell3.mp3`（AISHELL-3 speaker 0）、`out/clone_bluemagpie.mp3`（以 BlueMagpie A 版 12.4 秒音檔當 reference）。
- 量測：AISHELL-3 合成 70.7s／音檔 36.9s（RTF 1.92）、峰值 RSS 4.3GB；克隆 46.8s／22.1s（RTF 2.12）、峰值 3.3GB；模型載入 4～9s。頭尾無異音（頭尾 30ms 峰值<0.004、無樣本跳變），已加 15ms／40ms 淡入出，響度 -24.4 LUFS。
- 重要限制：①預設分句 75 字，單段峰值 >5.8GB 會超過 6G 護欄被殺，必須 `max_chars=30`（驅動腳本已設）。②本機無 ffmpeg 共享庫，torchaudio 讀寫會失敗，驅動腳本改用 soundfile。③授權：程式與 ModernBERT MIT，但 `aishell3.pt` 等 finetuned 權重為 **CC-BY-NC-SA 4.0（禁商用）**，若頻道有營利不可用；base 權重授權待確認。④AISHELL-3 有多處 >1s 停頓。口音未代判。

## 隱私權政策／關於頁（2026-12-23，Google OAuth 驗證要求）
- 網址：https://impact-radar.mingeliu.workers.dev/privacy 、 https://impact-radar.mingeliu.workers.dev/about （curl 皆 200，全站導覽列與首頁已連結）。
- 實作：`build_static_site.build_legal_pages()`（每次建站重新產生，因站台目錄會整個重建；備份 `build_static_site.py.bak-20261223-legal`）。內容為實際用途：自動化新聞整理、YouTube 上傳（upload／readonly 僅限自有頻道）、不蒐集訪客個資、Google API 使用者資料政策有限使用聲明；聯絡方式用公開的 GitHub issues 與 FB 粉專，未放 Email／個資。若啟用 Cloudflare Web Analytics 需同步更新 privacy 文案。
- OAuth 同意畫面填寫：首頁＝`https://impact-radar.mingeliu.workers.dev/`、隱私權政策＝`/privacy`。網域驗證可能還需 Search Console 驗證 `impact-radar.mingeliu.workers.dev`（見 CREDENTIALS 的 GSC 步驟）。

## YouTube OAuth 重新授權完成（2026-12-23）
- 應用程式已 In production；以 `yt_auth_url.py --stats`＋`yt_auth_exchange.py` 重新同意，新 `~/.yt_oauth.json`（600）scope＝youtube.upload＋youtube.readonly；舊檔備份 `~/.yt_oauth.json.bak-20261223-preprod`（確認穩定後可刪）。
- 實測：refresh 換 access 成功；頻道 `UC5Fbk5Zb8lR5aqJkzuJFAzQ`（智慧應用情報站，與 12-22 影片 x8lLW7kiL9Q 的 channelId 一致）；`yt_stats.py` 讀得到 8 支影片觀看／按讚／留言數。未上傳測試影片。
- 觀察點：12-26（原 Testing 模式 7 天到期日）之後再跑一次 `yt_stats.py`，確認 refresh token 未失效；`state/yt_auth.json` 已由 exchange 刪除。

## 憑證效期盤點與監看（2026-12-23）
- 全部盤點見 docs/CREDENTIALS.md「憑證效期總表」。唯一短效者是 Threads（60 天）：已 refresh 至 2027-02-21，並由 `cred_watch.py` 每日自動續期；FB／IG Page token 不過期但 data access 2027-03-21；YouTube 已 In production；其餘 API key／PAT 無到期。
- 新增每日監看（a1 timer 02:45）與 hermes `cred_probe.py`；告警走 hermes Telegram。

## 文件與備份核對（2026-12-23）
- 今日各事項已在 STATUS／CREDENTIALS：OAuth Production＋/privacy、/about（上節）、YT 新 token 與頻道驗證（上節）、Threads 續期至 2027-02-21＋`cred_watch.py` 02:45、憑證盤點結論（CREDENTIALS 總表）。本節補：
- **Telegram 告警實收**：`cred_watch`／`fb_token_tool` 的 Telegram 發送在程式層執行無錯誤，並送過一則「【測試】…可忽略」；**使用者是否實際收到尚未確認**（agent 側無法讀取 Telegram 收件匣），待使用者回覆後更新。
- **新憑證備份**：見 CREDENTIALS §2。新 YT oauth／新 Threads token 預計 12-24 02:30（a1）起進備份；快照 sha256 驗證須由 sshca 端做，未驗證。
- **舊 YT 備份檔去留**：`~/.yt_oauth.json.bak-20261223-preprod`（Testing 模式的舊 refresh token，約 12-26 失效，不在備份來源清單）保留到 12-26 後 `yt_stats.py` 驗證新 token 仍有效，之後可刪（屬刪除憑證，待使用者同意）。同理 `~/.threads_token.bak-20261223`、`~/.threads_token.bak`、hermes `~/.env.bak-20261222-expiredtoken`、`~/.fb_page_token_new` 一併列入 12-26 後清理清單。

## BertVITS2pp 試點補充：1.5 倍速與男聲（2026-12-23，隔離、不動產線、不發布）
- 使用者反映克隆版原速偏慢（同文案 22 秒）。產出（皆 -24 LUFS mp3，路徑 `~/work/tts-env/bertvits2pp/out/`）：`clone_bluemagpie_x1.5.mp3`（原克隆以 ffmpeg atempo=1.5，14.8 秒）、`male_clone.mp3`（男聲克隆，直接以 length_scale=0.67 合成，16.7 秒，基頻中位數 113Hz＝男聲範圍）、`female_clone_natural.mp3`（女聲克隆同樣 length_scale=0.67，16.0 秒，197Hz；供與 x1.5 比較，直接調語速通常比後製變速自然）。
- 男聲參考：BlueMagpie 沒有固定男聲 speaker，改用其「風格描述」（`description='台灣男性新聞主播，聲音低沉穩重…'`，seed 0）自行合成 10.8 秒參考音檔 `male/ref_m1_s0.wav`，並以自相關估基頻確認 130Hz 屬男聲；BlueMagpie 權重與程式為 Apache-2.0，故參考音檔無授權問題。是否像「台灣腔」未代判。
- 量測：男聲克隆 RTF 2.91（合成 48.6s／音檔 16.7s，載入 15.6s）、峰值 RSS 3.0GB；女聲 length_scale 0.67 RTF 2.24；兩者在 6G 護欄下完成。
- 授權提醒：克隆用 `BertVITS2pp_pretrained/checkpoint.pt`，HF 頁面未標示授權（finetuned 系列才標 CC-BY-NC-SA 4.0 禁商用），商用前須向作者確認；本批試聽檔未用 finetuned 權重。
- 男聲換主題 30 秒版（12-23）：`out/male_clone_30s.mp3`，主題＝今日晨報第三則「台積電 ADR 重挫百分之四，美晶片管制法案引發拋售，拖累台股半導體鏈」旁白前 6 句（195 字），35.0 秒，RTF 1.85，峰值 2.8GB，同參數（length_scale 0.67、-24 LUFS）。
- 未做：BlueMagpie 產男聲參考很慢（每條約 285 秒），僅產 1 條；未比較多個 seed。

## BertVITS2pp_pretrained 權重商用授權查證（2026-12-23，只查不換產線）
- **結論：未標示（不能視為可商用）。** 男聲克隆實際用的 `BertVITS2pp_pretrained/checkpoint.pt` 沒有任何明示授權。
- 證據：
  - HF 模型頁 https://huggingface.co/KdaiP/BertVITS2pp_pretrained ：API 的 card 只有 `pipeline_tag`、`tags`，**無 license 欄位**；README 只有一句簡介；無 discussions。
  - GitHub repo https://github.com/KdaiP/BertVITS2pp ：LICENSE＝MIT，但範圍是**程式碼**；README 只寫「基礎模型以約 2,000 小時音訊訓練 200 萬步」，**未列資料來源與各資料授權**；無 issues／discussions。
  - 對照：同作者 https://huggingface.co/KdaiP/BertVITS2pp_finetuned 明確標 **CC-BY-NC-SA 4.0（禁商用）**，資料來源含 XzJosh/audiodataset（主播語音）等；ModernBERT-CJE-large 則明確 MIT（https://huggingface.co/KdaiP/ModernBERT-CJE-large），僅文字編碼器，不含語音權重授權。
  - 風險推論（未證實）：base 權重的 2,000 小時資料來源不明，若含非商用或未授權語音，MIT 的程式碼授權不能覆蓋權重；finetuned 系列被標 NC 也暗示作者對資料授權有疑慮。專案本身也聲明承襲 Bert-VITS2（fishaudio，AGPL-3.0）的設計思路，程式碼層面是否衍生需作者說明（目前 repo 內只看到 PaddlePaddle Apache-2.0 檔頭，未見 AGPL 程式碼）。
- 補充：OpenSLR 對 AISHELL-3（/93）與 AISHELL-1（/33）標 **Apache-2.0**，HiFi-TTS（/109）、LibriTTS 標 CC BY 4.0——資料集本身可商用，但 finetuned 權重仍被作者標 NC，故不能據此推論 base 可商用。
- 替代路徑（只列不換）：
  1. **維持現行 BlueMagpie（Apache-2.0 程式與權重，OpenFormosa）**：已是產線聲音；男聲可用風格描述產生，但每條參考約 285 秒、整支旁白約 25 分鐘/事件，是速度問題不是授權問題。
  2. **向作者確認**：在 GitHub issue 詢問「pretrained 權重授權與 2,000 小時資料來源；是否允許商用（含 YouTube 營利）」，取得書面答覆再用。草稿：`Could you state the license of KdaiP/BertVITS2pp_pretrained and the sources/licenses of its ~2,000 h training data, and whether commercial use (monetized video narration) is permitted?`（尚未送出，屬對外發送，待使用者決定）。
  3. **自訓（從頭）**：`pretrained_model_path: null`，README 建議從頭至少 50 萬步；可商用語料候選：AISHELL-1/3（Apache-2.0，但為中國大陸口音）、Common Voice zh-TW（CC0，品質不一）、BlueMagpie 自己合成的語音（輸出可自由使用，可蒸餾成快速模型）。**找不到高品質且可商用的台灣腔真人語料**；GPU 時數與費用本機無法實測，未估算，需先決定資料與規模。
  4. 在確認前，BertVITS2pp 只限試聽／內部評估，不進產線、不發布。

## 原版 Bert-VITS2 底模授權查證（2026-12-23，只查）
- **結論：未標示（不能視為可商用）；程式碼為 AGPL-3.0。**
- 證據：
  - 程式碼：https://github.com/fishaudio/Bert-VITS2 ，LICENSE＝**AGPL-3.0**（API `license.spdx_id`）；README 無權重授權、無訓練資料說明，只有使用限制聲明（禁止違反中華人民共和國法律、禁止政治用途），並說明專案已轉向 Fish-Speech（半棄坑）。
  - v2.3 官方底模：release 頁（https://github.com/fishaudio/Bert-VITS2/releases/tag/v2.3 ）寫 Base model＝https://huggingface.co/OedoSoldier/Bert-VITS2-2.3 ；該 HF 頁 card **無 license 欄位**，README 只有 gin_channels 提醒；無資料來源。
  - 日文 Extra 底模：https://huggingface.co/Stardust-minus/Bert-VITS2-Japanese-Extra 標 **AGPL-3.0**；release 僅寫「日文資料約 800 小時單語」，**來源未揭露**。
  - 中文 Extra／Extra-v2 底模：release 說明放在 openi（OpenI 啟智社群）平台，**無 GitHub／HF 授權標示，頁面本機無法驗證**（連線逾時）；Extra 版使用 IDEA-CCNL Erlangshen-MegatronBert-1.3B 當 BERT（該模型自身授權未查）。
  - 社群常見衍生（HF 搜尋）：Style-Bert-VITS2 系列標示混雜——cc-by-sa-4.0、cc-by-nc-4.0、mit、agpl-3.0、unknown；多數沿用其訓練語料授權（例如 litagin/style_bert_vits2_jvnv 明寫「繼承 JVNV 語料 CC-BY-SA-4.0」），不是底模授權。無單一「可商用中文底模」的明確依據。
- 判讀：AGPL 約束的是程式碼（自架並對外提供網路服務時須提供原始碼）；以其產生的音訊本身是否受約束屬法律判斷，未驗證。權重本身無明示授權、訓練語料不公開，商用風險與 BertVITS2pp base 相同（見上節），**不建議當作可商用替代**。
- **已向作者發 issue（2026-12-23，使用者核准）**：https://github.com/KdaiP/BertVITS2pp/issues/1 （中英並陳，詢問權重授權／訓練資料來源與授權／是否需標註，並請補 HF license 欄位；內文未含個資；以使用者 GitHub 帳號發出）。待回覆前 BertVITS2pp 僅限內部評估；回覆後更新本節。
- 結論連動：可商用且授權清楚的現成選項仍是 BlueMagpie（Apache-2.0）；其他路徑見上節（向作者確認／可商用語料自訓）。

## 未解／風險
1. **憑證外洩**：2026-12-20 操作失誤把 Threads token 印進對話紀錄，建議重發；`~/.fb_page_token_new`、`~/.fb_app_secret` 已安裝到 hermes 後建議刪除；hermes 站台 repo 的 git remote 內嵌認證；hermes `.bash_history` 有金鑰片段。
2. **首次真實執行未驗**：04:00 新蒐集路徑、14:00 新趨勢影片、Threads／IG 公開發布（從未發過公開測試貼文）、深度版 v2 新 prompt（`=== 30秒重點 ===`）首次真 LLM 輸出、配音人耳品質。
3. **重複發文風險已降低**：08:00／11:00 逐則文字貼文於 2026-12-21 停用（改為每則事件一支影音＋影音專屬 FB 貼文），主文維持 06:30 一則早報；新排程首次真實執行在 12-22，皆未驗。事件 2／3 影片共用當日 hero 圖（hermes 每日只產一張）。
4. **hermes 舊腳本（約 12 支）未加 `appsecret_proof`**：目前 App 未強制，若啟用強制會失效。
5. **本機產線程式已於 2026-12-20 入庫 `video/`**（hermes 帳號／位址以佔位符取代，部署見 `video/README.md`）；但入庫是一次性快照，之後本機修改需手動同步；venv、state、產出檔未入庫。hermes 的 `my_knowledge_vault` 仍不是 git repo，無異地備份（不在憑證備份範圍）。
6. 13:15 深度 FB 工作曾有「成功卻標記失敗」紀錄（11-26，原因未驗）。
7. 個股代碼／理由正確性未驗（例：2340 台亞）；新趨勢英文題材未翻譯；三平台文案關鍵字未經實際流量驗證。
8. `media` 分支公開網址依賴 GitHub raw CDN 與 Meta 抓取，清空後 CDN 仍會快取數分鐘。
9. hermes 資源：總記憶體約 964MB 偏緊、有待重開機、舊 `.bak`／cron 輸出堆積。
10. ~~影音端無外送告警~~ 2026-12-30 已補（見該日查核節）。
11. Cloudflare 部署機制（推 main 自動建置）未驗證；本 repo 為 public，`docs/` 可能一併被站台公開服務（內容已確認不含金鑰）。
12. 無發布成效回收機制（觀看／互動數據）。
16. **hermes 推站台用 `push -f`**，曾抹掉 origin 的 docs／video（12-21 已補推並在三支腳本加 pull --rebase，詳 ARCHITECTURE §8）；12-22 03:00 build 後需回讀 origin 確認 `docs/`、`video/` 仍在（未驗證）。
13. **憑證備份首次排程執行未驗**（12-21 02:30／02:50）；目前只驗過手動觸發的上傳與還原。
14. 備份踩坑：host-agent 的 tar 以檔名（basename）攤平，同名來源會互相覆蓋（曾使 hermes `~/.env` 被 `~/.hermes/.env` 蓋掉）。已用 ExecStartPre 建立唯一檔名的 stage 樹解決；新增備份來源必須放進 stage 腳本，不可直接加路徑。
15. 備份設計：Drive Inbox 內的 tar 在被 consolidator 歸檔成加密 restic 前為明文（設計如此，Inbox 僅備份帳號與專案共享）；hermes `~/backup-stage` 是憑證第二份明文副本（700/600）。

## 完成標準（本 repo）
更新本檔 → commit → push → 回讀 origin HEAD 一致。注意 hermes 每日也會 push 站台 build commit，push 前先 `git pull --ff-only`；只 `git add docs/*`，勿 `git add -A`（工作樹有無關未追蹤檔）。

## 新趨勢影片語速調快（2026-12-23，使用者保留 BlueMagpie）
- 舊語速 rate=1.0（synth_fixed.py 寫死，晨報／新趨勢共用）→ 新趨勢線改 1.05；晨報不動（不設環境變數＝1.0）。
- 機制：`synth_fixed.py` 讀環境變數 `SYNTH_RATE`（夾在 0.9–1.05，上限 1.05，因 1.08 曾異常）；`trend_video_daily.py` 的 systemd-run 加 `--setenv=SYNTH_RATE=1.05`。備份 `*.bak-20261223-rate`（claude-a1 本機）。
- 試聽：`~/work/tts-env/trend_rate/trend_rate105.mp3`（2026-12-23 趨勢稿前 4 句，35.8 s，含句間 0.35 s 空白）。
- 實測：4 句總長 40.12 s（1.0）→ 34.72 s（1.05），為 0.865 倍，比預期 5% 縮短多（約 13.5%）；原因未查（可能 rate 非線性，或錨點音色隨 rate 改變）。若嫌太快可把 trend_video_daily.py 的 SYNTH_RATE 調回 1.02。
- 響度：串接試聽檔 −24.5 LUFS / peak −4.4 dBFS（各句已單獨正規化，串接後 0.5 偏差；正式影片由 loudness.py 最終正規化到 −24）。
- 未驗證：整條趨勢線（影片組裝、時長 fit、發布）未端到端執行，下一次 14:00 trend-video.timer 起生效；首跑後需看時長與聽感。

## 新趨勢語速 1.02 試聽對照（2026-12-23，使用者聽 1.05 後回「語速可以但有點飄」；產線設定未改，仍為 1.05，等使用者聽 1.02 判定）
- 試聽（同文案前 4 句、皆 −24.0 LUFS、頭尾 10 ms 淡入淡出、句間 0.35 s）：`~/work/tts-env/trend_rate102/trend_rate100_n24.mp3`（41.2 s）、`trend_rate102_n24.mp3`（38.9 s）、`trend_rate105_n24.mp3`（35.8 s）；peak −3.1～−4.0 dBFS。
- 量測腳本 `~/work/tts-env/trend_rate102/drift.py`，結果 `drift.txt`（自寫自相關 F0 + 24 頻帶長期頻譜；非 ASR／聲紋模型，只是粗指標）。
- 結果：句間 F0 全距（半音）1.0=2.55／1.02=2.04／1.05=0.96；LTAS 兩兩距離 dB 1.86／1.66／2.13；句內 F0 標準差（半音）1.0≈3.9–4.5／1.02≈3.1–4.3／1.05≈4.7–6.5；總長 40.12／37.88／34.72 s。
- 解讀（有證據的部分）：1.05 的句間 F0 最穩但句內音高起伏最大（約 +30%）、頻譜漂移最大，與「飄」吻合；1.02 兩項都接近 1.0。不能由此判定聽感，需使用者聽。
- 注意：錨點音色（第 0 句）會隨 rate 重建，三組 F0 中位數不同（句0：115.9／127.0／130.1 Hz），故不同 rate 的音色本身就不同，不只是速度差。

## 新趨勢 1.02 小異常偵測＋自動重合成（2026-12-23，使用者回「1.02 大部份正常、很小部份異常，可修嗎」）
- 定位：1.02 前 4 句（原已測）無異常；補合成第 5–8 句後，**第 6、7 句（0 起算 5、6）被 F0 偵測旗標**（偏離該句中位 >10 半音的有聲幀 8 與 26；第 6 句句內停頓 0.55 s 屬正常標點停頓）。1.05 則前 4 句全旗標。指標為自寫自相關 F0＋24 頻帶長期頻譜（非聲紋模型；異常位置為幀級粗定位，聽感未驗證）。
- 修法實測：換 seed 不穩（第 2 句 seed1/2 都再旗標，第 1 句 seed2 才過）；rate 1.0 同 seed0 也不保證（第 6 句 rate1.0 seed0 f0_out=15 仍旗標）。有效：第 6 句 seed1@1.02 通過（f0_out 3）；第 5 句試到 seed1@rate1.0 才通過（f0_out 4，共 4 次合成）。句長切分在第 2 句（切 2 段）通過但為單點實驗，未納入產線。
- 修復版試聽（8 句、−24.0 LUFS、peak −3.0）：`~/work/tts-env/trend_rate102/trend_rate102_orig8_n24.mp3`（未修，76.7 s）vs `trend_rate102_fixed8_n24.mp3`（修第 5、6 句，77.1 s）。修後 8 句 `tts_qc` 全不旗標。
- 產線（已改，備份 `*.bak-20261223-qc`）：新增 `tts_qc.py`；`synth_fixed.py` 在 `SYNTH_QC=1` 時對第 1 句以後逐句偵測，異常依序重試 (seed0,rate)→(seed1,rate)→(seed0,1.0)→(seed1,1.0)，每句最多 4 次、全 run 重合成上限 `SYNTH_QC_RETRY_TOTAL`（趨勢設 4），皆異常則取分數最佳並印 WARN（不擋產線）；`tts_qc` 匯入失敗＝略過 QC。第 0 句（錨點）不檢查。晨報不設 `SYNTH_QC` → 完全不受影響。
- 產線設定變更（需使用者知悉）：`SYNTH_RATE` 1.05→**1.02**（1.05 四句全旗標，QC 會每句重試）；TTS `RuntimeMaxSec` 2400→3000、timeout 2500→3100（重試上限 4 次約 +10～20 min；service TimeoutStartSec=4200 仍夠）。
- 未驗證：整條趨勢線未端到端跑（下次 14:00 timer 首跑）；首跑請看 `synth.log` 的 `qc` 行與 WARN。

## 晨報 TTS 同新趨勢：rate 1.0→1.02＋異常偵測重合成（2026-12-23，使用者指示）
- 改動：`pipeline.py` 的 `synth_fixed()` systemd-run 加 `SYNTH_RATE=1.02`、`SYNTH_QC=1`、`SYNTH_QC_RETRY_TOTAL=2`（每事件；機制同新趨勢，見上節）。備份 `pipeline.py.bak-20261223-rate102qc`。非固定音色的退路配音路徑（pipeline.py 的 `bm_synth`）未動。
- 試聽（2026-12-23 晨報事件 1 文案 9 句，實際走 synth_fixed＋QC，各 −24.0 LUFS）：`~/work/tts-env/morning_102/morning_rate102qc_n24.mp3`（語音 74.5 s）對照原 rate1.0 `morning_rate100_n24.mp3`（80.3 s，縮約 7%）。QC：第 1 句重合成 2 次後以 rate1.0 通過；第 2、8 句旗標但重試額度已用完（f0_out=6，剛好在閾值），保留並印 WARN；第 0 句為錨點不檢查。對照原 1.0 版以同一偵測器掃也有 1 句旗標（第 4 句）。聽感未驗證。
- 逾時評估：此 9 句 TTS 實測 33.6 min（原 21–24 min，+約 10 min，2 次重試）；晨報 3 事件序列產製，+10 min×3 會讓第 3 支（原 07:21 完成）超過 07:40 發布。對策：`impact-radar-video.timer` 06:00→**05:30**（hermes 04_final 近三日寫入約 03:02–03:05，12-22 事故日例外 07:43），備份 `.timer.bak-20261223-0530`，repo `video/systemd/` 同步；單次 service TimeoutStartSec=2h、synth_timeout=3600 不變。最壞（重試額度用盡）第 3 支約 07:20 前完成。
- 生效：下一次 **2026-12-24 05:30** 的 `impact-radar-video.timer`。未驗證：整條晨報線（影片渲染、發布）未端到端跑；首跑請看 `out/<日期>/synth.log` 的 `qc` 行與 WARN，及三支是否趕上 07:10/07:25/07:40。

## 30 種視覺風格輪替：第 1 批（2026-12-23，使用者核准；第 1 批施工時輪替未啟用，之後已啟用）
- 完成：風格註冊表＋日期輪替（`style_registry.py`）、主題層（`style_themes.py`，02 財經終端機／05 雷達掃描／07 雜誌封面／09 紅黑警報／19 K線盤面）、退路、marker 記錄 `style`／`style_selected`／`renderer`。晨報與新趨勢同日同風格。機制與指令見 ARCHITECTURE §3.8。
- 輪替已啟用：本機 `config.json` 有 `style_rotation: true`（2026-12-23 第 2 批開工時讀到）。
- 驗證：5 支真實素材試點（1080x1920、82.97 s、-24.0 LUFS、音軌解碼 MD5 與 12-23 正式版相同、渲染 246～356 s、渲染 scope 記憶體峰值 742～863 MB）；變體（長標題＋受益受害各 6 檔）五款 DOM 版面檢查 0 問題、09 實渲成功；退路故意失敗（→01 opuscar、→靜態版）通過；新趨勢線五款版面檢查 0 問題、05 實渲成功。皆未發布。
- 報告：claude-a1 `~/work/reviews/style-rotation-batch1-2026-12-23.md`；試點檔 `~/work/impact-radar-video/style_pilot/`（不入庫）。
- 批次進度：第 1～6 批完成，30 種滿池（見下方第 6 批）。
- 既有版面問題（01 現行版也有，本批未改）：標題末行可能落單一字；重點字卡英文詞超過 8 字被截（例 `Anthropi`）；6 檔個股時理由單行加「…」且貼近卡底。

## 30 種視覺風格輪替：第 2 批（2026-12-23；已登錄輪替，尚無真實排程執行）
- 完成：03 報紙頭版、04 極簡白、11 工程藍圖、12 黑金、18 機場看板。可輪替池 10 種。
- 輪替順序：2026-12-24＝19（錨點，維持原公告），之後 02、03、04、05、07、09、11、12、18 循環；**新風格首次上線 12-26（03）**。
- 驗證：5 支真實素材試點（2026-12-23-e3）1080x1920、64.47 s、-24.0 LUFS、音軌解碼 MD5 與正式版相同、渲染 181～194 s、記憶體峰值 719～767 MB；03 變體（長標題＋6+6 檔）實渲成功、五款變體 DOM 檢查 0 問題；新趨勢線五款版面 0 問題、04 實渲成功；11 故意失敗→01 opuscar、→靜態版通過；輪替連續 14 天與既有測試 0 失敗。皆未發布。
- 真實素材 DOM 檢查有 1 景報「卡內文字相疊」（2 檔大字卡），01／07／19 同樣出現；04 放大截圖字形未相疊，判為檢查器以行盒判定的誤報。
- 報告：claude-a1 `~/work/reviews/style-rotation-batch2-2026-12-23.md`；試點檔 `~/work/impact-radar-video/style_pilot/batch2/`（不入庫）。

## 30 種視覺風格輪替：第 3 批（2026-12-23；已登錄輪替，尚無真實排程執行）
- 完成：06 霓虹夜、13 夜市招牌、14 漫畫分鏡、16 像素電玩、28 包浩斯。可輪替池 15 種。
- 輪替順序（取代第 2 批所列順序）：12-24＝19（錨點不變）、12-25＝28、12-26＝02、03、04、05、06（12-30）、07、09、11、12、13（01-04）、14、16（01-06）、18（01-07）、19、28…。**新風格首次自動上線：28＝12-25**、06＝12-30、13＝01-04、14＝01-05、16＝01-06。
- 驗證：5 支真實素材試點（2026-12-23-e3）1080x1920、-24.0 LUFS、音軌解碼 MD5 與正式版相同、無黑邊；變體（長標題＋6+6 檔）五款 DOM 0 問題、14 實渲成功；新趨勢線五款版面 0 問題、28 實渲成功；16 故意失敗→01 opuscar、→靜態版通過；測試 0 失敗。皆未發布。
- 已知：真實素材 DOM 的「卡內文字相疊」1 景同 01（共用版型誤報）；6 檔個股時理由單行貼卡底（各款共有）。
- 報告：claude-a1 `~/work/reviews/style-rotation-batch3-2026-12-23.md`；試點檔 `~/work/impact-radar-video/style_pilot/batch3/`（不入庫）。

## 30 種視覺風格輪替：第 4 批（2026-12-23；已登錄輪替，尚無真實排程執行）
- 完成：08 筆記本、10 粉彩卡片、15 等高線地圖、17 水墨、27 郵票明信片。可輪替池 20 種。
- 輪替順序（取代第 3 批所列順序）：12-24＝19（錨點不變）、12-25＝27、12-26＝28、12-27＝02、之後依 id 遞增（20 天一輪）。**新風格首次自動上線：27＝12-25**、08＝01-02、10＝01-04、15＝01-09、17＝01-11。
- 驗證：5 支真實素材試點（2026-12-23-e3）1080x1920、-24.0 LUFS、音軌解碼 MD5 與正式版相同、無黑邊；變體（長標題＋6+6 檔）五款 DOM 0 問題、27 實渲成功；新趨勢線五款版面 0 問題、27 實渲成功；17 故意失敗→01 opuscar、→靜態版通過；測試 0 失敗。皆未發布。
- 已知：真實素材 DOM 的「卡內文字相疊」1 景同 01（共用版型誤報）；本機無中文襯線字型，17 水墨標題為黑體。
- 下一步：使用者比對五款外觀（要擋 27 須在 12-25 05:30 前）；第 5 批（20／21／22／23／26）。
- 報告：claude-a1 `~/work/reviews/style-rotation-batch4-2026-12-23.md`；試點檔 `~/work/impact-radar-video/style_pilot/batch4/`（不入庫）。

## 30 種視覺風格輪替：第 5 批（2026-12-24 凌晨完工；已登錄輪替，尚無真實排程執行）
- 完成：20 衛星雲圖、21 復古電視、22 便利貼牆、23 工業銘牌、26 交通號誌。可輪替池 25 種。
- 輪替順序（取代第 4 批所列順序）：12-24＝19（錨點不變）、12-25＝20、12-26＝21、12-27＝22、12-28＝23、12-29＝26、12-30＝27、12-31＝28、01-01＝02、之後依 id 遞增（25 天一輪）。**新風格首次自動上線：20＝12-25**。
- 驗證：5 支真實素材試點（2026-12-23-e3）1080x1920、-24.0 LUFS、音軌解碼 MD5 與正式版相同、無黑邊；變體（長標題＋6+6 檔）五款 DOM 0 問題、23 實渲成功；新趨勢線五款版面 0 問題、23 實渲成功；21 故意失敗→01 opuscar、→靜態版通過；`tests/test_*.py` 五支 0 失敗。皆未發布。
- 已知：真實素材 DOM 的「卡內文字相疊」1 景同 01（共用版型誤報）。
- 下一步：使用者比對五款外觀（要擋 20 須在 12-25 05:30 前）；第 6 批（24／25／29／30＋01 納入輪替）。
- 報告：claude-a1 `~/work/reviews/style-rotation-batch5-2026-12-23.md`；試點檔 `~/work/impact-radar-video/style_pilot/batch5/`（不入庫）。

## 30 種視覺風格輪替：第 6 批＝最後一批（2026-12-24 凌晨；30 種滿池）
- 完成：24 櫻花粉、25 深海聲納、29 森林、30 星圖；01 Broadcast News 納入輪替。淘汰方式與 30 種清單見 ARCHITECTURE §3.8。
- 輪替順序（取代第 5 批所列順序）：依 id 遞增、30 天一輪；12-24＝19（錨點不變）、12-25＝20…12-28＝23、**12-29＝24**、12-30＝25、12-31＝26、01-01＝27、01-02＝28、01-03＝29、01-04＝30、01-05＝01…01-22＝18。
- 驗證：5 支真實素材試點（2026-12-23-e3；01／24／25／29／30）1080x1920、-24.0 LUFS、音軌解碼 MD5 與正式版相同、無黑邊；變體（長標題＋6+6 檔）四款新風格 DOM 0 問題、30 實渲成功；新趨勢線四款版面 0 問題、25 實渲成功；29 故意失敗→01 opuscar、→靜態版通過；`tests/test_*.py` 五支 0 失敗。皆未發布，未改 config／排程。
- 已知：真實素材 DOM 的「卡內文字相疊」1 景同 01（共用版型誤報）；6 檔個股時理由單行貼卡底（各款共有）。
- 下一步：使用者比對外觀（要擋 20 須在 12-25 05:30 前；24 須在 12-29 05:30 前）；累積 2～3 輪觀看數據後決定淘汰。
- 報告：claude-a1 `~/work/reviews/style-rotation-batch6-2026-12-23.md`；試點檔 `~/work/impact-radar-video/style_pilot/batch6/`（不入庫）。

## BertVITS2pp_pretrained 授權更新：作者回覆 MIT、可商用（2026-12-24 查證；產線不換）
- 結論：上節「未標示」已被更新——作者 KdaiP 於 2026-12-23 14:10 UTC 在 issue #1 回覆：pretrained 權重為 **MIT（同主 repo）**，含營利 YouTube 影片的生成音訊在內的商用**允許**，並已補 HF 模型卡 license 欄位。
- 證據（2026-12-24 實測）：
  - 回覆原文：https://github.com/KdaiP/BertVITS2pp/issues/1#issuecomment-7995704379 （issue 仍 open，留言者 KdaiP）。
  - HF 模型頁 https://huggingface.co/KdaiP/BertVITS2pp_pretrained ：API `cardData.license=mit`、tags 含 `license:mit`；README 前置欄位 `license: mit`；檔案僅 `checkpoint.pt`、`README.md`、`.gitattributes`；模型快照 sha `2e064d58e3bf0fab5d38cd62738570e351078d04`、lastModified 2026-12-23T13:53:36Z（日後若被改，以此快照為當時證據）。
  - 主 repo LICENSE＝MIT（GitHub API `spdx_id=MIT`）。
- 範圍／殘餘：授權僅涵蓋 `BertVITS2pp_pretrained`；同作者 `BertVITS2pp_finetuned` 仍為 CC-BY-NC-SA 4.0（禁商用）。README 仍未列訓練資料來源與其授權，作者的 MIT 聲明是否涵蓋上游資料／上游 Bert-VITS2 權重（我先前查為未標示）**未再查證**，這是作者陳述、非法律意見。
- 產線：**未換**，仍 BlueMagpie（Apache-2.0）；等使用者決定是否換男聲。

## 換男聲：晨報＋新趨勢 TTS 改用 BertVITS2pp 男聲克隆（2026-12-24 使用者核准；2026-12-25 起首跑生效）
- 前提：作者 KdaiP 確認 pretrained 權重 MIT、可商用（見上節；並已於 issue #1 回覆致謝：https://github.com/KdaiP/BertVITS2pp/issues/1#issuecomment-8014325015 ）。
- 機制：`video/impact-radar-video/voice_engine.json`（`engine`＋`effective_from=2026-12-25`）決定引擎；`voice_engine.py` 提供 `engine()`／`bv2_cmd()`，環境變數 `VOICE_ENGINE_FORCE=bv2|bluemagpie` 可強制（試點／回滾）。**回滾＝把 json 的 engine 改成 `bluemagpie`**（或刪檔）。
- 新增 `synth_bv2.py`（在 `~/work/tts-env/bertvits2pp/venv` 跑；該 venv 為此裝了 scipy）：參考音檔＝BlueMagpie 風格描述合成的男聲 `male/ref_m1_s0.wav`（Apache-2.0）、`length_scale=0.67`、`max_chars=30`（避免記憶體超 6G）、去直流＋15/40ms 淡入出、重取樣 16 kHz 單聲道（下游斷言 16k/mono）、每句 −24 LUFS 且 peak≤−3 dBFS。去代碼沿用 pipeline 的 `strip_codes`（晨報）／新趨勢既有旁白清理，BV2 前不另改。
- QC：沿用 `tts_qc.check`，旗標則換 torch seed 重合成（每句≤3 次、全 run 上限 3）。**閾值是女聲 BlueMagpie 校出來的**；實測男聲晨報 9 句、新趨勢 8 句全部一次通過，但因從未觸發，重試路徑在 BV2 上未實戰驗證。
- 退路：`pipeline.py`（晨報）與 `trend_video_daily.py`（新趨勢）都先跑 BV2（systemd scope 6G、逾時 2400 s），任何失敗（rc≠0、句數不符、逾時）→ alert → 清空 wav → 沿用原 BlueMagpie（rate1.02＋QC）流程。實測：故意讓 BV2 失敗（`BV2_LENGTH_SCALE=abc`）→ 立即 alert 並進入 BlueMagpie，2 句 294 s 完整產出 wav（該測試於 08:34 在 `logs/alerts.log` 留了兩行測試告警，非真實事故）。
- 備份：`pipeline.py.bak-20261224-bv2`、`trend_video_daily.py.bak-20261224-bv2`（claude-a1 本機）。
- 試點完整影音（晨報 12-23 事件 1 文案，強制 bv2，`out/pilot-bv2/video.mp4`）：TTS 132 s（BlueMagpie 實測 21–33 min）、渲染 234 s、1080×1920、影音長度皆 63.63 s＝語音 60.92 s＋9×0.3 s GAP；響度 −21.2→−24.0 LUFS（loudness.normalize）。字幕對齊：影片音訊靜音點（4.96／21.90／37.25／40.67／43.21／47.56／52.76／60.04／63.22 s）對預期句界（5.00／21.94／37.30／40.72／43.26／47.60／52.80／60.13／63.32 s）誤差 ≤0.09 s；抽幀 2／12／30／52 s 畫面與當時句子一致（標題、事件、衝擊、時間軸）。版面既有的長標題截斷（如「Anthropi」）與換聲無關。
- 新趨勢 12-23 文案 8 句 BV2：TTS 115 s，語音 55.7 s（BlueMagpie 78.3 s），16k 單聲道。聽感試聽檔：`~/work/tts-env/bv2_prod/bv2_male_morning_n24.mp3`（60.9 s）、`bv2_male_trend_n24.mp3`（55.7 s），皆 −24.0 LUFS。
- 語速注意：length_scale 0.67 使旁白總長比 BlueMagpie 短約 24%（晨報 60.9 vs 80.3 s），是否「正常語速」需使用者聽；`BV2_LENGTH_SCALE` 環境變數可調（預設 0.67）。
- timer 評估：晨報每事件 TTS 約 2.2 min、全流程約 7 min，三事件約 20～25 min（原 82 min），**可調回 06:00**（06:25 前完成，遠早於 07:10 發布）。但 BV2 若全面失敗退回 BlueMagpie，最壞約 +80 min、06:00 起跑會趕不上 07:40，故首跑前**維持 05:30**，首跑成功後再決定是否改回 06:00（改法：`impact-radar-video.timer` OnCalendar）。新趨勢 14:00 timer 不動；其 TTS 由約 13 min 降到約 2 min。
- 授權／殘餘：BV2 權重 MIT 為作者陳述（上游資料授權未再查）；男聲參考音檔由 BlueMagpie 合成（Apache-2.0）。未驗證：整條晨報／新趨勢線未在正式 timer 下跑過（12-25 05:30 起），今日 14:00 新趨勢仍是 BlueMagpie（`effective_from=2026-12-25`）。首跑請看 `out/<日期>/synth_bv2.log` 的 `qc` 行與 alerts.log 有無「退回 BlueMagpie」。

## 男聲韻律／停頓改善試點（2026-12-24，只試聽，產線不改，12-25 首跑照常）
- 起因：使用者聽男聲整體好很多，問聲調起伏與中斷（停頓）能否改善。同文案＝12-23 晨報事件 1 的 9 句；量測腳本 `~/work/tts-env/bv2_prosody/measure.py`，結果 `measure.txt`。
- 試聽（皆 −24.0 LUFS，句間 0.3 s，同目錄）：`prosody_base_n24.mp3`（現行，60.9 s）、`prosody_A_p2_long_n24.mp3`（A：保守，59.6 s）、`prosody_B_p4_hi_n24.mp3`（B：加大隨機性，62.0 s）；三者 tts_qc 皆無旗標。
  - A＝`max_chars` 30→48、句間停頓 0.2→0.3 s、逗號停頓 0.1→0.15 s；B＝A＋`noise_scale` 0.6→0.9、`noise_scale_w` 0.8→1.0、`sdp_ratio` 0.5→0.8。
- 量測（9 句；BlueMagpie 12-23 原版供參考）：

  | 版本 | 總長 s | 句內停頓數 | 停頓均值 s | 最長 s | F0 標準差(半音) | F0 p10–p90(半音) | 停頓前後音高落差(半音) |
  |---|---|---|---|---|---|---|---|
  | 現行 BV2 | 60.9 | 23 | 0.18 | 0.24 | 2.45 | 6.3 | 5.1 |
  | 僅加長停頓(0.32/0.16) | 61.2 | 23 | 0.19 | 0.28 | 2.45 | 6.3 | 5.1 |
  | A | 59.6 | 23 | 0.19 | 0.31 | 2.39 | 6.2 | 5.3 |
  | B | 62.0 | 29 | 0.21 | 0.34 | 2.57 | 6.9 | 4.4 |
  | A＋noise 0.7/sdp 0.65/ls 0.70 | 63.0 | 22 | 0.22 | 0.32 | 2.35 | 6.2 | 5.1 |
  | BlueMagpie 1.0（參考） | 80.3 | 24 | 0.23 | 0.52 | 4.17 | 10.9 | 5.0 |
  | 5 句極端 noise/sdp=1.0 | 47.2(5 句) | 23(5 句) | 0.24 | 0.54 | 2.45 | 6.0 | 4.3 |
- 發現（有數據的部分）：
  1. 男聲音高起伏（F0 標準差 2.45、p10–p90 6.3 半音）明顯比 BlueMagpie（4.17／10.9）平；`noise_scale`／`sdp_ratio`／`length_scale` 怎麼調都只動到 ±0.1～0.2 半音，**這些旋鈕提不了音高起伏**；極端值（全 1.0）反而讓停頓變不規則（最長 0.54 s、>0.35 s 的 5 個）。
  2. 句內停頓目前都落在 0.1～0.24 s，主要由模型自己依標點產生；`sentence_pause`／`clause_pause` 只在**我們切塊的邊界**生效（max_chars=30 時 9 句只有 15 塊、其中 2 個邊界是 pause=0 的「詞中切」，4 個逗號邊界），所以調它們幾乎不改變聽到的停頓。把 max_chars 提到 48 後塊數降到 11、詞中切為 0，是唯一對「中斷」有結構性幫助的改動；記憶體上限（75 字會超 6G）在 48 下實測可完成，但未量峰值。
  3. 停頓前後音高落差約 5 半音（句尾下降後重新起音）；B 降到 4.4，是各版本中最小。
- 未試／做不到：①參考音檔韻律（目前唯一一條 `ref_m1_s0.wav`，風格描述合成；換更有起伏的參考需再用 BlueMagpie 合成，每條約 285 s，未試）；②`reference_weights`（多參考混合）未試；③後製音高調整（WORLD/PSOLA）未試，且有失真風險。聽感是否「較好」未驗證，需使用者聽 A／B。
- 產線：**未改設定**（預設值＝現行：mc30、0.2/0.1、0.6/0.8/0.5、ls0.67）；`synth_bv2.py` 新增環境變數旋鈕 `BV2_MAX_CHARS`／`BV2_SENT_PAUSE`／`BV2_CLAUSE_PAUSE`／`BV2_NOISE_SCALE`／`BV2_NOISE_W`／`BV2_SDP`（不設＝原行為），備份 `synth_bv2.py.bak-20261224-prosody`。若使用者選 A 或 B，只需在 `voice_engine.bv2_cmd` 加對應 `--setenv`。

## 女聲克隆試聽（BertVITS2pp＋BlueMagpie 台灣腔參考；2026-12-24，只試聽，產線不改）
- 做法：同 12-23 晨報事件 1 的 9 句，`synth_bv2.py` 新增環境變數 `BV2_REF`（預設＝男聲參考，不設行為不變；備份 `synth_bv2.py.bak-20261224-ref`），參考音檔＝`~/work/tts-env/bertvits2pp/ref_bluemagpie.wav`（BlueMagpie A 版女聲 12.4 s，Apache-2.0）。兩版：現行參數（mc30、0.2/0.1、ls0.67）與 A 版（mc48、0.3/0.15）。
- 試聽（−24.0 LUFS，句間 0.3 s，`~/work/tts-env/bv2_female/`）：`female_f_current_n24.mp3`（59.0 s）、`female_f_A_n24.mp3`（58.5 s）；tts_qc 兩版皆無旗標。
- 量測（9 句）：

  | 版本 | 總長 s | 句內停頓數 | 停頓均值/最長 s | F0 標準差(半音) | F0 p10–p90(半音) | 停頓前後音高落差(半音) | F0 中位 Hz |
  |---|---|---|---|---|---|---|---|
  | 女聲克隆 現行參數 | 59.0 | 27 | 0.21／0.32 | 2.05 | 5.3 | 3.6 | 193 |
  | 女聲克隆 A | 58.5 | 26 | 0.22／0.33 | 2.06 | 5.4 | 3.7 | — |
  | 男聲克隆 現行 | 60.9 | 23 | 0.18／0.24 | 2.45 | 6.3 | 5.1 | 119 |
  | 男聲克隆 A | 59.6 | 23 | 0.19／0.31 | 2.39 | 6.2 | 5.3 | — |
  | BlueMagpie 1.0（12-23 原產線） | 80.3 | 24 | 0.23／0.52 | 4.17 | 10.9 | 5.0 | 120 |
- 發現：①女聲克隆音高起伏（標準差 2.05）比男聲（2.45）更平、約為 BlueMagpie（4.17）的一半；A 版對女聲幾乎沒有影響（起伏 2.05→2.06）。②克隆出的「女聲」基頻中位數 193 Hz，與 BlueMagpie 原聲（約 120 Hz）差很多，**不是同一個音色**——只是用其 12 秒音檔當參考，聲線由 BertVITS2pp 重新詮釋。③停頓前後音高落差較小（3.6 vs 男 5.1），停頓分布與男聲相近（均 0.1～0.33 s）。聽感好壞未驗證，需使用者聽。
- 產線：未改（12-25 起仍是男聲克隆）；要換女聲只需 `BV2_REF` 指向該參考音檔（並可選 A 版旋鈕）。

## 男聲「表情參考音」克隆試聽（2026-12-24，使用者核准；只試聽，產線不改）
- 做法：用 BlueMagpie（Apache-2.0）以起伏大的描述各合成 1 條男聲參考音（seed 0；e1＝「語氣生動有起伏、抑揚頓挫明顯、重點加重」317 s；e2＝「財經節目主持人、情緒飽滿、強調數字時提高音調」517 s），文案含問句／驚嘆句；再各自作為 `BV2_REF`，以 A 版停頓參數（mc48、0.3/0.15）克隆同 12-23 晨報 9 句。
- 試聽（−24.0 LUFS，句間 0.3 s，`~/work/tts-env/bv2_expr/`）：`expr_e1_A_n24.mp3`（60.6 s）、`expr_e2_A_n24.mp3`（61.2 s）；參考音檔 `ref_e1.wav`／`ref_e2.wav`；tts_qc 皆無旗標。
- 量測：

  | 版本 | F0 標準差(半音) | F0 p10–p90(半音) | 停頓前後音高落差 | 句內停頓 均值/最長 s | F0 中位 Hz |
  |---|---|---|---|---|---|
  | 參考音本身：現行 ref_m1_s0 | 3.42 | 8.7 | — | — | 121 |
  | 參考音本身：e1／e2 | 3.89／3.47 | 10.0／9.4 | — | — | 127／140 |
  | 男聲克隆 現行（原參考，現行參數） | 2.45 | 6.3 | 5.1 | 0.18／0.24 | 119 |
  | 男聲克隆 A（原參考） | 2.39 | 6.2 | 5.3 | 0.19／0.31 | 119 |
  | 表情參考 e1＋A | 2.12 | 5.6 | 4.4 | 0.19／0.32 | 120 |
  | 表情參考 e2＋A | 2.22 | 6.0 | 4.5 | 0.20／0.37 | 123 |
  | BlueMagpie 1.0（12-23 原產線） | 4.17 | 10.9 | 5.0 | 0.23／0.52 | 120 |
- 結論：**參考音的表情不會轉移到克隆結果**。表情參考音本身的音高起伏確有增加（e1 3.89 vs 3.42），但克隆出來的 F0 標準差反而略降（2.12／2.22 vs 2.39），離 BlueMagpie 的 4.17 仍差近一半；BertVITS2pp 的參考音檔只決定音色（speaker embedding），音高起伏由模型文本端決定。停頓分布無實質差異。聽感是否有差未驗證，需使用者聽。
- 剩餘未試方向：`reference_weights` 多參考混合（同屬音色層，預期無助）、後製音高起伏放大（WORLD/PSOLA，有失真風險）、微調模型（超出範圍且 finetuned 權重授權不同）。產線仍是男聲克隆＋原參考、現行參數。

## 男聲定案 A 版韻律參數已套進產線（2026-12-24，使用者定案；2026-12-25 首跑生效）
- 改動：`synth_bv2.py` 預設值改為 A 版——`max_chars` 30→**48**、句間停頓 0.2→**0.3** s、逗號停頓 0.1→**0.15** s（其餘 length_scale 0.67、noise 0.6/0.8、sdp 0.5 不變）。晨報（`pipeline.py`）與新趨勢（`trend_video_daily.py`）都呼叫同一支 worker，故一處生效；仍可用 `BV2_MAX_CHARS`／`BV2_SENT_PAUSE`／`BV2_CLAUSE_PAUSE` 環境變數覆寫；回到舊值＝把預設改回 30／0.2／0.1。備份 `synth_bv2.py.bak-20261224-A`（claude-a1 本機，repo 已同步新版）。
- 驗證（走真實 `pipeline.synth_fixed`＋`make_video`，12-23 晨報事件 1，`out/pilot-bv2/video.mp4`）：TTS 130 s、渲染 230 s；1080×1920，影音皆 62.33 s＝語音 59.63 s＋9×0.3 s；音訊靜音點對預期句界誤差 ≤0.08 s；抽幀 20 s 畫面對應事件章第 2 句；響度 −21.2→−24.1 LUFS；9 句 tts_qc 無旗標、句內停頓均值 0.19 s／最長 0.31 s、F0 標準差 2.39 半音。
- 記憶體：max_chars=48 下 BV2 worker 峰值 RSS 約 **3.6 GB**（輪詢取樣 2 s，6G 護欄內，原 mc30 約 3.0 GB）。
- 新趨勢路徑（12-23 文案 8 句）：TTS 114 s、語音 55.4 s、無 WARN。
- 未驗證：正式 timer 下整條線（12-25 05:30 晨報、14:00 新趨勢首跑）；聽感需使用者確認。timer 05:30 維持，首跑成功後再議改回 06:00（見「換男聲」節）。

## AI 揭露改依實際配音引擎＋回改今日 YT 說明（2026-12-25 施工中；使用者要求 12-26 05:30 前完成）
- 問題（實測）：`narration.py`（晨報）與 `trend_video_daily.py`（新趨勢）把「旁白為 AI 合成語音（BlueMagpie TTS）」寫死在 meta 說明欄，YouTube 說明欄即用它。12-25 起旁白實為 BertVITS2pp 男聲克隆（三支 `synth_bv2.log` 各 10 句、無退回告警），今日 3 支 YT（晨報 `2XwMDZ6asPI`、`wF84SX0i3ek`；新趨勢 `1wvcMw5_lrk`）說明欄讀回仍是 BlueMagpie TTS → 與事實不符。
- 其他平台掃描：FB Reels（Graph API 讀回近 10 支，含 12-25 三支）、FB 連結貼文、IG、Threads 的揭露句皆為通用「文稿與旁白由 AI 生成」，不含引擎名，**不需回改**（FB `posts` 邊讀取 400，改以 reels 讀回＋範本程式碼核對）；網站 `about.html`、影片畫面頁腳皆為通用「AI 合成語音／AI 彙整與合成語音」，不需改。
- 修法（明日起生效）：`voice_engine.py` 新增 `mark_used`／`fix_text`／`fix_meta`；晨報 `pipeline.synth_fixed()` 在 BV2 成功或 BlueMagpie 完成時各自記 `voice_used.json` 並改寫 `meta.json` 揭露句；新趨勢 `trend_video_daily.py` 於 TTS 後依 `bv2_ok` 改寫 meta 並重寫 `meta.json`。文字：男聲＝「BertVITS2pp TTS，參考音色由 BlueMagpie 合成」；退回＝「BlueMagpie TTS」。備份 `*.bak-20261225-disclosure`。
- 兩分支實測（`synth_fixed`，強制 bv2）：BV2 成功→meta 為 BertVITS2pp 字樣、`voice_used=bv2`；故意讓 BV2 失敗（`BV2_LENGTH_SCALE=abc`）→退回 BlueMagpie 完整產出→`voice_used=bluemagpie`、字樣 BlueMagpie TTS（此測試在 alerts.log 留測試告警兩行）。新趨勢路徑以 12-25 真實 meta 對 `fix_text` 兩引擎單元驗證（未整條跑）。
- 回改今日 YT：現有 OAuth（upload＋readonly）呼叫 `videos.update` 回 403 `insufficientPermissions`；需重新授權加 `youtube.force-ssl`（`yt_auth_url.py --manage`）。待使用者授權後回改並回讀。
- **未完成（待使用者授權，無人回覆）**：今日 3 支 YT 說明欄仍寫 BlueMagpie TTS。收尾步驟：①`python3 -I yt_auth_url.py --manage` 產網址，品牌頻道帳號同意後取導向 localhost 的完整網址；②先備份 `~/.yt_oauth.json`（12-25 已備份為 `~/.yt_oauth.json.bak-20261225-premanage`，授權後須再核對舊備份可刪時機）；③`python3 -I yt_auth_exchange.py '<完整網址>'`；④`python3 yt_fix_disclosure.py bv2 2XwMDZ6asPI wF84SX0i3ek 1wvcMw5_lrk`（自動改寫＋回讀）；⑤回讀公開頁確認、更新本節。新增 `force-ssl` 會使 token 權限變大（可改／刪頻道影片），完成後可考慮再改回 upload＋readonly。
- **已完成（2026-12-25 使用者授權後）**：YT OAuth 重新授權，scope＝upload＋readonly＋**force-ssl**（`yt_auth_exchange.py`，授權碼未寫入任何檔案）；今日 3 支（`2XwMDZ6asPI`、`wF84SX0i3ek`、`1wvcMw5_lrk`）說明欄揭露句以 `yt_fix_disclosure.py bv2` 回改為「BertVITS2pp TTS，參考音色由 BlueMagpie 合成」，API 回讀與公開 watch 頁（含 BertVITS2pp、不再含「BlueMagpie TTS）」）皆確認。`yt_stats.py` 仍可讀統計；token 回應含 upload scope（上傳權限在，未實際再上傳；12-26 晨報 07:10 將是首次實測）。舊 token 備份 `~/.yt_oauth.json.bak-20261225-premanage`（與 12-23 preprod 備份同列，12-26 後經使用者同意才刪）。force-ssl 讓 token 可改／刪頻道影片，已記於 `docs/CREDENTIALS.md`。

## 四平台數據深挖（2026-12-26 唯讀，未改產線）
- 報告：`docs/ANALYTICS-20261226.md`（逐支對照表、FB 貼文分型、時段、標題特徵、FB 留存、FB 連結版 0 觀看、IG 1–2、Threads；證據／推論分標）。
- 重點：YT 15 支合計 1,507 views，12-20、12-21（04:00–04:39 台北發布，63 s）兩支占 97%，其餘 13 支中位 3；FB Reels 中位 120（粉專僅 6 追蹤者，Reels 走推薦面），連結／文字／圖片貼文平均 ≈3（追蹤者規模，非故障）；IG Reels views 1–6、reach 1–3（7 追蹤者、帳號歷史主題不符）；FB 留存 3 s 52%／5 s 30%／10 s 18%；YT Analytics API 未啟用故無留存。
- 附帶：①查 FB 洞察時一段 Page token 字串曾顯示在對話輸出（未入檔），是否輪替待使用者決定；②上輪回改 YT 說明漏帶 `defaultAudioLanguage` 造成 3 支變 en-US，已修回 zh-TW（`yt_desc.py` 已修）。

## 全自動營運 P0（2026-12-26，使用者全權授權；明早 05:30 晨報／14:00 趨勢起生效）
目標：賺錢（自有產品導流）；紅線：官方 API、無自動互動他人、無買粉、AI 揭露、原創框架。本批只做 P0（①②③④），⑤選題加權、⑥獲利導流為 P1。
- **① 一稿四包裝**：
  - 前 3 秒結論衝擊句：`narration.impact_hook()` 把第 0 句旁白（＝字幕同一行）改成「{受益1}、{受益2}受惠，{承壓1}承壓。」≤20 字（名單直接取自報告，不另造內容；缺側則只寫一側；都缺退回原鉤子）；新趨勢 `trendnarr` 改為「新趨勢：{中文題目}。」（與 YT 標題同源，≤22 字，無題目退回舊鉤子）。實測 12-25 稿：鉤子 17 字、語音 3.05 s、第 1.5 s／3.0 s 抽幀字幕即該句，影片 51.6 s、1080×1920、−24.0 LUFS。
  - 各平台包裝（`social-publish/platform_copy.py`）：YT＝搜尋型短標題「{結論句}｜台股受益股 #Shorts」（≈30 字，原 60–70 字會被截斷）；IG＝首行結論句＋轉傳／收藏 CTA（3 種輪替）＋UTM 連結＋AI 揭露＋免責；Threads＝8 種提問輪替（含具名受益／承壓股）＋UTM 連結＋「AI 生成，非投資建議」；FB＝長說明（`fb_caption`，無連結）。
- **② FB 連結改留言**：Reel 說明不放連結；Reel 與影音專屬貼文各發一則「首則留言」（完整報告含 UTM＋YouTube 連結＋「AI 生成」聲明）；影音貼文主文不再附連結卡。hermes 端 `fb_video_publish.py`／`fb_trend_publish.py` 加 `comment_once()`（marker 防重複，失敗只印不擋）；本機 `fb_video.py` 把 `fb_caption`／`fb_comment` 放進 meta；舊 meta 無此欄位則走舊流程（可回退）。API 可行性已實測：對現有 Reel／貼文各發一則測試留言並立即刪除，皆成功（測試留言在公開頁短暫可見數秒）。主文（06:30 hermes 主貼文）未動。
- **③ AI 標籤**：
  - YouTube：`status.containsSyntheticMedia` 可在 insert／update 寫入、**不會被 videos.list 回傳**（官方文件），故讀回為空≠沒設；上傳程式本來就設 true。
  - Instagram：Meta changelog（2026-06-22）新增 container 參數 `is_ai_generated`，可讀回 `GET /{media}?fields=is_ai_generated`；`ig_reel_publish.py` 已帶 true（被拒則退回不帶旗標）並於發布後讀回印出。現有 IG Reels 讀回皆 false（證明欄位可讀）。**尚未真實發布驗證**。
  - Facebook Reels：官方文件未見對應參數；`fb_*_publish.py` 的 finish 呼叫嘗試帶 `is_ai_generated=true`，被拒自動退回，結果印在 log【未驗證，視首跑】。Threads：無標籤 API。
  - 全平台保留文字揭露＋非投資建議聲明（YT 說明、IG、FB 說明＋留言、Threads、影片頁腳、網站）。
- **④ 數據迴圈**：`~/work/analytics/`（repo `video/analytics/`）。`collect.py`（systemd user `impact-radar-analytics.timer` 每日 23:40）唯讀抓 YT（逐支觀看／讚／留言／秒數）、FB Reels（views、plays、平均觀看、留存 1/3/5/10/15/30 s、重播、讚留言）、FB 影音貼文（post_media_view）、IG（views／reach／shares／saved／total_interactions／平均觀看／is_ai_generated）、Threads（views／讚／回覆／轉發），寫 `data/日期.json`＋`metrics_long.csv`；FB／IG 經 ssh 在 hermes 跑 `metrics_fb_ig.py`（token 只在 hermes）。`experiments.jsonl`＝每 key 一筆實驗紀錄（鉤子型、標題型、風格、時段、引擎、秒數；只寫一次）；`weekly_review.py`（週日自動、也可手動）依分組出各平台平均並給「樣本≥3 且落後」的淘汰**建議**（不自動改產線）。已實測：15 支＋FB／IG 16 key＋Threads 14 則入庫，週檢討可產出（`reports/weekly-2026-12-26.md`）。
  - 限制：**連結點擊**目前量不到（靜態站無分析，UTM 已加在連結上，需 P1 加 Cloudflare Web Analytics 或自有轉址計數）；YT 留存需啟用 YouTube Analytics API（待使用者）；`metrics_long.csv` 同日重跑會重複列，分析時取每日最後一筆。
- **備份**：`narration.py.bak-20261226-hook`、`trendnarr.py.bak-…-hook`、`trend_video_daily.py.bak-…-hook`、`platform_copy.py.bak-…-pack`、`fb_video(_publish).py.bak-…-comment`、`fb_trend_publish.py.bak-…-comment`、`ig_reel_publish.py.bak-…-ailabel`。回退＝還原對應檔。
- **明早首跑要看**：①晨報 05:30 起三支的首句是否為結論句、`synth_bv2.log`；②07:10 起 FB 是否出現首則留言（hermes staging `fb_reel_comment.txt`／`fb_feed_comment.txt`）、log 內 `is_ai_generated` 行；③IG 讀回 `is_ai_generated`；④23:40 `analytics` 快照；⑤YT 標題已改短（含「台股受益股」）。
- **P1（尚未做）**：⑤選題加權（Trends＋熱門話題，守台股關聯與事實查證、不標題黨）；⑥網站訂閱／自有產品導流位＋UTM 點擊量測（需決定產品／訂閱方式與是否加 CF Web Analytics）；FB／Threads 檔案連結檢查。

## 全自動營運 P1（2026-12-26，使用者定案產品＝免費名單磁鐵「台股高股息 ETF 除息行事曆＋配息試算表」；付費品後續）
- **落地頁（已上線，實測 200）**：`/etf-calendar/`（`etf-dividend-calendar.xlsx`、`etf-dividend-history.csv`、`data.json`；repo `etf-calendar/`）。0056／00878／00919／0050／00918 的歷史除息日、發放日、每單位現金配息（FinMind TaiwanStockDividend，FinMind key 只在 hermes，由 `build_etf.py` 經 ssh 取資料）；線上試算（持有單位×近 12 個月配息，瀏覽器實測 1000 單位×五檔＝19,186 元，與手算一致）；Excel 三張表（試算、月現金流試算、歷史配息，公式可算）＋說明與非投資建議聲明＋AI 揭露。只用歷史／已公告資料；未公告的下次除息只標「依歷史月份推估，非公告」；不含價格與殖利率（無此資料）。0050 分割說明依投信公告、未逐項核對公告原文【未驗證】。
- **站台整合**：hermes `build_static_site.py` 的保留清單加入 `etf-calendar`（否則每日重建會洗掉）、導覽列加「ETF 除息行事曆」（備份 `.bak-20261226-etf`）；repo 內建置程式 `video/etf-calendar-builder/`（本機 `~/work/etf-calendar/`，venv 內 openpyxl）。目前資料為手動／建站時產生，**尚無自動排程更新**（下一步：週更 timer，需決定是否由 timer 直接 commit/push）。
- **導流連結（程式化）**：`platform_copy.landing(ch, campaign)`——落地頁 HTTP≠200 就不放連結；YT 說明、FB 首則留言、Threads 貼文、IG 說明（文字，IG 說明欄連結不可點）各放通路專屬路徑 `/etf-calendar/go/{yt|fb|ig|threads}/`＋UTM；**FB 粉專「網站」欄位已用 API 設為 `/etf-calendar/go/fb/`**（實測讀回成功）。FB 貼文置頂／IG 簡介連結／Threads 簡介：Graph／Threads API 無對應寫入（置頂無 API；IG／Threads 簡介目前為空，只能手動填），已列為使用者手動項。
- **點擊計數（卡點）**：靜態站無伺服器端；我改以「通路專屬路徑」區分來源（`/go/yt|fb|ig|threads/`），只要在 Cloudflare 後台為此站啟用 **Web Analytics** 並取得 beacon token，寫入 `~/work/etf-calendar/wa_token.txt` 後重建（`build_etf.py` 自動注入 beacon），即可在 CF 後台逐路徑看訪問數；讀取數字進每日 collect 還需 CF API token（Analytics 讀取）。目前**沒有 token → 尚無點擊數**；Workers 轉址計數法需要新增 wrangler 設定、動到正式部署，未採用。
- **YouTube Analytics API 評估**：卡點明確——①專案 123343303290 未啟用 YouTube Analytics API（呼叫回 403 並提示到 Cloud Console 啟用；以現有 token 呼叫 serviceusage 亦 403，無法程式化啟用）；②token 缺 `yt-analytics.readonly`（`yt_auth_url.py --manage --analytics` 已備好授權網址產生，需使用者同意一次）。收尾（使用者）：到 https://console.developers.google.com/apis/api/youtubeanalytics.googleapis.com/overview?project=123343303290 按「啟用」→ 我產授權網址 → 同意 → `collect.py` 已內建 `yt_analytics()`（平均觀看百分比／秒數／訂閱增加），就緒即自動入庫。
- **選題加權（新趨勢）**：hermes 實際使用的 `scripts/trend_gate.py` 加入 ①Google Trends 台灣每日熱搜 RSS（`hot_terms()`，快取 3 小時，抓不到＝不加權）：題目與熱搜詞／相關新聞標題重疊則 total 最多 +12，**僅限台灣關聯分 tw≥15 的題目**（實測：NBA 熱搜題 tw=0 不被加權，台積電題 71 分居首）；②事實查證守門：標題／描述含傳聞類字眼（傳聞、據傳、爆料、疑似、rumor…）且跨來源重複 <2 → total −25 並標記 `UNVERIFIED`。備份 `trend_gate.py.bak-20261226-hot`。**晨報事件選題（O1 prompt）未動**（改 LLM 提示風險高，留待單獨評估）。
- 限制／未驗證：①所有新連結的真實發布流程要等明早 05:30／14:00；②FB 首則留言與 AI 標籤同 P0；③落地頁上線後的實際流量與名單蒐集：目前**沒有 Email 蒐集**（免註冊下載；站台隱私頁寫明不蒐集個資），若要名單需決定表單服務（例如自有收件箱／第三方表單）並更新隱私頁。

## 影音品質體檢修復（2026-12-26，使用者授權自動處理；不改配音聲音）
- 已知毛病與修法（`opusvideo.py`／`hfvideo.py`／`social_publish.py`／`platform_copy.py`，備份 `*.bak-20261226-{wrap,lat,cover,landing}`；所有 30 風格共用此排版引擎，一處修好全部受惠）：
  1. **標題／字幕末行落單字**：`fit()` 加 `balance()`——末行只剩 ≤2 個有效字（或寬度 <18%）時逐步縮窄斷行寬度重排（行數不變）。以近 20 天 110 句旁白＋標題×3 組版面幾何實測：落單末行 **77 → 0**。
  2. **跨行斷詞（「模／型」「伺服／器」「承／壓」）**：`tokens()` 對連續中文用 jieba（`vendor/jieba`，HMM 關閉＋~110 個財經／新聞詞庫）切詞，斷行以詞為單位；vendor 缺失時退回逐字（fail-open）。實測標題變成「輝達轉型前沿AI／模型公司 台廠AI／伺服器鏈訂單／結構改變」。限制：詞庫外的詞（如「不變」）仍可能被拆，已補常見詞但無法窮盡。`vendor/` 不入 git，重建：`pip install --target video/impact-radar-video/vendor jieba`。
  3. **英文詞截斷（Anthropic→Anthropi）**：`hfvideo.LAT` 改整詞比對（原 `{1,7}` 會切 9 字母詞），關鍵字長度上限對英文詞放寬到 14；實測 DeepSeek／Anthropic／ASIC 皆整詞。
  4. **6 檔個股理由貼卡底、字太小**：≥5 檔時理由字級僅 22 px（手機約 7 px 讀不到）且貼卡底 → 改為 ≥5 檔只留名稱＋代碼（放大）、>3 檔上下內距加大（16→30）；3–4 檔維持理由。
  5. **封面**：IG／FB 封面主標由「結論句前半」改為完整結論句、逗號後換行、字級依最長行自適應；兩文字區加 `text-wrap:balance; word-break:keep-all`（避免孤字／詞中斷行）。
- 驗證：①以含 6 受益＋6 受害個股的合成稿（靜音音軌，只驗版面）各渲染 01、20、30、05、13、24 六款（含 opuscar 與 5 款主題），抽幀「標題幕／受益股幕／受害股幕」皆無落單字、無詞中斷、6 檔名稱與代碼清楚、理由不再貼底；②真實 3 檔稿（12-25-e2）以 01、24 再渲染抽幀（見下）；③封面以 12-25 稿重生，結論句兩行、清楚。
- 未做／限制：30 風格只抽查 6 款代表（01 與 05／13／20／24／30），其餘 24 款共用同一排版引擎但各自配色／裝飾未逐款抽幀；手機小畫面以 330–420 px 寬縮圖目測，非實機；「事件／衝擊」列只顯示 `AI`、`ASIC` 等關鍵字（既有設計，資訊量低，未改）。

## 每日取數補查與欄位補強（2026-12-26 08:47）
- **查到**：本系統唯一的每日取數是 `impact-radar-analytics.timer`（**23:40**，12-26 02:43 才建，**尚未首跑**）；系統內**沒有 08:30 取數排程，也沒有 `checked_at` 欄位**——muse-c 看到 01:38 的 `checked_at` 不是本流程產出，來源疑為 wiki 側另一個工作（未查證，不在本 repo／hermes crontab／~/work 內）。因此不是「失敗」，是「08:30 這個排程在這裡不存在」。
- **補跑**：08:46 手動 `collect.py` 全量取數（YT／FB／IG／Threads，17 支）；快照 `data/2026-12-26.json` 新增 `checked_at`／`collected_at`（ISO +08:00）與 `gaps`。同日 `metrics_long.csv` 會有重複列（12-26 兩次以上取數），分析時取每 key／metric 最後一列。
- **新欄位**：`fb_reel.first_comment`／`fb_feed.first_comment`（marker 存在＝1）、`ig_reel.is_ai_generated`（0/1，原為布林被長表濾掉）。IG sends＝既有 `ig_reel.shares`（IG 以 shares 計「傳送」）。
- **今早首批實證**：12-26 晨報兩支（`2026-12-26-e2`、`2026-12-26`）FB Reel／動態貼文 `first_comment=1`、IG `is_ai_generated=1`——P0 的 FB 首則留言與 IG AI 標籤首次實跑成功。
- **缺口（拿不到）**：①YT viewed-vs-swiped：未驗證，YT Analytics API 未啟用（403），啟用後才能確認有無此指標；②FB AI 標籤：video_reels 無可讀欄位；③YT AI 標籤：`containsSyntheticMedia` 可寫不可讀。
- 若要 08:30 取數：把 timer 改成每日 08:30＋23:40 兩次即可（未做，待決定；07:40 最後一支發布後 50 分鐘才有 IG 指標，08:30 偏早）。

## metrics 擴欄＋央行題評估＋P0 實發驗證（2026-12-26 09:20，task_32abbe043f4b）
- **擴欄（`collect.py`／`metrics_fb_ig.py`，已部署 hermes；備份 `*.bak-20261226-perm`）**：新增 `~/work/analytics/posts.csv`（每 key×平台一列、每次覆寫為最新）＝ batch_id（`日期-AM`／`日期-PM-trend`）、type（yt short／fb reel／fb feed_link_post／ig REELS／threads video_post）、permalink、scheduled（晨報 07:10/07:25/07:40 時段；趨勢 14:00 起跑）、actual_at、delay_min（**僅 12-26 起算**，更早日期發布時段不同故留空）、first_comment＋first_comment_id（FB reel／feed）、ai_label（IG labeled/NOT_labeled；YT set_unverifiable；FB no_api；Threads text_disclosure_only）。`data/日期.json` 新增 `account`（FB 粉絲 6、IG 追蹤 7／貼文 20、YT 訂閱 7、Threads 追蹤 0＝**未驗證**，Threads followers_count 對小帳號可能回 0）；`metrics_long.csv` 加 `_account` 列；YT 加 `views_7d`（今日累計−7 天前快照；歷史不足回空＝缺口，最早 12-26 起、約 01-02 才有值）。IG sends＝`shares`、saves＝`saved`（既有）。
- **仍拿不到（缺口）**：YT viewed-vs-swiped（Analytics API 未啟用 403，未驗證有無此指標）、FB AI 標籤（無讀取欄位）、YT AI 標籤（`containsSyntheticMedia` 可寫不可讀）、點擊（待 Cloudflare Web Analytics）。
- **P0 實發驗證（12-26 晨報 05:30 批）**：①FB 首則留言：兩支（`2026-12-26`、`-e2`）的 Reel 與動態貼文共 4 則留言皆已發出，Graph 回讀 `created_time` 與貼文同時（07:10:33／07:10:44 台北），內容含完整報告連結、YouTube 連結、ETF 名單磁鐵連結（`/etf-calendar/go/fb/`，UTM 正確）。②IG AI 標籤：兩支 `is_ai_generated` 回讀＝1。③Threads 文字揭露在發。**12-26 只有 2 支（07:40 第 3 則無影片）＝當日事件不足，非失敗**（publish@3 log 明寫）。趨勢 14:00 批的新流程要等今日 14:20 才能驗。
- **央行「AI 鬧錢荒」題（自由現金流 −9869 億）評估＝今日 14:00 不改選**：
  - 查證：屬實。來源＝央行 2026-12-17 理監事會後報告；12 家（鴻海、緯創、和碩、華碩、仁寶、技嘉、英業達、廣達＋聯發科、創意、世芯-KY、智原）前三季自由現金流合計 −9,869 億（去年同期 −1,607 億），營收 +51%、營業利益 +54.7%、營業現金流 −6,760 億；自由時報、Yahoo、商傳媒、VOCO 等多家數字一致。**用字須準**：不是「首度轉負」而是「缺口擴大逾 6 倍」；央行同時說短期核心供應鏈優勢仍穩、瓶頸解除後可回正常。
  - 不改選理由：①14:00 趨勢題由 hermes 04:00 cron 已選定並分析（今日＝QwenLM/qwen-code，`01_raw` 04:02 已產，12:45 另有站台發佈 cron 用同一份），臨時換題會與站台文章不一致，且需 hermes O1/O2 另跑分析；②趨勢頻道是全球科技新趨勢，此題屬台股衝擊題，格式（受益／承壓個股）更適合晨報事件頻道；③題目已 9 天，時效價值遞減；④這題未曾做過（`out/` 內僅 12-19 有「央行升息」，另題）。
  - 建議：若要做，列為**晨報事件候選**（`news_pool` 注入或次日人工指定），個股面＝12 家，受益／承壓需另做事實查證（資金成本、墊款備料）；我未動晨報 O1 選題 prompt，是否注入待決定。

## P2（2026-12-26，task_988996bcf109）
- **① metrics 擴欄／FB 首則留言／IG AI 標籤驗證、② 央行題評估**：已完成，見上節「metrics 擴欄＋央行題評估＋P0 實發驗證」（origin `8f2f6028`）。
- **③ 點擊計數替代方案（不等 CF token）：已寫好並本機實測，尚未上線（上線＝改正式環境部署設定，待核准）**
  - 方案：Cloudflare Worker＋Durable Object(SQLite) 計數器，`video/click-counter/{worker.js,wrangler.jsonc}`。只數 `/etf-calendar/go/{yt,fb,ig,threads}/` 進站與 xlsx／csv 下載（bot 以 UA 分流另計）；fail-open（計數出錯照回靜態檔）；不存 IP／完整 UA；讀取走 `GET /_stats?t=<token>`，Worker 只存 token 的 sha256（`STATS_HASH`），token 本體在本機 `~/work/analytics/.click_token`（600，不入 repo）。`collect.py` 的 `clicks()` 每日拉 `/_stats` 寫 `clicks_long.csv`（Worker 未上線時印「未就緒」、不報錯）。
  - 實測（`wrangler dev --local`，assets＝repo 的 etf-calendar 副本）：`/etf-calendar/go/fb/` 兩次＋bot UA 一次、`go/yt/`、xlsx（`?utm_source=fb`）皆 200 且計數正確（bot 分流）；`/_stats` 無 token／錯 token → 403、正確 token → 回 JSON；一般頁面 `/`、`/etf-calendar/` 照常 200。
  - **為何沒直接上線**：靜態站現由 Cloudflare Workers Builds 從 GitHub 部署，儀表板上的建置／部署指令我看不到；要啟用須把 `wrangler.jsonc`＋`worker.js` 放到 repo 根目錄，且 hermes `build_static_site.py` 每日 03:00 會 `rmtree` 整個站台目錄（現只保留 docs／video／etf-calendar），須把這兩個檔加進保留清單。若部署設定不相容，最壞是建置失敗（線上舊版不受影響，但每日更新會停擺）。**啟用步驟**：①hermes 保留清單加 `wrangler.jsonc`、`worker.js`；②複製兩檔到 repo 根目錄並把 `assets.directory` 維持 `./`，補 `.assetsignore`（排除 `video/`、`docs/`、`worker.js`、`wrangler.jsonc`）；③push 後看 CF 建置結果，用 `curl` 驗 `/_stats` 與 go 路徑；④不通就 revert 該 commit。
- **④ Threads 半自動回覆草稿佇列**：`video/social-publish/threads_reply_queue.py`（佇列檔 `reply_queue/queue.jsonl`）。`fetch` 抓**自己貼文**下他人留言（Threads API `replies`，權限實測可讀，現 0 則）→ `draft` 保守規則擬稿（只對問連結／資料、短道謝擬稿；涉及買賣建議或無法歸類標 `needs_human` 不擬稿）→ 人工 `list/approve/edit/reject` → `send` **只送 approved**，且需 `THREADS_REPLY_CONFIRM=yes-send`，每日上限 10，送出文末固定加「（AI 協助草稿・人工核准）」。以合成留言測過：無核准→不送、未設確認變數→拒送、`--dry` 可預覽。**注意**：wiki 內的「人工核准規格」我看不到，此為依紅線自擬版本，需與 wiki 規格對照；尚未排進 timer（手動執行），也未做通知。
- **⑤ YT 長片試點**：規格見 `docs/LONGFORM-PILOT.md`；產線 `video/impact-radar-video/longvideo.py`（獨立於 Shorts、不被 timer 呼叫）。首支「谷歌 ADK 供應鏈 AI 平台深度拆解」（16:9 1920×1080、40 句旁白、BV2 男聲 TTS 約 5 分鐘合成、零 QC 旗標、總長 3:15）本機已產製，**未上傳**（長片首發需核准；上傳另耗 1,600 配額單位）。成品 `~/work/impact-radar-video/out/long-2026-12-26-adk/video_long.mp4`（ffprobe：1920×1080、195.6 s、視訊／音訊長度一致、25 MB；抽 12 張影格看過：子句斷行無跨詞斷開／落單字、受惠／承壓面板與章節大綱切換正常；渲染 804 s）。

## 影音版式改版（2026-12-26，task_7b9a410ea978）— 詳見 `docs/VISUAL-REDESIGN-20261226.md`
- **結果**：A 新聞大字卡／B 終端機／C 吉祥物三版試點（同素材 12-26 第 1 則，不發布）完成並抽幀對照現行版（`docs/visual-redesign-20261226/compare_cur_A_B_C.png`）。**A 勝出，已整合晨報產線**：`config.json` `layout_mode=redesign`、`layout_morning=RA`；`pipeline.pick_style` 回 `RA`、`make_video` 對 `RA/RB/RC` 走 `redesign.make`（失敗退回 01→HyperFrames→靜態）；30 風格輪替停用（程式與註冊表保留，移除 `layout_mode` 即恢復）。備份 `pipeline.py.bak-20261226-redesign`、`config.json.bak-20261226-redesign`、`narration.py.bak-20261226-code`。
- **證據**：自動檢查（headless Chrome 量 DOM）A/B/C 字幕 52px、每行 ≤14 字、主標 76px、數字 190/200/120px、安全區外 0；三版與整合成品皆 -16.0 LUFS／-1.5 dBTP（現行版 -24.1）；整合路徑實測（`out/pilot-int`）：`make_video(...,'RA')` → renderer=`redesign` 179s；模擬改版失敗 → 退回 opuscar 291s 成功產出。
- **未完成／風險**：①wiki 兩份筆記讀不到，規格僅依任務文字，安全區 x60–940／y250–1500 為通用假設；②響度 -16 與 12-21 定案 -24 不同，請確認；③新趨勢 14:00 版未整合（旁白結構不同，需專用版）；④沒有觀眾數據，只是幀圖與規格判讀；明早 05:30 是首次真實上線，要看 `logs/alerts.log` 有無「改版版式 RA 失敗」與 05:30 成品；⑤「清碼」只處理標題（`narration.has_code_noise`），旁白內文仍念上游亂碼代碼（如 12-26 第 2 則「A:6與D:3」），建議選題階段過濾；⑥模擬失敗測試曾寫入兩行 alert，已從 `logs/alerts.log` 刪除。

## 核准項目執行（2026-12-26，task_1ded2ec1ccd4）
- **③ 點擊計數 Worker 已正式上線（origin `1aac4304`）**：repo 根目錄 `wrangler.jsonc`＋`worker.js`＋`.assetsignore`；hermes `build_static_site.py` 保留清單加入這三個檔（備份 `.bak-20261226-worker`，否則每日 03:00 重建會洗掉）。部署約 1 分鐘生效（Cloudflare Workers Builds 自動建置成功，`/_stats` 由 404 變 403）。**實測**：`/_stats` 無 token／錯 token → 403、正確 token → 200 回 JSON；`go/fb/` 人類與 `facebookexternalhit` 分流計數（bot=0／1）、xlsx（`utm_source=test`）計數；首頁、`/etf-calendar/`、`/2026-12-26`、`/docs/STATUS.md` 皆 200；`collect.py` 讀回成功（需自訂 User-Agent，預設 Python-urllib 會被 Cloudflare 擋）寫 `clicks_long.csv`。**測試造成的計數**：landing/fb 人類 1＋bot 1、xlsx/test 1（分析時扣除）。
- **⑤ 首支長片已上傳公開**：https://youtu.be/qwJPQqYu404 （標題「谷歌 AI 供應鏈平台上線：廣達、緯創承壓？精誠、安碁受惠？深度拆解」，16:9、3:15）。API 回讀：privacyStatus=public、uploadStatus=uploaded、defaultAudioLanguage=zh-TW；說明含章節時間碼、完整報告連結（UTM）、ETF 導流連結（`/etf-calendar/go/yt/`）、AI 揭露、免責；`containsSyntheticMedia=true`（可寫不可讀）。oEmbed 200；上傳當下仍在處理（duration P0D），**處理完成後的公開頁渲染／縮圖未驗證**。腳本 `yt_upload_long.py`、marker `out/long-2026-12-26-adk/yt_long.json`。
- **其他**：0050 分割備註已查證並改正（元大投信公告 1 拆 4 受益權單位分割，2025-06-18 恢復交易）；ETF 頁每日更新 timer（`impact-radar-etf.timer` 06:20）；`metrics_long.csv` 同日覆寫＋歷史去重；`docs/MANUAL-STEPS.md`（IG／Threads／YT 簡介連結、FB 置頂等 API 做不到的手動步驟）；`docs/DAILY-OPTIMIZE.md`（P1/P2 未完成項待辦，逐日清）。
- **video-quality-fix 完成狀態**：①末行落單字＝完成（110 段歷史文字×3 版面 77→0；改版字幕孤字 0）；②英文詞截斷（Anthropi）＝完成（整詞比對）；③6 檔卡片理由貼底／字太小＝完成（≥5 檔隱藏理由；合成 6+6 檔 6 款實渲染驗證）；④標題跨行斷詞＝完成（jieba＋財經詞表；真實 3 檔實渲染；改版字幕以子句斷行）；⑤封面＝完成（完整結論句、自適應字級）；⑥標題截斷＝完成（hook 一律結論句）；⑦清碼＝**標題完成、旁白內文未**（上游亂碼代碼仍會被念）；⑧版式／響度＝晨報改 A 版型、-16 LUFS（見上節）。**仍未完成**：新趨勢仍走 30 款輪替，僅抽驗 6 款、無手機實機；`vendor/jieba` 不入 git（重建見 `VENDOR.md`）；事件列在舊風格仍只顯示關鍵字。

## 後續施工（2026-12-26，task_fe2558bee59a）
- **長片驗證**：https://youtu.be/qwJPQqYu404 processingStatus=succeeded、PT3M16S；公開頁渲染正常（標題、頻道「智慧應用情報站」、說明、標題下方「AI」揭露標籤）；播放器被資料中心 IP 的「確認不是機器人」擋住（同環境對既有 Short 亦同，非本片問題）。自動縮圖是影片中段內容幀；自訂縮圖 `thumbnails.set` 回 403（頻道未電話驗證）→ 手動項已更新 `docs/MANUAL-STEPS.md`，縮圖已備 `docs/longform-thumb-20261226.png`。
- **旁白清碼**：`narration.scrub_noise()`（備份 `narration.py.bak-20261226-code`）；regex 含「A:6」與「6 與 d3」型。12-26-e2 重建：旁白 9 行、標題、說明皆無殘碼，首句改為「更嚴格的審查…」不留無前文的「分級」；全部歷史事件（18 個）重建殘留 0。**已發布的 12-26-e2 影片未回修**（旁白已念出代碼）。
- **每日優化續清**：見 `docs/DAILY-OPTIMIZE.md`（xlsx 公式實算、Threads 回覆佇列 timer、Threads 追蹤數 0 的證據、posts.csv layout 欄、長片驗證）。

## 手機可讀性修正（2026-12-27，task_96be308ce5de）— 詳見 `docs/PHONE-READABILITY-20261227.md`
- **量測**（`phone_check.py`，headless Chrome 實量字級×手機寬/畫布寬；無實機）：晨報 A 版在 390px 寬有 6 項不足（字幕 18.8px、主標 27.4px、代碼／結論條 15.9px、頂部 13.7px、頁尾 11.6px），已放大（字幕 64px→23.1px、主標≥84px→30.3px、頁尾 40px→14.4px…）、字幕每行 ≤11 字、底板不透明 .92，修後 0 項不足；安全區外溢 0。順手修關鍵詞卡（整句關鍵詞 ≤6 字，不再截斷片段）、移除與字幕重疊的小字。已整合產線（`redesign.py` 為晨報 05:30 所用）；實渲染 `make_video(...,'RA')` 成功、-16.0 LUFS。
- **長片**：字幕 68–96px、側欄縮窄、頁尾 44px；橫式全螢幕（844px）全部達標，直式內嵌字幕 13.8px（差 0.2px，物理限制，建議橫放）。**重新渲染並上傳 v2：https://youtu.be/Pjjc5xWVjG4（public，API 回讀 public／uploaded／zh-TW）；v1 `qwJPQqYu404` 設為 private（可逆，未刪除）。** 縮圖放大字級；自訂縮圖仍待頻道電話驗證。
- **ETF 落地頁**：手機版修正日期折行、輸入框 25→46px 高、導覽 24→50px 高、歷史表預設 4 筆其餘收合（頁高 4473→3936px）；無橫向溢出。
- **未完成**：無實機驗證（只有計算字級＋縮圖目視）；門檻是我自訂；舊 30 風格（新趨勢仍在用）未做手機量測；v2 上傳後的處理完成與公開頁渲染待驗；原長片 v1 的 0 觀看紀錄隨 private 保留。
- **部署事故（已解）**：本輪推送（`110c61a5`）Cloudflare Workers Build 在 21 秒內失敗（check-run 無日誌；用拋棄式分支二分：同時加入 4 張大 PNG 證據圖（共 1.65MB）才會失敗，任一張或任兩張單獨都成功；原因未確認），線上站台停在上一版約 15 分鐘。改為壓縮成 JPG（共 0.48MB）後 `a48ae9ec` 建置成功並生效。**教訓：往 repo 推圖要小，推完要查 `gh api repos/<repo>/commits/<sha>/check-runs` 的 Workers Builds 結果，不能只看 push 成功。** 拋棄式分支 bisect-a…f 已刪除。

## 後續施工（2026-12-27，task_024cd48a6c2e）
- **新趨勢 RT 版式上線（config `layout_trend: "RT"`）**：詳見 `docs/PHONE-READABILITY-20261227.md`「新趨勢」。明日 14:00 首次真實上線；退路＝刪 `layout_trend`（回輪替）或 RT 失敗自動退 01。實渲染 12-26 資料：52.5s、-16.0 LUFS、安全區外 0。**事故**：驗證 import 時誤執行 `trend_video_daily.py --help`＝實際跑了 12-26 的發布步驟，所幸 YT／FB 全部命中 marker 全數跳過、未重複發布（log 可證）；已記為教訓：不要對產線腳本用 `--help` 試探。
- **12-26 14:00 趨勢批 P0 流程實證**：FB Reel 與動態貼文首則留言皆已發出（pipeline.log）；但該批鉤子是舊式「今日新趨勢：…」（`trend_title` 22 字上限抽不到），已放寬到 28 字。
- **長片 v2 API 回讀（Pjjc5xWVjG4）**：privacy=public、processingStatus=succeeded、PT3M16S、zh-TW、標題正確、說明含【AI 揭露】／不構成投資建議／ETF 導流連結／報告連結（UTM）／章節時間碼；縮圖為自動幀（maxres 142KB）；oEmbed 200。v1（qwJPQqYu404）仍為 private，API 回讀說明相同、觀看 1（變私人前）。
- **Workers Build 大 PNG 失敗（低成本重現）**：不可見建置日誌（`gh api` check-run 無輸出、CF 儀表板無權限），故**根因未確認**。二分結果：同一 commit 新增 ≥1.02MB 圖檔（1.02／1.19／1.20／1.55MB 四種組合）一律在 ~21 秒失敗；≤0.91MB（含 0.48MB JPG）成功。推測是單次部署的新增資產大小／上傳逾時門檻（Cloudflare 文件的單檔 25MiB、2 萬檔上限遠未到），**僅為推測**。對策：每個 commit 新增二進位資產 <0.9MB，分批推；推完查 check-runs。
- **其他完成**：選題階段丟棄亂碼事件、Threads 佇列 Telegram 通知、YT Analytics 可得性盤點、email 收集規格（均見 `docs/DAILY-OPTIMIZE.md` 與各 docs）。

## 每週長片（outlier 選題庫接進產線，2026-12-27）
- **定案**（使用者 2026-12-26）：把選題庫接進產線，每週一支長片，週日 19:00 公開。流程／防重複／告警見 `ARCHITECTURE.md` §3.9；佇列 `docs/longform_queue.json`。
- **第一支**：https://youtu.be/rb15c6Fbh_U 《月領 4 萬要存幾張 00878？配息縮水本金要多近一倍》。API 回讀：585 秒、private、`publishAt` 2026-12-27T11:00Z（台北 19:00）、processing succeeded、說明含 AI 揭露／章節／ETF 連結／免責；上傳時帶 `containsSyntheticMedia=true`，但 API 回讀不回傳此欄。**公開與否待 19:20 verify timer 確認**。
- **排程**：`impact-radar-weekly-longform.timer`（週六 17:00，下次 2027-01-02）、`…-verify.timer`（週日 10:00／19:20）。演練 `tests/test_longform.py` 通過。
- **12-27 補題（task_7e605b212f0b）**：可自動產製 11 支——試算 #18/#22/#28、解碼 #1/#6/#26（32 條事實皆在來源頁比對到）、新模板 #5/#20（二選一）、#9（四種放法）、#13（股息超車）、#16（月月配組合）。下週（2027-01-02 產製）依序取到 #1。
- **演練（未上傳）**：解碼 #6 完整配音＋渲染 537 秒、-16.0 LUFS；BV2 強制失敗→BlueMagpie 退路完成（3 句 349 秒，整支推估約 5 小時，仍在週六 17:00→週日 19:00 餘裕內）。
- **未完成／風險**：①解碼稿有重複、事實多為媒體整理，機器查核不保證無誤，建議公開前複看；②五個新模板只建過腳本（估 517–548 秒），未配音渲染；③三支舊試算題之外的其餘長片題仍缺模板；④自訂縮圖 403（待頻道電話驗證）。
- **下一步**：2026-12-27 19:20 後確認佇列 #2 轉 done；2027-01-02 上傳後複看 #1。

## 2026-12-27 晨報 FB／IG 發布失敗（task_bf752eaff866，已修已補發）
- **根因**：`fb_video.py`／`social_publish.py` 每次發布把**本機**的 `fb_video_publish.py`／`ig_reel_publish.py` scp 覆蓋到 hermes；12-26 加入口守門後，本機版從 `~/work/impact-radar-video/cli_guard.py` 載入，hermes 沒有該路徑 → 一 import 就失敗。IG 告警「token 缺權限」是誤報（任何 check 失敗都寫這句）。新趨勢的 `fb_trend_publish.py` 同一缺陷，已在 14:00 前一併修。
- **修法**：三支推送檔改讀同目錄 `cli_guard.py`（與 `video/hermes/` 鏡像同寫法），`social-publish/`、`trend-video-sched/` 各放一份；IG 告警改附實際輸出。備份 `*.bak-20261227-guardpath`、`.bak-20261227-igerr`。
- **補發**：`2026-12-27`、`-e2` 的 FB Reels／影音版動態／首則留言／IG 皆成功，回讀 reels 2、IG 2、各 marker 齊全；IG AI 標籤 True；晨報查核 PASS 19／WARN 3／FAIL 0。
- ~~未完成：`unified.py` 未套用~~：2026-12-27 09:50 已部署（見「每日分析修復」）。
- **教訓**：推到 hermes 的檔案以本機版為準，部署檢查的 DRIFT 就是這類覆蓋；改這三支要用 hermes 上實際入口驗證（`--help`／`check`），不能只在本機驗。

## 2026-12-27 hermes 主 LLM 404 根因（task_70dded3a7a2a）
- 根因：NVIDIA NIM 回 `Function not found for account`（nemotron-3-ultra）；URL／model 與 repo 一致，非設定漂移，**未修復**。08:45 單次探測：主 404、備援（DeepSeek-V4.1-Flash）200。12-24 13:00 起查到的紀錄全為失敗。
- 晨報 log 的「主模型 成功」在健康探針失敗時其實是備援（`unified.py` 標籤問題；已修並部署，見「每日分析修復」）。
- 下一步（待使用者）：登入 build.nvidia.com 查帳號模型使用權；換模型／provider 需核准。
- 細節：claude-a1 `~/work/reviews/llm404-20261227.md`。

## 2026-12-27 數據擴欄（task_07d8e47559ef）
- `posts.csv`／每日快照新增版式版本、旁白殘碼檢查、排程 vs 實際；週報 A 欄與診斷摘要同步（定義見 `TWO-COLUMN-CHECK.md`）。
- 實跑：`test_two_column.py` 29 項通過、`collect.py` 完整跑過、20 支中殘碼 1 支（12-26-e2 `A:6`）、可比對 25 則中延遲 6 則（皆今早補發）。
- 下一步：今晚 23:40 的 analytics service 自動產出 `reports/weekly-2026-12-27.md`（新欄位首次由排程產生，尚未驗證）。

## 2026-12-27 12-28 晨報人工事件注入（task_e5777554c456，使用者授權）
- 事件 `manual-20261228-us-imports-tw-cn`「美國向台灣買的金額超過中國，台股誰受惠？」，只在 2026-12-28 生效；查證限制全文寫入事件內文；受益／受害僅族群推論、無個股代號。
- 改動：hermes 新增 `manual_events.py`／`manual_events.json`，改 `event_selector.py`、`fallback_coordinator.py`、`deep_analyzer.py`（該則不做深度版）；本機 `narration.py`（含「族群推論」的報告保留原鉤子）。用法與還原：`video/hermes/event-selection/README.md`。
- 驗證：實機程式＋實機資料檔在暫存目錄選題兩次，皆排第一、輸出雜湊相同；12-29 不生效；分析（LLM 假函式）定稿原樣寫入、`validate --pre` 通過、建站可解析；旁白首句為指定鉤子。今日 GLM-4.5 原始檔 sha256 前 16 碼 `1f5ce14ce9a6dcba` 前後相同；12-27 晨報檔未動；未發布任何內容。
- 未驗證：12-28 03:00 真實排程、FB 主文實際版面、影片實際渲染。建站的個股表不收無代號列，族群項目不會出現在網頁表格（摘要與核心影響已含推論聲明）。
- 下一步：12-28 03:00 後看 `wrapper.log`、`04_final.txt` 第 I 則，05:30 影片、06:30 FB 主文。
- 暫存目錄（可刪）：hermes `~/gir_manual_check.33LhAB`、`~/gir_manual_live.JvAqDz`。

## 2026-12-27 每日分析修復（task_34570090ac17）
- **晨報探針標籤**：repo 的 `unified.py` 已修（備援不再印成「主模型」、探針失敗記 HTTP 代碼）；`python3 -I video/tools/test_unified_probe.py` 5 情境通過。**已部署 hermes**（2026-12-27 09:50，coordinator 執行 `hermes_deploy.py apply`：部署 1、失敗 0、再 check 全 SYNC；備份 `~/.hermes/deploy_backup/20261227-095002`）。回讀：實機檔含新標籤與 HTTP 代碼記錄、舊訊息 0 處、語法解析通過。真實排程 log 尚未出現（下次 03:00）。
- **experiments.jsonl**：12-26 23:40 排程有正常跑（新紀錄 0，當日各 key 先前手動執行已入庫），現 20 筆。修掉兩個推測值：`voice` 依日期猜、`hook_type` 缺值填 `question`；改 31 欄為 null，移除 12-27 晨報一筆後重跑 `collect.py` 重新入庫。備份 `~/work/analytics/*.bak-20261227-daily`。
- **數據擴欄**：`posts.csv` 加 `voice_engine`（只認 `voice_used.json`，缺＝`—`）、FB `first_comment` 缺值＝`—`；週報 A 欄加兩欄。版式與排程／實際欄位原已存在。

## 2026-12-27 NIM 替代主模型 A/B（task_64ecb0847782，使用者核准換模型、勝出才切）
- **未切換**：9 個真實事件上沒有候選勝過備援 DeepSeek-V4.1-Flash；hermes 設定與程式未改。
- 可用：nemotron-3.5-super-vl-120b（9/9，快但 2 則同股兩列）、qwen4-35b（9/9，非受益股列受益、夾簡體）、lightning／nano-omni／laguna（首輪淘汰）。
- nemotron 系列在現行參數下思考耗盡 token、正文 0 字；要用須加 `enable_thinking=false`。
- 風險不變：主模型 404，產線只剩 DeepSeek 一層。細節：claude-a1 `~/work/reviews/llm-ab-20261227.md`。

## 2026-12-27 第三層 LLM 備援（task_1fa36823dc6a，使用者核准）
- 完成並 push：主→DeepSeek→`nemotron-3.5-super-vl-120b`（關思考）；同事件受益／受害同股去重。`test_llm_tier3.py` 通過；hermes 暫存目錄演練與第三層單次真實請求通過。
- **已部署 hermes**（2026-12-27 13:52–13:53，使用者選定「加第三層備援，故障不停產」）：`hermes_deploy.py` init（基準 3c4377eb，23 檔）→ check 恰 3 檔 AHEAD → apply 部署 3、失敗 0（備份 `~/.hermes/deploy_backup/20261227-135233`）→ 再 check 全 SYNC。部署後正式檔 stub 演練通過，呼叫鏈為三層。
- 待驗證：真實晨報（12-28 03:00）。未驗證：DeepSeek 逾時重試是否超過排程時限；第三層與主模型同一 NIM 端點，NIM 整體故障時同時失效。
- 還原：`hermes_deploy.py rollback 20261227-135233`；只停第三層＝刪 hermes `~/.env` 的 `HERMES_LLM_FALLBACK2_*`。

## 2026-12-27 版式試點 B「看板」（task_324ab51b2b77，未發布、未接產線）
- 同素材 A/B（12-27 兩則）已渲染並抽幀對照；版面檢查 0 問題、失敗退 A 版實測有效。詳見 `VISUAL-BOARD-PILOT-20261227.md`。
- 待使用者決定：是否加長回顧表並挑一則實發比較。
- 發現 A 版三個小缺陷未修：字幕切公司名、「七十二點」截斷、片尾孤字。

## 2026-12-28 看板版上線與 A 版缺陷修復（task_dc2a7e313c5c）
- 已上線（claude-a1 產線檔，備份 `*.bak-20261227-board`）：12-28 第 1 則用 B（`redesign:RG`），其餘 A；B 失敗退 A。
- 修掉 `strip_codes` 吃掉金額／年份（影響聲音與字幕，12-28 題目會中）與三個版面缺陷。
- 驗證：定稿實配音＋A／B 實渲染、注入故障退 A、`produce()` 接線 4 情境、長片測試通過。
- **待看**：12-28 05:30 產製（`state/2026-12-28.video.json` 的 style 應為 `RG`、`logs/alerts.log`）、07:10 發布、08:10 查核；人工聽一次數字讀音。
- 2027-01-04 23:40 自動出 `reports/ab-board-2027-01-04.md`（B 僅 1 支，預期樣本不足）。
- 未做：`llm-wiki` 的 IG／Threads 流量方案（另一終端機來信，未派工）。細節見 `VISUAL-BOARD-PILOT-20261227.md`。

## 2026-12-28 IG／Threads 流量方案
- 已上線：Threads 提問文、IG 字卡版與新文案、回覆佇列限制、`is_question`／IG 分享回填；細節與回退見 `IG-THREADS-TRAFFIC.md`。
- 證據：dry-run、替身發布流程測試、字卡畫面抽看、`tests_cli_guard` 失敗 0、`test_two_column` OK；`ig_reel_publish.py` 已用 `hermes_deploy.py` 部署 hermes。
- 試驗 Reel：帳號粉絲數不合格（實測 HTTP 400），`ig_trial=false`。
- 待辦：07:10 首次真發布後讀 log；回覆仍人工核准送出。
