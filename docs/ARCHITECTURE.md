# impact-radar 架構說明（全球衝擊雷達）

> 本 repo 是**網站的建置輸出**（靜態頁，由 hermes 每日 build 後 push；`main` 推上來後由 Cloudflare Workers 靜態資產對外服務，部署觸發方式未驗證）。
> 產線程式不在本 repo：晨間分析產線在 hermes 主機，影音／社群發布在本機（claude-a1 使用者）。本文件是兩邊的共同說明。
> 本文件不含任何金鑰值，只寫存放位置。最後更新 2026-12-30；現況與待辦見 `STATUS.md`。

## 1. 全貌

```
hermes 主機（Tailscale 內網）           本機（claude-a1）
  hermes cron 排程 ──► 選題→分析→閘門→建站（06:30 發 FB 主文）          systemd --user timers
        │                     │                                  ├─ 05:30 產製最多 3 則／07:10,07:25,07:40 逐則發布 → YT / FB Reels+動態 / Threads / IG
        │ 建站 commit/push     └─ 04_final.txt、01_raw_*.txt ──► ├─ 14:00 新趨勢影片（同上四平台）
        ▼                                                         └─ 影片素材經 ssh/scp 唯讀取自 hermes
  GitHub mingeliu/impact-radar (main) ──► Cloudflare Workers ──► https://impact-radar.mingeliu.workers.dev
```

- 站台：`/`（晨報快訊）、`/YYYY-MM-DD`（單日）、`/deep/YYYY-MM-DD`（深度版 v2；沒有 `/deep/` 索引頁，導覽走 `/#deep`）、`/trend/`（新趨勢頁）、`/stock/`、`/tag/`、`sitemap.xml`。
- FB 粉專、IG、Threads、YouTube 皆由程式發布；Page／IG token 只放 hermes，FB/IG 呼叫都在 hermes 端執行。

## 2. 原有產線（hermes，2026-12 前即存在）

### 2.1 排程（hermes 內建 cron `~/.hermes/cron/jobs.json`，皆 no_agent 直接跑腳本；另有使用者 crontab）
| 時間(台北) | 工作 | 腳本 |
|---|---|---|
| 03:00 | 晨間快報（主產線） | `~/.hermes/scripts/run_06_global_impact_radar_lib.sh` |
| 04:00 | 新趨勢選題＋分析 | `new_trend_collector.sh`（→ `new_trend_collector.py`） |
| 05:30 | 影子管線（crontab，對照用） | `run_06_global_impact_radar_shadow.sh` |
| ~~08:00／11:00~~ | ~~FB 逐則發文~~（2026-12-21 停用：crontab 註解 `#停用20261221`；事件改由影音專屬貼文承擔） | `global_impact_radar_fb_publisher.py` |
| 12:45 | 新趨勢發佈 | `new_trend_publisher.sh` |
| 13:00 | 深度報告 | `deep_analyzer.sh` |
| 13:15 | 深度版 FB 發文 | `deep_analyzer_fb_publisher.sh` |
| 每 30 分 | 健康告警（重啟／整天無產出／kanban 錯誤 → Telegram） | `health_alert.py` |
程式本體在 `~/my_knowledge_vault/scripts/`（約 70 檔，含大量 `.bak`；該目錄**不是 git repo**）與 `~/my_knowledge_vault/global_impact_radar/library/analysis/harnesses/`。

### 2.2 03:00 晨報管線步驟（wrapper：`run_06_global_impact_radar_lib.sh`）
1. **新聞收集** `news-collection/fetch_all.py` → `news_top10.json` 等。
2. **事件挑選** `event-selection/event_selector.py`：台股相關度兩層關鍵字（STRONG 可單獨通過；WEAK 須同時命中事件訊號）、整字比對、嗜好類排除、前 5 天跨日去重、全池排序。**允許 0 則**：寫 `no_event_today`，不生成、不發文（約 38% 的日子為無事件日，依 11/20–12/18 離線模擬）。
3. **多層分析師** `analyst-o1/fallback_coordinator.py`（呼叫 LLM）→ 產 `04_final.txt`。
   - 人工事件注入（2026-12-27）：`manual_events.json` 當日生效條目排第一則，分析階段原樣採用定稿（不經 LLM），深度版略過；用法見 `video/hermes/event-selection/README.md`。
   - 新趨勢一次性注入（2026-12-30）：當日分析目錄放定稿 `01_raw_*`，見 `video/hermes/trend-injection/README.md`。
4. **股價注入** `stock-injection/inject_prices.py`（無匹配時用固定 60 檔權值股）。
5. **發文前品質閘門** `quality-validation/validate.py --pre`。
6. **建站＋FB 發文** `fb-publishing/publish_fb.py`；7. **事後驗收**（只記錄）。
- 內容守門（`report_guards.py`）：標題數字須與來源一致、無來源數字子句移除、標題中英比例與翻譯殘留判定（改寫來源為摘要首句，不呼叫 LLM）、斷句／懸空尾字檢查（軟性，只警告）。

### 2.3 Fallback 與 marker（防重複／降級）
- **主文 marker**：`global_impact_radar/<日期>/fb_posted_main.txt`；已存在就整條跳過，不重生成、不重發。
- **生成重試**：Step 3/4 驗收未過最多再重試 2 次（只重做生成，不重跑發文與建站）；僅「標題已翻譯」一項未過時不重試、直接發。重試後仍未過 → Telegram 告警，交由 `publish_fb.py` 判斷：硬性失敗不發，軟性問題去重後發最佳版一次。
- **無事件日**：wrapper 寫 heartbeat（skipped）、Telegram 資訊通知、exit 0；08:00／11:00 publisher 見無 `04_final` 印 `[SKIP]` 不發。
- **新趨勢**：12:45 發佈器若上游分析檔被截斷或過短（<門檻）就拒發；FB 新趨勢現為「網頁上線後發摘要＋連結」，任何失敗退回舊留言流程。
- **深度版 v2**：例外或結構檢查失敗 → `build_deep_html_legacy`；trend 頁建置例外 → 只略過 trend 頁。
- **新趨勢 raw fallback**：分析檔含「O2 無回應／由系統直接撰寫」或 <3000 bytes → 影音產線不出片（見 §3.4）。

> 模型政策：本專案不限制中國大陸產品／模型（使用者明示例外），配音口音除外。

