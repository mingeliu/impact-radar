# 每日優化待辦（2026-12-26 建立；P1/P2 未完成項逐步清）
規則：每日取數（23:40）後依序取一項處理（先讀 docs/STATUS.md），做完在此標 ✅＋日期＋證據；需要使用者動手的見 `docs/MANUAL-STEPS.md`。**目前沒有會自動改程式的排程，這份清單由每日的 agent 工作階段逐項清**。

## 已清
- ✅ 2026-12-26 0050 分割備註查證：元大投信公告 1 拆 4 受益權單位分割，2025-06-18 恢復交易（非除權）；頁面與 xlsx 說明已改正。
- ✅ 2026-12-26 ETF 頁每日更新：`impact-radar-etf.timer` 06:20，只有歷史配息 csv 變動才 commit/push。
- ✅ 2026-12-26 `metrics_long.csv` 同日重複列：`collect.py` 同日重跑改覆寫；歷史已去重（3104→672 列）。
- ✅ 2026-12-26 `vendor/jieba` 未入 git：見 `video/impact-radar-video/VENDOR.md` 的重建指令。

## 待辦（依優先序）
1. 新趨勢（14:00）專用版式（旁白為四維度結構，`redesign.py` 不適用；建議 A 大字卡＋C 吉祥物）。
2. 選題階段過濾上游亂碼代碼事件（如「A:6與D:3」）；目前只守標題，旁白內文仍會念。
3. 晨報事件選題是否注入熱門／重大題材（如央行 AI 鬧錢荒）：需決策，未改 O1 prompt。
4. 改版後成效追蹤：A 版 vs 舊風格的 avg view %／views_7d（需 YT Analytics API；先用 Data API 觀看數）。
5. Threads 回覆草稿佇列：排進 timer（fetch/draft）＋有新待核准時通知；對照 wiki 的人工核准規格。
6. ETF 頁：email 名單收集（需選服務；Worker＋DO 可自建，要先定隱私政策）；xlsx 公式實算驗證（本機無 LibreOffice）。
7. 長片：第 2 支起的腳本自動化（由 deep 報告生成）、縮圖、週更節奏；觀察首支數據再決定。
8. 新趨勢輪替的 30 款風格僅抽驗 6 款、無手機實機驗證。
9. Threads 追蹤數回 0 的驗證；YT viewed-vs-swiped（需 Analytics API）。
10. 需使用者動手：YT Analytics API 啟用與重授權；IG／Threads／YT 簡介連結、FB 置頂；FB Page token 是否輪替。
