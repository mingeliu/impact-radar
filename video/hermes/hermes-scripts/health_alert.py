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
    if now.hour >= 5 and not report.exists() and state.get("no_output_date") != today:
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
    for a in alerts: send(a)
    STATE.write_text(json.dumps(state))
    print("alerts:", len(alerts))
if __name__ == "__main__": main()