## 3. 後來新增（2026-12）

### 3.1 影音產線（本機 `~/work/impact-radar-video/`）
- `impact-radar-video.timer` 每日 05:30（Asia/Taipei）→ `pipeline.py --no-publish`（只產製最多 3 則；07:10／07:25／07:40 `impact-radar-video-publish-{1,2,3}.timer` → `pipeline.py --publish-only --event N` 發布）：唯讀 ssh 取當日 `04_final` → 旁白稿 → **BlueMagpie TTS（A 版固定音色）** → 渲染 → 驗證 → 發布。無事件日跳過。
- **BlueMagpie A 版**（2026-12-20 使用者核准）：固定 voice 向量＋rate 1.0＋響度正規化＋去股票代碼；由 `synth_fixed.py` 在 systemd scope 內執行（MemoryMax≈6.5G，約 5GB RAM；RTF≈20+，50–80 秒片需約 14 分鐘）。失敗退回舊配音並寫 alert。
- **配音引擎切換（2026-12-24）**：`voice_engine.json`＋`voice_engine.py` 決定引擎；2026-12-25 起預設 **BertVITS2pp 男聲克隆**（`synth_bv2.py`，MIT 權重、length_scale 0.67、−24 LUFS、`tts_qc` 異常重合成），失敗自動退回上一條的 BlueMagpie；回滾改 json。詳見 `docs/STATUS.md`「換男聲」。
- **一稿四包裝與數據迴圈（2026-12-26）**：旁白首句＝受益／承壓結論句（`narration.impact_hook`）；`social-publish/platform_copy.py` 依平台產 YT 搜尋短標題／IG 轉傳／Threads 提問／FB 長說明＋首則留言（連結放留言，含 UTM）；IG `is_ai_generated` 標籤；`analytics/collect.py`（每日 23:40）＋`experiments.jsonl`＋`weekly_review.py` 構成數據與實驗迴圈。詳見 `docs/STATUS.md`「全自動營運 P0」。
- **opuscar 版型**（`opusvideo.py/css/js`，授權見 `CREDITS-opuscar.md`）→ 以 HyperFrames（Chrome headless）渲染；失敗順序退回 HyperFrames 動態版 → 靜態版，確保當日有片。1080x1920。
- 發布步驟各自獨立、失敗只寫 `logs/alerts.log`：YouTube（`yt_upload.py`，OAuth，`state/DATE.yt.json` marker）→ FB Reels → 粉專「🎬【影音版】」動態貼文連 YT（2026-12-21 曾停用、同日使用者改定案保留：Reels 在一般動態看不到；`FEED_POST_ENABLED=True`，與 06:30 主文標題／內文分版）（`fb_video.py` 把影片送 hermes staging，由 hermes 的 `fb_video_publish.py` 發；marker `fb_reel_posted.txt`／`fb_feed_posted.txt`）→ Threads／IG（§3.6）。
- 設定 `config.json`：`fb_mode`、`yt_privacy`、`opus_enabled`、`social_mode`（off/dry/publish）。

### 3.2 Trends：選題來源與閘門（hermes `new_trend_collector.py`，2026-12-20 改）
- 來源池：HN（存分數）＋台灣來源（`tw_trend_sources.py`：TechNews、iThome、Google News 6 組台灣查詢）。
- 選題由隨機改為**排序**；`trend_gate.py` 規則式評分 `total = 0.35·台灣相關 + 0.35·鉤子 + 0.30·熱度`，**影子模式**（只記錄 `~/.hermes/gate_log/DATE.jsonl`，不擋發布；通過線 total≥50 且 hook≥30）。
- 開關：`~/.hermes/gate_pick_off`、`gate_off`、`tw_sources_off` 檔，或環境變數 `GATE_PICK=0`／`GATE=0`／`TW_SRC=0`。
- **近 7 天同題去重（2026-12-30）**：排序前先剔除前 7 天已上線的題目（同 GitHub repo、同網址或同標題；不做語意比對），由下一候選補位；沒有候選就不產稿、不重發。歷史讀 `new_trend_analysis/<日期>/01_raw_*.txt`（發佈器與影片各自會選的檔；fallback／不足 3000 bytes 不算）。人工注入檔與 `--analyze-only`／`--kb` 指定題不受限。測試 `python3 -I video/tools/test_trend_dedup.py`。
- **cron 執行的是 `~/.hermes/scripts/new_trend_collector.py`（repo `hermes-scripts/`）**，經 `new_trend_collector.sh` 呼叫。`my_knowledge_vault/scripts/` 同名檔（repo `vault-scripts/`）沒有任何排程使用（缺 `llm_guard` 備援），不要改它。2026-12-30 前本節寫反，去重與閘門因此從未在正式排程生效。
- 目前狀態（2026-12-30）：去重、**排序選題、台灣來源**皆啟用；閘門分數門檻仍是影子模式（只記錄、不擋）。停用：`touch ~/.hermes/gate_pick_off`（回隨機）、`tw_sources_off`（停台灣來源）。
- 兩支 `.sh` wrapper（collector、publisher）會轉傳參數；乾跑用 `python3 ~/.hermes/scripts/new_trend_collector.py --dry-run`。

### 3.3 深度版 v2 與新趨勢頁
- `deep_layout.py`（30 秒重點／傳導路徑／個股卡片／展開全文）、`trend_page.py`（`/trend/`、`/trend/DATE`，導覽列加「新趨勢」）；`build_static_site.py` 產出。
- 新 prompt 的結構化輸出需待真 LLM 首次驗證（見 STATUS）。
- **影響時序解析（`parse_timeline`，2026-12-31）**：每段內文取到下一個「短／中／長（…）：」或換行為止；不可用排除字元切（舊法遇「中國」「短期」「成長」即截斷）。測試 `python3 -B video/tools/test_site_parse.py`。

### 3.4 新趨勢影音（本機 `~/work/trend-video-sched/`）
- `trend-video.timer` 每日 14:00 → `trend_video_daily.py`（需 `ENABLED` 檔；flock 防併發）。
- 流程：取當日 `01_raw_*.txt` → 內容檢查 → 影子門檻 → 規則式旁白（`trendnarr.py`，不用 LLM，≤約 350 字，過長時 post-TTS `fit_len` 捨第二句，≤87 秒以符合 FB Reels 90 秒）→ A 版 TTS → opuscar 版型＋**新趨勢配色**（深藍／青，標頭牌在左，與晨報黑金區別；章節不報幕，見 §3.15）→ 發布。
- KEY=`DATE-trend`：state／out／hermes staging／遠端腳本（`fb_trend_publish.py`）皆與晨報分開，避免 marker 衝突。

