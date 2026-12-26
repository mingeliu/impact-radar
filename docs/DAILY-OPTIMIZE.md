# 每日優化待辦（2026-12-26 建立；P1/P2 未完成項逐步清）
規則：每日取數（23:40）後依序取一項處理（先讀 docs/STATUS.md），做完在此標 ✅＋日期＋證據；需要使用者動手的見 `docs/MANUAL-STEPS.md`。**目前沒有會自動改程式的排程，這份清單由每日的 agent 工作階段逐項清**。

## 已清
- ✅ 2026-12-26 0050 分割備註查證：元大投信公告 1 拆 4 受益權單位分割，2025-06-18 恢復交易（非除權）；頁面與 xlsx 說明已改正。
- ✅ 2026-12-26 ETF 頁每日更新：`impact-radar-etf.timer` 06:20，只有歷史配息 csv 變動才 commit/push。
- ✅ 2026-12-26 `metrics_long.csv` 同日重複列：`collect.py` 同日重跑改覆寫；歷史已去重（3104→672 列）。
- ✅ 2026-12-26 `vendor/jieba` 未入 git：見 `video/impact-radar-video/VENDOR.md` 的重建指令。

- ✅ 2026-12-26 旁白內文清碼：`narration.scrub_noise()` 整句剔除含亂碼代碼的摘要句（說明欄同步），`CODE_NOISE` 同時涵蓋「A:6」與「6 與 d3」型；對 out/ 全部 18 個歷史事件重建，原稿含亂碼 1 則，清後殘留 0；12-26-e2 實測旁白／標題／說明皆無「A:6／D:3」。
- ✅ 2026-12-26 xlsx 公式實算：`verify_xlsx.py`（formulas 庫）實算「試算」E5:E9＝4936／3340／4130／1600／5180、合計 19186（與獨立手算一致）；「月現金流試算」78 條公式無錯誤，12 個月合計加總＝19186。
- ✅ 2026-12-26 Threads 回覆佇列排程：`impact-radar-threads-queue.timer` 每日 08:15 只 fetch＋擬稿（絕不送出），待處理數寫 `social-publish/reply_queue/PENDING.txt`；通知目前只有該檔與 journal（未接外部通知）。
- ✅ 2026-12-26 Threads 追蹤數 0：API `followers_count.total_value=0`，同一呼叫的 views 有值（12-24：121、12-25：147），非權限錯誤＝帳號目前確實 0 追蹤者（未能與 app 畫面交叉比對）。
- ✅ 2026-12-26 改版成效追蹤地基：`posts.csv` 新增 `layout` 欄（renderer:style），可比較 redesign vs 舊風格；實際成效比較需累積樣本與 YT Analytics。
- ✅ 2026-12-26 長片處理完成驗證：processingStatus=succeeded、PT3M16S、公開頁渲染（標題／頻道／說明／AI 標籤正常；播放器受資料中心 IP 的「確認不是機器人」牆擋，同環境對既有 Short 亦同）；自訂縮圖 API 403（頻道未電話驗證）→ 手動項，縮圖已備。
- ✅ 2026-12-27 手機可讀性：量測＋放大字級（詳見 `docs/PHONE-READABILITY-20261227.md`）；長片改版 v2 重新上傳（https://youtu.be/Pjjc5xWVjG4），v1（qwJPQqYu404）設為私人；ETF 頁手機版修正。

- ✅ 2026-12-27 新趨勢專用版式 RT（手機 390px 量測、實渲染、config 開關＋退路）：見 `docs/PHONE-READABILITY-20261227.md`「新趨勢」；趨勢鉤子 22→28 字放寬。
- ✅ 2026-12-27 選題階段丟棄亂碼事件：`narration.events()` 加 `garbled_event()`（標題或 FB 鉤子含亂碼代碼即剔除；全被剔除時退回原清單不擋產線）；對 29 筆歷史事件回測僅命中 12-26 那則「6 與 d3」（3 份副本），無誤殺。
- ✅ 2026-12-27 Threads 回覆佇列外部通知：`daily` 有新待審留言時經 hermes 既有 Telegram 通道（同 cred_watch）通知擁有者，只擬稿絕不送出；以合成資料驗證通知內容與 `notified` 旗標，通道可呼叫性已確認（未真送測試訊息）。
- ✅ 2026-12-27 YT Analytics 可得性盤點：`docs/YT-ANALYTICS-INVENTORY.md`（滑走率與 CTR API 都沒有）。
- ✅ 2026-12-27 email 收集規格：`docs/EMAIL-CAPTURE-SPEC.md`（只備規格，需使用者決策）。

## 待辦（依優先序）
1. 新趨勢 RT 版式明日 14:00 首次真實上線，需驗：alerts.log 有無「風格 RT 失敗」、成品 -16 LUFS、FB／IG／YT 發布；鉤子句偏長時再縮。
2. 亂碼事件過濾目前只看標題／鉤子；若亂碼出現在內文且標題乾淨仍會產出（已有整句剔除）。
3. 晨報事件選題是否注入熱門／重大題材（如央行 AI 鬧錢荒）：需決策，未改 O1 prompt。
4. 改版後成效追蹤：A 版 vs 舊風格的 avg view %／views_7d（需 YT Analytics API；先用 Data API 觀看數）。
5. Threads 回覆草稿佇列：對照 wiki 的人工核准規格（我讀不到）；首次有真實留言時驗證通知。
6. ETF 頁 email 名單收集：待使用者依 `docs/EMAIL-CAPTURE-SPEC.md` 決策。
7. 長片：第 2 支起的腳本自動化（由 deep 報告生成）、縮圖、週更節奏；觀察首支數據再決定。
8. 新趨勢輪替的 30 款風格僅抽驗 6 款、無手機實機驗證。
9. YT viewed-vs-swiped（需 Analytics API）。
10. 需使用者動手：YT Analytics API 啟用與重授權；IG／Threads／YT 簡介連結、FB 置頂；FB Page token 是否輪替。

- 2026-12-27：新增每日唯讀查核（08:10 晨報／15:05 趨勢），見 `docs/CLI-GUARD-AND-VERIFY.md`；檢查報告在 `~/work/analytics/reports/verify-*.md`。
