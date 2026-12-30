#!/usr/bin/env python3
"""health_alert 行為測試（不連網、不發 Telegram）：cron 失敗／逾時會告警且不重複，無事件日不誤報。"""
import datetime, importlib.util, json, os, pathlib, sys, tempfile, types

SRC = pathlib.Path(__file__).resolve().parent.parent / 'hermes/hermes-scripts/health_alert.py'
sys.argv = ['health_alert.py']
spec = importlib.util.spec_from_file_location('health_alert', SRC); h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
tmp = pathlib.Path(tempfile.mkdtemp()); h.HOME = tmp; h.STATE = tmp / '.hermes/health_alert_state.json'
(tmp / '.hermes/cron').mkdir(parents=True)
day = tmp / 'my_knowledge_vault/global_impact_radar' / datetime.datetime.now().strftime('%Y-%m-%d'); day.mkdir(parents=True)
sent = []; h.send = sent.append
now = datetime.datetime.now().astimezone(); iso = lambda d: (now + datetime.timedelta(hours=d)).isoformat()


def jobs(*j): (tmp / '.hermes/cron/jobs.json').write_text(json.dumps({'jobs': list(j)}))


def run(): sent.clear(); h.main(); return list(sent)


fails = 0


def check(name, cond):
    global fails; fails += not cond; print(('PASS ' if cond else 'FAIL ') + name)


ok = dict(name='好的', enabled=True, last_status='ok', last_run_at=iso(-1), next_run_at=iso(23))
(day / '04_final.txt').write_text('x'); jobs(ok)
check('全部正常不告警', run() == [])
bad = dict(ok, name='壞的', last_status='error', last_error='boom')
jobs(ok, bad)
r = run(); check('失敗 job 告警一次', len(r) == 1 and '壞的' in r[0] and 'boom' in r[0])
check('同一次失敗不重複', run() == [])
jobs(dict(ok, name='沒跑', next_run_at=iso(-2)))
r = run(); check('逾時未跑告警', len(r) == 1 and '逾時未跑' in r[0])
jobs(dict(bad, enabled=False))
check('停用的 job 不告警', run() == [])
(day / '04_final.txt').unlink(); (day / 'no_event_today').write_text(''); jobs(ok)
check('無事件日不報無產出', run() == [])
(day / 'no_event_today').unlink()
r = run(); check('真的沒產出仍告警' if datetime.datetime.now().hour >= 5 else '05:00 前不告警', (len(r) == 1) == (datetime.datetime.now().hour >= 5))
print('失敗', fails); sys.exit(1 if fails else 0)