### 3.5 四平台發布
YouTube Shorts、FB Reels＋粉專動態、Threads、IG Reels。晨報與新趨勢各發一次。各平台獨立 marker（見 §6），單平台失敗不影響其他平台與其他產線。

### 3.6 Threads／IG 與公開網址（本機 `~/work/social-publish/`）
- `social_publish.py BASE KEY`：Threads（Graph threads API：container → FINISHED → publish）＋IG Reels（在 hermes 由 `ig_reel_publish.py` 以粉專 token 發）。真發需 `social_mode=publish` ＋ `--publish` ＋ env `SOCIAL_CONFIRM`（產線代帶）。
- **影片公開網址**：Threads／IG 都需公開 `video_url`。影片（與 IG 封面 jpg）推到本 repo 的**孤兒分支 `media`**（單一 commit、強制覆蓋、發完以 README 佔位 commit 清空），網址 `https://raw.githubusercontent.com/mingeliu/impact-radar/media/KEY.mp4`。已實測 Threads、IG 皆可抓（Content-Type 為 octet-stream 亦被接受）。FB 影片 CDN 網址 Threads 不收，故不採用。
- 防重複：Threads `state/KEY.threads.json`（已建未發為 `.pending.json`，重跑沿用同 container）；IG hermes `staging/KEY/ig_reel_posted.txt`＋`ig_container.txt`、本機 `state/KEY.ig.json`。
- 所有 FB／IG 呼叫（三支 hermes 端發布腳本）已加 `appsecret_proof`；hermes 其他舊腳本未加（App 未強制）。

### 3.7 三平台文案分版（`platform_copy.py`，規則式）
- YouTube：搜尋詞前置標題（≤100，結尾 `#Shorts`）＋關鍵字首句描述＋tags。
- IG Reels：前 125 字內放【台股／新趨勢】＋關鍵字；5–8 hashtag；封面字兩行並自動產 1080x1920 封面圖。
- Threads：短文案＋1–2 hashtag＋提問結尾。FB 維持原文案。

### 3.8 視覺風格輪替（2026-12-23～24 第 1～6 批，30 種滿池；程式預設關閉，本機 config 已啟用）
- 30 種清單：01 Broadcast News、02 財經終端機、03 報紙頭版、04 極簡白、05 雷達掃描、06 霓虹夜、07 雜誌封面、08 筆記本、09 紅黑警報、10 粉彩卡片、11 工程藍圖、12 黑金、13 夜市招牌、14 漫畫分鏡、15 等高線地圖、16 像素電玩、17 水墨、18 機場看板、19 K線盤面、20 衛星雲圖、21 復古電視、22 便利貼牆、23 工業銘牌、24 櫻花粉、25 深海聲納、26 交通號誌、27 郵票明信片、28 包浩斯、29 森林、30 星圖。
- `style_registry.py`：id、名稱、批次、`enabled`。輪替規則：enabled 的 id 依序排列（含 01），以錨點 `ANCHOR_DAY=2026-12-24`／`ANCHOR_ID=19` 起每天往下一個，到 30 接 01；滿池 30 天一輪。同一天晨報三則與新趨勢同風格。
- 01 Broadcast News 即原本的 `opusvideo` 版型（不經主題層），也是退路與關閉輪替時的預設。
- **淘汰方式**：(1) 看數據：`state/KEY.video.json` 的 `style`＝實際用的風格，同 KEY 的 `state/KEY.yt.json` 的 `id` 對 `yt_stats.py` 輸出的觀看數（需 YouTube `youtube.readonly` 授權）。每種風格 30 天只輪到一天（最多 4 支），樣本少、受當天題材影響，建議累積 2～3 輪再判斷。(2) 停用：在 `ENABLED` 排除該 id，**同時把 `ANCHOR_DAY`／`ANCHOR_ID` 改成下一個製作日與原本該輪到的風格**（否則整串日期會位移；錨點 id 本身被停用而未改錨點時，挑選會出錯並整天退回 01）。(3) 跑 `tests/test_styles.py`（池大小與映射的期望值要跟著改）。
- 開關在 `~/work/impact-radar-video/config.json`（晨報與新趨勢共用）：`"style_rotation": true` 啟用輪替；`"style_fixed": "07"` 指定單一風格（優先）；兩者皆無＝01。
- `style_themes.py`：沿用 `opusvideo` 排版引擎（資訊結構、斷行縮字不變），後製換配色、單一標頭、背景、卡片樣式，並把進場動畫排成一次一個；`opusvideo.*` 本身未改。
- 退路：晨報 風格 → 01 opuscar → HyperFrames → 靜態版；新趨勢 風格 → 01（新趨勢原本就沒有 HyperFrames／靜態退路）。風格渲染逾時上限同 opuscar（900 s），最壞情況每則多耗一次逾時。
- marker（`state/KEY.video.json`）：`renderer`（theme／opuscar／hyperframes／static）、`style`（實際用的 id；hyperframes／static 為 null）、`style_selected`（當日應用的 id）。
- 測試（不發布）：`tests/test_styles.py`、`tests/test_style_marker.py`、`style_pilot.py`（試點渲染）、`style_variant.py`＋`style_check.js`（版面壓力檢查）、`style_fallback_test.py`、`style_trend_pilot.py`。
- 還原：`config.json` 移除 `style_rotation`／`style_fixed`（即回 01）；程式還原用各檔 `*.bak-20261223-style`；只退第 6 批用 `style_themes.py`／`style_registry.py`／`style_pilot.py`／`tests/test_styles.py` 的 `.bak-20261224-batch6`；只退第 5 批用 `style_themes.py`／`style_registry.py`／`style_fallback_test.py`／`tests/test_styles.py` 的 `.bak-20261223-batch5`；只退第 4、5 批用 `style_themes.py`／`style_registry.py`／`style_fallback_test.py`／`tests/test_styles.py` 的 `.bak-20261223-batch4`；只退第 3、4 批用同四檔的 `.bak-20261223-batch3`；只退第 2、3 批用 `style_themes.py`／`style_registry.py`／`style_fallback_test.py`／`tests/test_styles.py` 的 `.bak-20261223-batch2`。

