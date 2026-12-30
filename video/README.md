# video/ — 影音與社群發布程式（本機端）

晨報影片（05:30 產製最多 3 則事件、07:10／07:25／07:40 各發一則）與新趨勢影片（每日 14:00）的產線程式，原本只存在本機 `~/work/`，現納入 git 以便還原。
架構總覽見 `../docs/ARCHITECTURE.md`，現況見 `../docs/STATUS.md`。**本目錄不含任何憑證值**。

## 目錄
| 路徑 | 內容 |
|---|---|
| `impact-radar-video/` | 晨報影片：`pipeline.py`（主流程）、`narration.py`、`synth_fixed.py`（BlueMagpie A 版 TTS）、`opusvideo.*`（opuscar 版型）、`hfvideo.py`/`mkvideo.py`（退回方案）、`yt_upload.py`、`fb_video.py`（本機轉發器）、`fb_video_publish.py`（**部署在 hermes**）、`yt_auth_*.py`（YouTube 授權輔助） |
| `trend-video-sched/` | 新趨勢影片：`trend_video_daily.py`、`trendnarr.py`、`trendvideo.py`、`fb_video.py`、`fb_trend_publish.py`（**部署在 hermes**）、`trend_page.py`、`gate/trend_gate.py`（影子閘門）、自己的 `README.md`（回滾步驟） |
| `social-publish/` | Threads／IG 發布與三平台文案：`social_publish.py`、`ig_reel_publish.py`（**部署在 hermes**）、`platform_copy.py` |
| `systemd/` | `impact-radar-video.{service,timer}`（05:30 產製）、`impact-radar-alert@.service`（排程失敗告警，程式 `ops/unit_alert.py`）、`impact-radar-video-publish@.service`＋`impact-radar-video-publish-{1,2,3}.timer`（07:10／07:25／07:40 發布第 1／2／3 則）、`trend-video.{service,timer}`（14:00） |
| `install.sh` | 部署腳本（見下） |

## 佔位符
hermes 的帳號與位址不入庫（repo 為 public）：程式中以 `HERMES_USER@HERMES_HOST`、`/home/HERMES_USER` 代替，部署時由 `install.sh` 以環境變數換成實際值。

## 部署（還原到新機器）
1. 需求：Linux＋systemd user、python3、ffmpeg、Chrome headless、HyperFrames（opuscar 版型渲染）、BlueMagpie TTS 的 venv（`impact-radar-video/venv`，未入庫，約 200MB，需自行重建）、`gh` 已登入、可 ssh 到 hermes（Tailscale）。
2. `HERMES_USER=… HERMES_HOST=… ./install.sh`
3. 憑證（**不在 repo**，需自行放回；只列位置）：`~/.yt_oauth.json`（600，以 `yt_auth_url.py`／`yt_auth_exchange.py` 重新授權）、`~/.threads_token`（600）、`gh auth login`；FB／IG 的 Page token 與 App secret 只在 hermes `~/.env`。
4. 把 `fb_video_publish.py`、`fb_trend_publish.py`、`ig_reel_publish.py` 複製到 hermes `~/video_publish/`。
5. `systemctl --user daemon-reload`；`systemctl --user enable --now impact-radar-video.timer impact-radar-video-publish-{1,2,3}.timer`；新趨勢另需 `touch ~/work/trend-video-sched/ENABLED` 與 `enable --now trend-video.timer`。

## 排程（Asia/Taipei）
- 05:30 `impact-radar-video.timer`（`Persistent=false`，`pipeline.py --no-publish`）依 04_final 事件數（去重後，最多 3 則）逐則產製，KEY：第 1 則 `DATE`、第 2／3 則 `DATE-e2`／`DATE-e3`；各則 marker 獨立，一則失敗不擋其他則。07:10／07:25／07:40 `impact-radar-video-publish-N.timer`（`pipeline.py --publish-only --event N`）→ YT → FB Reels → 粉專「🎬【影音版】」動態貼文連 YouTube → Threads → IG；事件不足的則數無 marker，發布時只記 log。各平台皆有 marker，重跑不重發；發布前另寫 `.intent`，marker 寫不進時重跑先回查平台（`impact-radar-video/publish_intent.py`，細節見 `../docs/STATUS.md`；測試 `tools/test_video_marker.py`）。週長片同樣做法（測試 `tools/test_longform_marker.py`）。
- 14:00 `trend-video.timer`（需 `ENABLED` 檔）→ `trend_video_daily.py`，KEY=`DATE-trend`，流程同上。
- TTS 慢（約 14 分鐘／支、約 5GB RAM，scope `MemoryMax=6500M`）。

## 設定開關（各 `config.json`）
`fb_mode`、`yt_privacy`、`opus_enabled`、`social_mode`（off/dry/publish）。真發布另需 `--publish` 與 `SOCIAL_CONFIRM=yes-publish`（產線代帶）。

## 未入庫（刻意排除）
`venv/`、`out/`、`state/`、`logs/`、`shots/`、`__pycache__/`、`*.bak-*`、`ENABLED`、`impact-radar-video/analysis/`（音色實驗，含大量產出）、任何 token／secret。state 與 marker 遺失時，單平台重發方式見 `../docs/ARCHITECTURE.md` §8。
