# 上架後逐支檢視 SOP（2026-12-30 起）

> 每支影片發布後自動檢視一次；異常發 Telegram；紀錄給每日分析引用。程式：`video/impact-radar-video/post_check.py`（線上 `~/work/impact-radar-video/`）。

## 觸發
| 影片 | 觸發點 | KEY |
|---|---|---|
| 晨報（07:10／07:25／07:40） | `pipeline.py` `publish_all` 結尾 | `DATE`、`DATE-e2`、`DATE-e3` |
| 新趨勢（14:00） | `trend_video_daily.py` `publish` 結尾 | `DATE-trend` |
| 週末長片（週六 17:00） | `longform_weekly.py` 上傳回讀通過後 | `long-weekly-DATE` |

檢視程式任何失敗只寫 `logs/alerts.log`，不影響發布結果。

## 檢查項目
| 項目 | FAIL 條件 |
|---|---|
| 成品 | 檔案不存在、解析度不符、無音訊 |
| 成品指紋 | 與產製 marker 的 sha256 不符（只有晨報有 sha256） |
| 畫面（第 0 格／中段／結尾） | 抽幀失敗、幾乎全黑或單色 |
| 字幕清單 | 缺 `captions.json`，或比影片新 |
| 字幕標點 | 任一行還有標點 |
| 字幕殘碼 | 亂碼代碼、`\ufffd`、HTML 實體、`{}<>`、`None／nan／undefined` |
| 字幕截斷 | 字幕與旁白稿逐字不符、旁白句沒有句末標點、字幕超出片尾 |
| 響度 | 偏離目標超過 1 LUFS（-14；改版前的長片依 `render.json` 無 `target` 視為 -16）或真峰值 > -1 dBFS |

WARN（不通知）：單行超過 16 字、節奏 v2 退回 v1。

## 紀錄
- `~/work/analytics/post-check/DATE/KEY.json`（機器讀）、`KEY.md`（人讀）、`KEY_f0.jpg`／`_mid.jpg`／`_end.jpg`。
- `platform_markers` 只記本機有送出憑證的平台（YT／IG／Threads）；FB 與平台端狀態由 `verify_run.py` 查。

## 每日分析怎麼引用
- `analytics/collect.py`：`posts.csv` 的 `post_check` 欄、`data/日期.json` 的 `post_check`；12-31 起沒有紀錄的片標「未檢視」。
- `weekly_review.py`：週報「上架後檢視」段列出 FAIL／未檢視。
- `verify_run.py`（08:10／15:05）：逐支帶出檢視結果。

## 收到告警後
1. 開 `KEY.md` 看是哪一項、看三張畫面。
2. 判斷是否要下架或重發（**人決定**，程式不會自動下架、重發）。
3. 修完重查：`python3 -I ~/work/impact-radar-video/post_check.py KEY`（同樣異常不重複通知）。

## 限制
- 字幕檢查讀的是渲染時寫出的字幕清單，不是對畫面做文字辨識。
- 抽三格只能抓整片黑屏類問題，版面重疊仍靠渲染前的版面檢查與人看。
- 抽幀與響度量的是本機成品，不是平台轉檔後的版本。