### 3.9 每週長片（outlier 選題庫，2026-12-26 起）
- **節奏**：`impact-radar-weekly-longform.timer` 週六 17:00 → `longform_weekly.py run`：取題→腳本→配音→渲染→上傳（private＋`publishAt` 週日 19:00 自動公開）→API 回讀。`impact-radar-weekly-longform-verify.timer` 週日 10:00（缺片告警）、19:20（確認公開、標 done）。與 05:30 晨報、14:00 新趨勢錯開。
- **佇列**：`docs/longform_queue.json`（30 題，來源 `outlier-topics-30.md`）。狀態 pending→uploaded（已排程、回讀通過）→done（已公開）；模式三名單型 `lane=shorts` 不進長片。模式一／四交替，其次二、五；只取有模板或已附查證事實者。可產製 pending <4 即告警。runner 會自行 commit＋push 佇列檔。
- **腳本**（佇列 `generator`）：`calc_etf`＝`longform_calc.py`（月領 X 存幾張）；`combo`／`budget`／`versus`／`crossover`＝`longform_more.py`（月月配組合、一筆錢四種放法、二選一、股息超車年限）。數字全由程式算；配息三方核對 data.json／xlsx／csv＋證交所 TWT49U，股價 STOCK_DAY；不符即不上片。
- **解碼型** `decode`＝`longform_decode.py`：佇列 `facts=[{text,source_url,check[],card[]}]` ≥6 條且來源頁面含全部 check 字串才產稿。LLM 用 hermes 上 `~/.env` 的端點（主模型→備援）分段呼叫；守門丟棄：事實以外的數字、中文寫法數字、事實外的上市櫃／常見外商公司名、簡體字、近似重複句、事實沒寫的絕對化用語；之後再由第二次 LLM 呼叫逐句查核（刪除超出事實的斷言；呼叫失敗即不出片）。機器查核不保證無誤，上傳後到公開前（約 26 小時）可人工複看。事實多來自媒體整理，片中與說明欄照此表述。
- **失敗改題**：某題查證或產製失敗（重試後）→ 告警並改取下一題，避免缺片。
- **渲染／聲音**：`longform_render.py`（16:9、A 版式色系、沿用 `longvideo.sub_html`／`render`）；BV2 男聲 A 韻律，失敗退 BlueMagpie（`pipeline.synth_fixed`）；-14 LUFS（`redesign.loud`）；成片須 480–720 秒。
- **記憶體護欄**（2027-01-02）：起跑前按階段等可用記憶體（`NEED_GB`：配音 4.5GB、渲染 3.0GB；最多等 60 分鐘）；產腳本在 hermes 呼叫 LLM，不等。不足屬主機問題（`MemoryShort`）：不重試、**不換題**，告警後題目留在本場次，手動重跑沿用工作目錄。本機 11.6GB、常駐 `llama-server` 等占用後平時可用約 6.4GB。
- **防重複**：佇列同場次已 uploaded/done 即跳過；`out/long-weekly-<日期>/yt.json` marker；上傳前比對頻道近 50 支同標題。
- **失敗**：產製／上傳／回讀各重試一次 → Telegram（經 hermes `fb_token_tool.tg`，同 cred_watch）＋`logs/alerts.log`；紀錄 `logs/longform.log`。手動重跑：`python3 -I ~/work/impact-radar-video/longform_weekly.py run`。
- **演練**：`python3 -I tests/test_longform.py`。停用：`systemctl --user disable --now impact-radar-weekly-longform{,-verify}.timer`。

### 3.10 結尾追蹤理由句與標題公式（2026-12-30）
- `impact-radar-video/follow_hook.py`（規則式、不呼叫 LLM）：依事件標題＋鉤子分類，晨報「下一則{類別}消息牽動誰，追蹤我開盤前先看。」，新趨勢「追蹤我，下一個{類別}新趨勢，下午幫你拆。」；分不出類別用通用句。
- 併在最後一句聲明之後（句數與版式角色不變）；`meta.json` 記 `follow`／`follow_variant`，各平台文案讀同一欄。版式 A（RA）與新趨勢 RT 版多一張追蹤大字卡並停到片尾格；其他退回版式只有字幕。
- 只寫產線做得到的事，不寫「明天對答案」「下一支拆某族群」等承諾。
- YT 標題（`platform_copy.formula_title`）：衝突（FB 鉤子首句）｜主鉤子｜檔數。主鉤子必留，60 字放不下就不加；原稿含「傳／擬／預估」而衝突句沒帶到時補「（未定案）」；族群推論只寫「可能受惠」不寫檔數。新趨勢稿沒有台股名單，只加「4個面向拆解」，不硬套台股。
- 任何錯誤沿用原結尾／原標題，不擋發布。成效：`analytics/follow_review.py`。

### 3.11 字幕顯示、節奏與上架後檢視（2026-12-30）
- **字幕層**（`subtext.py`）：畫面字幕與常駐結論條不帶標點（子句改留空隔）；旁白稿、TTS 輸入、標題與各平台文案不變。小數、千分位、百分號、詞內連字號保留。
- **不拆詞**：jieba 詞典是簡體，斷詞前逐字繁轉簡（只用來找切點）；數字＋單位、日期、英文詞組、名單名稱整個保留。
- **節奏 v2**：一段一行字幕、切點貼齊配音的實際停頓；停頓依內容分級（見下一條），停頓期間字幕與字卡留著；含數字的段落自成一張卡；名單卡整句只進場一次。
- **停頓分級**（2027-01-01，`subtext.gaps`／`stretch`；參數在 `config.json` `pause`，單位秒、上限 1.5；新趨勢也讀晨報這份）：
  - 句後（取符合項最大值）：一般 `normal` 0.2；鉤子後、名單／章節／時序段前 `section` 0.45；含數字 `number` 0.55；兩個以上數據（日期、年份不算）`dense` 0.8；數據密集句前 `before_dense` 0.45；轉折句前 `turn` 0.5；結論句前 `conclusion` 0.7。
  - 句內：只在標點對應的**既有靜音**中間補到目標長度：數據密集句的數字後 `clause_number` 0.35；轉折前、問句後 `clause_turn` 0.45；結論／聲明前 `clause_conclusion` 0.6。一般逗號不補；找不到靜音就不補。配音 wav 不改、不重合成。
  - 關閉：`"pause": false`（回到 0.45／0.55／0.2、句內不補）。適用晨報 A／看板版與新趨勢 RT；v1 與舊退路版型不變。守門 `video/tools/test_pause.py`。
