#!/usr/bin/env python3
"""hermes 健康告警（2026-12-08）：重啟／整天無產出／kanban 錯誤，Telegram 通知。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, pathlib, urllib.request, urllib.parse, datetime
HOME = pathlib.Path.home()
STATE = HOME / ".hermes/health_alert_state.json"
def env():
    d = {}
    for line in (HOME / ".hermes/.env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1); d[k.strip()] = v.strip().strip('"').strip("'")
    return d
def send(msg):
    e = env(); tok = e.get("TELEGRAM_BOT_TOKEN"); chat = e.get("TELEGRAM_HOME_CHANNEL")
    if not tok or not chat: return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": msg}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, timeout=20)
        return True
    except Exception:
        return False
def cron_alerts(state, now):
    """hermes cron 失敗或逾時未跑（deliver=local 的 job 本身不會通知）。同一次失敗只報一次。2026-12-30。"""
    try:
        data = json.loads((HOME / ".hermes/cron/jobs.json").read_text())
        jobs = data.get("jobs", data) if isinstance(data, dict) else data
    except Exception as e:
        return [f"⚠️ hermes cron jobs.json 讀取失敗（{type(e).__name__}）"]
    out, seen = [], state.get("cron_alerted", {})
    for j in jobs:
        if not j.get("enabled", True):
            continue
        name, last = j.get("name", "?"), j.get("last_run_at")
        if j.get("last_status") not in (None, "ok") and seen.get(name) != last:
            out.append(f"⚠️ hermes 排程失敗：{name}（{last}）{str(j.get('last_error') or '')[:200]}")
            seen[name] = last
        nxt = j.get("next_run_at")
        try:
            late = nxt and now.astimezone() - datetime.datetime.fromisoformat(nxt) > datetime.timedelta(hours=1)
        except Exception:
            late = False
        if late and seen.get(name + "/late") != nxt:
            out.append(f"⚠️ hermes 排程逾時未跑：{name}（應於 {nxt}）")
            seen[name + "/late"] = nxt
    state["cron_alerted"] = seen
    return out
def main():
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    alerts = []
    boot = pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if state.get("boot_id") and state["boot_id"] != boot:
        alerts.append("⚠️ hermes 機器已重啟")
    state["boot_id"] = boot
    now = datetime.datetime.now()
    today = now.strftime("%Y-%m-%d")
    report = HOME / f"my_knowledge_vault/global_impact_radar/{today}/04_final.txt"
    # 無事件日（no_event_today）本來就不出報告，不算異常
    if now.hour >= 5 and not report.exists() and not report.with_name("no_event_today").exists() and state.get("no_output_date") != today:
        alerts.append(f"⚠️ hermes 今日（{today}）尚無產出報告")
        state["no_output_date"] = today
    err = HOME / ".hermes/logs/errors.log"
    if err.exists():
        tail = err.read_text(errors="ignore")[-20000:]
        marker = "kanban.db is not a valid"
        if marker in tail and state.get("kanban_alerted") != today:
            # 只看今天的錯誤
            if any(today in l and marker in l for l in tail.splitlines()):
                alerts.append("⚠️ hermes kanban.db 損壞錯誤重現")
                state["kanban_alerted"] = today
    alerts += cron_alerts(state, now)
    for a in alerts: send(a)
    STATE.write_text(json.dumps(state))
    print("alerts:", len(alerts))
if __name__ == "__main__": main()