- **退路**：v2 建置／渲染／驗證任一步失敗 → 同版型退 v1（v1 也無標點）→ 再失敗走原本的版型退路。關閉：`config.json` 設 `"rhythm": "v1"`。
- **上架後檢視**：`post_check.py`，SOP 見 `POST-PUBLISH-CHECK.md`。
- **揭露行位置**（2026-12-30）：直式三版型（晨報 A/B、看板、新趨勢 RT）共用 `redesign.FOOT`（top 1600、38px，約 y1600–1655），刻意低於內容安全區底線 y1500；各平台 App 實際遮擋高度未實測。行為測試 `video/tools/test_foot_pos.py`。長片（16:9）與舊退路版式原本就在底部，未改。

### 3.12 完播率設計（2026-12-31）
- 模組 `impact-radar-video/retention.py`（規則式、不呼叫 LLM，晨報與新趨勢共用）；`config.json` 設 `"retention": false` 整組退回原旁白與原節奏。配音聲音未改。
- **開頭先給結果**：晨報 A 版鉤子含數字時，第 0 格用超大數字取代「N 檔受惠／承壓」框；新趨勢首句不先唸「新趨勢：」，問句式題目（「…嗎：結果」）只唸結果。
- **中段問句、結尾結論**（2027-01-01 改，不報幕）：晨報把自然問句（`retention.ASKS`）併在最後一句摘要尾端，結論＝報告的中期時序句（沒有就取最後一條），從時序段移到聲明句前直接講。新趨勢的中段問句是第二、三章的開章問句（見 §3.15）。順序：結論 → 聲明 → 追蹤句。
- **節拍**：主舞台（字幕以外）同一畫面最久 2.8 秒（`STEP`）就要變化：字卡反色放大＋進度點、名單逐列點亮、鉤子數字回彈；字卡整支不重複，挑不出新詞就沿用上一張加節拍，單獨的年份不當重點數字。套用 A 版（RA）、看板版、新趨勢 RT；退路版型（opuscar／HyperFrames／靜態）不套。
- **一支只講一件事**：摘要第一句之後，開頭講別家公司（不在首句與受益受害名單）的句子剔除；摘要上限 4 句、180 字，首句一定保留。晨報生成 prompt（`global_impact_radar_unified.py`）與新趨勢分析 prompt（`new_trend_collector.py`）同步要求「結果先講、只講一件事」。
- 版面配套（同日）：4 檔以上名單收緊行距；A 版結論條超過 3 行時併行縮為 40px（原本會蓋到主舞台標題）；數字＋單位的字卡不分行；核心影響裡的連續空格視為逗號。
- 行為測試 `python3 video/tools/test_retention.py`。

### 3.13 未證實提議守門、大字卡清字、點擊口徑（2026-12-31）
- **未證實守門**（`report_guards.mark_unverified`，`fallback_coordinator` 逐事件呼叫；人工定稿不動）：來源區塊含「提議／呼籲／傳出／研議／考慮／擬」而生成稿沒帶不確定詞時，標題與 FB 鉤子加【未證實提議】【未證實傳聞】【尚未定案】，摘要與核心影響加句首說明；「中國擬」類改「中國有人提議」。帶標記的事件，影片不用「受惠／承壓」結論鉤子。限制：只看得到上游 RSS 標題與摘要，來源沒寫不確定詞就抓不到；深度版 LLM 內文、新趨勢不套。測試 `video/tools/test_unverified_guard.py`。
- `fallback_coordinator.py` 不在 `hermes_deploy.py` 清單，要手動部署（把 `HERMES_USER` 換回、先備份、`py_compile`）。
- **大字卡**：`redesign.wrap_head`／`kwbig` 與新趨勢鉤子卡一律用字幕同一套清標點；`subtext.TERMS` 是斷詞器不認得的台股用詞（切開過的再加）。`post_check` 新增「大字卡標點」（WARN），`posts.csv` 新增 `post_check_items`、`post_check_at`，`experiments.jsonl` 新增 `post_check`。測試 `video/tools/test_bigcard.py`。
- **點擊口徑**：`clicks_long.bot=0` 只代表 UA 沒被認出是機器人，**不等於真人**。`flag=疑自動抓取`＝IG 通路帶題材（說明欄網址點不了）或同日同事件同通路 ≥3 則題材次數完全相同（推論，沒有 UA／時間可證實）；B 欄「ETF 真下載」排除有 flag 的列。沒被標記的列也不能當成已確認真人。測試 `video/analytics/test_click_flags.py`。

### 3.14 標題／說明的個股守門（2027-01-01）
- 只有「名稱後直接帶 4 碼代號」的受益／受害行才算個股（與網頁個股表同一標準）。`narration.listed`／`real` 過濾後才寫進 `meta.description` 與前 3 秒鉤子；某一側沒有個股就整行不寫。
- `platform_copy` 依說明欄有無個股決定用詞：兩側皆無 → 標題尾「台股焦點」，不寫檔數、不寫受益股／受害股。
- 2026-01-02 起同一標準套到旁白與畫面（含回顧卡）：名單句只列個股，沒有個股的那一側不唸、不出章節籤與名單卡、不在回顧表；兩側皆無時看板版回顧卡改放事件標題。族群推論的「供應鏈／風險」這類名稱一樣不上。
- 守門 `narration.check_stocks`（`pipeline.py` 產出前、`make_hf`、`redesign`／`redesign_board` 渲染前）：名單混入泛稱就丟例外、該渲染器不出片。
- IG 3 秒字卡：有個股寫「N 檔受惠／承壓」；沒有個股的晨報只蓋結論句。marker `package`＝`card3s` 或 `none`（不留空白）。
- 測試 `video/tools/test_stock_gate.py`。

### 3.15 敘事不報幕與禁用字眼守門（2027-01-01）
- 章節結構只留在程式內部（新趨勢 `roles['chapters']`／`roles['leads']`、晨報版面角色），旁白、字幕、大字卡、標題、說明一律不講「第N維度」「N 個維度／面向拆解」「先留一個問題」「答案（最後）揭曉」。
- 新趨勢轉折（`trendnarr.lead`）：章名本身是問句就直接問（「沒有改什麼？」）；泛用章名換口語問句（「實際會用在哪裡？」「那問題出在哪裡？」）；第一章不加、第四章不問，未來類章名加「再往後，」直接講。開章問句在畫面上是大字卡；章節條、「4 個維度」大數字、維度進度點文字已移除（舊 01 退路版型只留章名與羅馬數字）。
- 守門 `impact-radar-video/frame_words.py`：產出前掃旁白＋標題＋說明（`pipeline.py`、`trend_video_daily.py`），渲染前再掃畫面文字（`redesign.render`、`make_hf`、`trendvideo.build`）。命中就丟例外、告警、該支不出片。只抓框架句式，新聞內文的「競爭維度」「財報揭曉」不擋。
- 網站與 FB（2027-01-01 起同一套）：`trend_page.py` 不上範本章名與羅馬數字，全文一張卡，段間用口語問句（作者自訂章名照用）；重點清單、FB 摘要、舊留言流程都不帶維度名。
  - 2027-01-01 起的原稿先剔除命中句（與影片同做法）；更早的舊文只換版面、內文不動。
  - 剔除後仍命中（如主題本身）：建站不出該頁；`new_trend_publisher.gate` 整篇不發並發 Telegram。
  - 分析稿仍分 `[I]`～`[IV]`（解析用，不上版面）；`new_trend_collector.py` prompt 要求內文不提框架字眼。
  - hermes `my_knowledge_vault/scripts/` 需有 `frame_words.py`（鏡像 `video/hermes/vault-scripts/`，本體 `impact-radar-video/`，兩份要一起改）與 `trend_page.py`（本體 `trend-video-sched/`，不在 `hermes_deploy.py` 清單，手動部署；claude-a1 `~/work/trend-video-sched/` 同步）。先放 `frame_words.py` 再換 `trend_page.py`，順序反了建站會清掉 `/trend/`。
- 行為測試 `video/tools/test_retention.py`、`test_flow_web.py`。

## 4. 完整每日時間表（台北時間）
| 時間 | 位置 | 事件 |
|---|---|---|
| 03:00 | hermes | 晨間快報主產線（選題→分析→閘門→股價→建站；**不發 FB 主文**（`publish_fb.py --defer-post`，建站網址存 `fb_main_deferred.json`）；約 5–15 分） |
| 05:30 | 本機 | 晨報影片只產製（`pipeline.py --no-publish`）：04_final 事件依 hermes 同規則去重後最多取 3 則，逐則 TTS＋渲染（每則約 20 分，共約 1 小時）。KEY：第 1 則 `DATE`、第 2／3 則 `DATE-e2`／`DATE-e3`；第 n 則事件文字改標成 `I.` 存入 `out/KEY/04_final.txt`，下游程式不用改；單則失敗只 alert，不擋其他則 |
| 06:30 | hermes | FB 主文（crontab `publish_fb.py`；沿用 03:00 網址、marker `fb_posted_main.txt` 防重複） |
| 07:10／07:25／07:40 | 本機 | 第 1／2／3 則影音各自發布（`pipeline.py --publish-only --event N`，template `impact-radar-video-publish@N.service`）→ YT → FB Reels → 影音版動態貼文（連 YT）→ Threads → IG；marker 以 KEY 區分，互不影響 |
| 04:00 | hermes | 新趨勢選題（去重後依評分排序，含台灣來源）＋分析 |
| 05:30 | hermes | 影子管線（對照） |
| 12:45 | hermes | 新趨勢發佈（網頁上線→FB 摘要＋連結） |
| 13:00 | hermes | 深度報告（v2） |
| 13:15 | hermes | 深度版 FB 發文 |
| 14:00 | 本機 | 新趨勢影片（約 14:20 完成）→ YT → FB → Threads → IG |
| 每 30 分 | hermes | health_alert（重啟、當日無產出〔無事件日除外〕、kanban、**cron 失敗或逾時 1 小時未跑**） |
| 02:30／02:45 | hermes／本機 | FB token 檢查／憑證監看 |
| 03:20、06:15、07:00、12:55、13:08、14:30 | 本機 | 連結守門 `impact-radar-linkcheck` |
| 06:20 | 本機 | ETF 行事曆更新 `impact-radar-etf` |
| 08:10／15:05 | 本機 | 產線查核 `impact-radar-verify@{morning,trend}`；結束後 `collect.py --posts-only` 寫 `posts.csv`、`threads_posts.csv`、`clicks_long.csv` 並同步 llm-wiki |
| 08:15 | 本機 | Threads 回覆草稿 `impact-radar-threads-queue`（不自動送出） |
| 09:20 | 本機 | hermes 鏡像漂移檢查 `impact-radar-hermes-sync` |
| 每小時 :40／:50 | 本機 | 目錄守門／Threads 提問文判定 |
| 23:40 | 本機 | 收數 `impact-radar-analytics`（週日另出週報）→ 同步 llm-wiki |
| 週六 17:00；週日 10:00、19:20 | 本機 | 週長片產製；驗證 |
2026-12-21 起 08:00／11:00 文字貼文停用，FB 每日＝06:30 主文一則＋每則影音專屬動態貼文（最多 3）。

## 5. 帳號與憑證位置（**只寫位置，不寫值**）
| 項目 | 位置 |
|---|---|
| FB 粉專（智慧應用情報站）page id、長效 Page token、App secret | hermes `~/.env`（`FB_PAGE_ID`、`FB_ACCESS_TOKEN`、`FB_PAGE_ACCESS_TOKEN`、`FB_APP_SECRET`）；舊值備份 `~/.env.bak-20261220-newtoken`（含舊 token，權限 600） |
| **憑證加密備份**（backup-vault → <備份帳號> 的 restic） | hermes 每日 02:50（stage 樹 `~/backup-stage`，`/usr/local/sbin/bvault-stage.sh`）、本機每日 02:30；範圍、還原與驗證紀錄見 `docs/CREDENTIALS.md`，暫存腳本見 `docs/backup/` |
| 本機暫存來源檔（安裝後建議刪除） | `~/.fb_page_token_new`、`~/.fb_app_secret`（本機 claude-a1，600） |
| IG（@<IG帳號>，已綁粉專） | 無獨立 token，用上列粉專 token；IG business id 以 `GET /{page-id}?fields=instagram_business_account` 查得 |
| Threads（@<IG帳號>） | 本機 `~/.threads_token`（600；2026-12-20 曾因操作失誤印入對話，已建議重發） |
| YouTube | 本機 `~/.yt_oauth.json`（600；授權腳本 `yt_auth_url.py`／`yt_auth_exchange.py`） |
| GitHub（推站台、media 分支） | 本機 `gh auth`（`~/.config/gh/hosts.yml`）；hermes 站台 repo 的 git remote URL 內嵌認證（`site/.git/config`，值不寫） |
| Telegram 告警 | hermes `~/.env`／`~/.hermes/.env`（`TELEGRAM_*`） |
| LLM／搜尋金鑰 | hermes `~/.env`、`~/.hermes/.env`、`~/.hermes/auth.json` |
- 帳號：GitHub `mingeliu`；站台 `impact-radar.mingeliu.workers.dev`（Cloudflare Workers，無本機 wrangler 憑證，部署為 git 觸發，未驗證）。

## 6. marker 與狀態檔速查
| 平台／階段 | marker |
|---|---|
| 晨報主文（hermes） | `global_impact_radar/<日期>/fb_posted_main.txt` |
| 晨報影片 | 本機 `state/DATE.video.json`、`DATE.yt.json`；hermes `video_publish/staging/DATE/{fb_reel_posted,fb_feed_posted,ig_reel_posted}.txt` |
| 新趨勢影片 | 同上，KEY=`DATE-trend`；另有 `state/KEY.json`（stage） |
| Threads／IG | `state/KEY.threads.json`、`KEY.threads.pending.json`、`KEY.ig.json`；hermes `staging/KEY/ig_container.txt` |
| 無事件日 | `no_event_today` |
| 新趨勢影子閘門 | `~/.hermes/gate_log/DATE.jsonl` |
告警：`logs/alerts.log`（晨報影片、新趨勢、social-publish 三處）。外送通知走 hermes Telegram：linkcheck／verify／cred_watch／dir_guard 自行發送；**所有本機 impact-radar 單元另掛 `OnFailure=impact-radar-alert@`**（`video/ops/unit_alert.py`，裝在 `~/.local/lib/impact-radar/`，同單元一天一次）。

## 7. 檢討機制
- 每日產出自帶檢查：發文前閘門、事後驗收、影音 ffprobe 驗證、各步驟 alert。
- 新趨勢選題閘門先影子一週再決定是否擋發布（以 `gate_log` 對照實際表現）。
- 每次施工寫報告到 `~/work/reviews/*.md`（結果／證據／未完成），p-lite 驗收報告亦在該處；重大改動前一律留 `.bak-<日期>-<標籤>`。
- 健康告警 `health_alert.py` 每 30 分檢查。尚無自動化的「發布成效回顧」（觀看／互動數據回收）——見 STATUS 未解。

## 8. 還原方式
- **BreezyVoice-GGUF 試點（2026-12-21，尚未入產線）**：`BricksDisplay/BreezyVoice-GGUF`（apache-2.0）lm-f16＋codec-q8_0 共約 840MB，用 mybigday/codec.cpp 的 `tts-cli`（含打過補丁的 llama.cpp，stock llama.cpp 不行）。本機（aarch64，僅 dotprod）安裝於 `~/work/tts-env/breezy/`（src／build／model，約 1.6G），**cmake 在 nested llama.cpp 會誤判 cross-compiling 而失敗**，需加 `-DGGML_MACHINE_SUPPORTS_dotprod_EXITCODE=0 -DGGML_MACHINE_SUPPORTS_i8mm_EXITCODE=1 -DGGML_MACHINE_SUPPORTS_sve_EXITCODE=1 -DGGML_MACHINE_SUPPORTS_sme_EXITCODE=1 -DGGML_MACHINE_SUPPORTS_nosme_EXITCODE=0`，並以 `-j2` 建置（約 20 分）。內建聲音 zh_female／zh_male／ja_male／yue_female／en_female／en_male／ko_female。程式：`video/impact-radar-video/ab_test/run_breezy.py`、`post_breezy.py`。注意：zh_male 原始響度 -30 LUFS，拉到 -24 需 limiter。
- **CosyVoice3 CPU 可行性（只查、未安裝）**：codec.cpp 文件列 CosyVoice2／3 為支援（🟡：文字正規化與斷句未移植，需自行餵正規化句子，且無內建聲音、需 `--ref-audio` 參考音檔）。官方 `FunAudioLLM/Fun-CosyVoice3-0.5B-2512` 全套約 9.7GB（llm.pt 2G、flow 1.3G、flow estimator onnx 1.3G、speech_tokenizer onnx 969M×2…）；BricksDisplay 沒有 CosyVoice3 GGUF，只有社群 `Tinysoft/Cosyvoice3-0.5B-GGUF`（q8 688MB＋speech_tokenizer_v3.onnx 969MB＋campplus 28MB，標 apache-2.0、428 下載，是否與 codec.cpp 相容未驗證），或自行用官方權重轉檔。架構＝Qwen2-0.5B＋DiT CFM（22 層）＋HiFT，flow 比 Breezy 重；codec.cpp 文件在 8 執行緒 x86 上 15 秒參考音檔的 flow 解碼約 9.8 秒，本機 2 核 aarch64 預期明顯更慢，耗時**未實測**，保守推估比 Breezy（約 22～24 倍即時）更慢；記憶體約 2～3G 應可在 4G 護欄內，未驗證。需要的話可降 `cosyvoice.flow.n_timesteps` 與 `max_prompt_s` 換速度。結論：技術上可試，但耗時風險高、需參考音檔與自行正規化文字，建議先聽 Breezy 結果再決定是否投入。
- **自然度與中文化（2026-12-21，使用者指出：中英文、順暢度、語音太 AI）**：
  - 英文中文化：`zh_glossary.json`（`names` 通用中文名公司、`terms` 技術名詞）＋`narration.zh()`，由 `sanitize()`、`parse()`、新趨勢 `trend_title()` 套用；OpenAI／Anthropic／Claude／GitHub／AI／GPU 與 B300 等型號保留原文；網址與 hashtag 不動。新趨勢英文主題（如 repo 路徑、HN 英文標題）改用旁白第一章首句抽出中文主旨當標題（`meta.topic_zh`，原題附在說明後），規則式、不呼叫 LLM。
  - 完整句：`narration.is_complete()`（句末標點、不以虛詞／頓號結尾、不停在『由…、…』『沿著X』、不只剩條件從句）；`trendnarr.clip()` 只在 ，／； 截斷且須通過檢查，找不到就換別句（回傳 None），不再產出『…由規劃、記憶、工具。』這類斷句；鉤子排除第一人稱句。
  - 響度（2027-01-02 起）：所有影片（晨報、新趨勢、週長片）一律 **-14 LUFS、真峰值 ≤ -1 dBTP**，單一入口 `loudness.py`（`master`／`normalize`：整體增益＋4 倍超取樣限幅，量測後修正；畫面不重編碼）。版型渲染走 `redesign.loud()`，舊版型退路走 `pipeline.produce`／`trend_video_daily` 的 `normalize`；不達標丟例外或 alert。成片音軌只有旁白，沒有背景音樂。配音逐句仍做 -24 正規化（中間檔）。
  - 語音自然度：**未改產線聲音**。BlueMagpie 可調旋鈕＝`rate`、`{0.2s}` 明確停頓／`[字]{重}` 強調標記、`Engine.spread`（音節時長變化，預設 1.0，文件說 1.45 約等於真人）、`cfg` 排程、`description` 風格描述；`timing_temperature` 對現用 timing 模型無效（`timing_flow=False`）。A/B 試聽檔在 `~/work/impact-radar-video/ab_test/20261221/`（`index.html`），使用者選定後才改 `synth_fixed.py`。
  - 測試：`video/impact-radar-video/tests/test_sanitize.py`、`test_naturalness.py`、`video/trend-video-sched/tests/test_trendnarr.py`（不需 TTS，`python3 -I` 執行）。備份 `*.bak-20261221-natural*`。
- **旁白清理（`voice_rules.json`）**：2026-12-21 修正 level1 會把 `B300` 清成 `B` 的問題。實測 BlueMagpie 對英數型號（B300、RTX5090、GB200、NVL72、i7）可正常唸，只有連字號（`ESP32-S3`、`H100-SXM`）會 G2P 中止，故 level1 只把英文／數字間的連字號改成空白；level2（單句配音失敗後的升級清理）才剔除英文後的數字。測試：`python3 -I video/impact-radar-video/tests/test_sanitize.py`（不需 TTS）。備份 `voice_rules.json.bak-20261221-keepmodel`、`narration.py.bak-20261221-keepmodel`。已知限制：`pipeline.strip_codes` 會刪「緊接中文後的 4 位數字」（為去股票代碼），如「搭載5090顯卡」類無英文字母前綴的純數字型號會被刪。
- **台股關聯強化（2026-12-21）**：晨報 prompt（hermes `O1_PROMPT_COMPACT`）要求標題台股角度開頭、核心影響寫傳導路徑、個股原因須具體；欄位格式不變。`narration.parse()` 以核心影響前 1-2 完整句（≤120 字）取代第二句摘要入旁白。詳見 docs/STATUS.md 同名段。
- **hermes 站台 `git push -f` 會抹掉 docs/、video/**（2026-12-21 發現：03:00 build 以舊基底強推，把當天已推的 docs／video 提交全部蓋掉，之後以 rebase 補推）。已在三支推站腳本（`global_impact_radar_unified.py`、`deep_analyzer.py`、`new_trend_publisher.py`，備份 `.bak-20261221-syncpush`）的 `push -f` 前加 `git pull --rebase origin <branch>`（失敗則 `rebase --abort` 退回舊行為）。仍是強推，人工提交與 hermes 並行推送若碰在同一分鐘仍有競態；每天 03:00 後回讀 origin 是否仍有 `docs/`。
- **2026-12-21 三則事件分開做影音**：本機 `pipeline.py.bak-20261221-3events`、`narration.py.bak-20261221-3events`、`impact-radar-video-publish.{service,timer}.bak-20261221-3events`（單一 07:30 舊 unit）；hermes crontab 備份 `~/crontab.bak-20261221-3events`（08:00／11:00 兩行以 `#停用20261221` 註解，恢復＝移除前綴）。回滾：還原備份、停三個 publish timer、啟舊 07:30 unit。
- **2026-12-21 發布時程調整（03:00 產文／06:30 主文／07:30 影音）**：hermes 的 `publish_fb.py`（`.bak-20261221-defer`）、`run_06_global_impact_radar_lib.sh`（同標籤備份）、crontab 備份 `~/crontab.bak-20261221-defer`；本機 `pipeline.py.bak-20261221-split`、`fb_video_publish.py.bak-20261221-nofeed`、systemd unit `*.bak-20261221-split`。回滾：還原備份、刪 crontab 的 06:30 行、`systemctl --user disable --now impact-radar-video-publish.timer`、timer 改回 03:40。
- **憑證**：從 backup-vault 的 restic repo 還原（hermes-vm、claude-a1 各一個專案），步驟見 `docs/CREDENTIALS.md`。注意 tar 以 basename 攤平，來源須經 stage 樹給唯一檔名（`docs/backup/stage-*.sh`）。已驗證兩台還原後 sha256 一致。
- **站台**：`git revert <build commit>` 後 push main（不要 `-f`）；hermes 站台 repo 為同一遠端。
- **hermes 腳本**：各檔有 `.bak-<日期>-<標籤>`（如 `.bak-20261210-optimize`、`.bak-20261220-deeptrend`、`new_trend_collector.py.bak-20261220-gate`）；cron 設定 `jobs.json.bak-*`；`~/.env.bak-20261220-newtoken`。
- **選題／閘門**：建 `~/.hermes/gate_pick_off`／`gate_off`／`tw_sources_off`，即回到舊行為。
- **影音**：停晨報 `systemctl --user disable --now impact-radar-video.timer`；停新趨勢 `systemctl --user disable --now trend-video.timer` 並刪 `~/work/trend-video-sched/ENABLED`。
- **社群**：config.json 的 `social_mode` 改 `off`（Threads／IG）；`fb_mode` 改 `dry-run`（FB）。單平台重發：刪該平台 marker 後重跑 `pipeline.py DATE`／`trend_video_daily.py DATE`（影片已存在時只補發布）。
- 本機產線程式快照在本 repo `video/`（佔位符版，部署見 `video/README.md`）；日常運行的仍是 `~/work/` 下的檔案，兩邊需手動同步。
