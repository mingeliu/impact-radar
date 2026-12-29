"""站台推送（2026-12-22 取代 push -f）：先 pull --rebase，再一般 push；任何一步失敗都停下並告警，絕不強推。
回傳 (ok, 訊息)。呼叫端：global_impact_radar_unified.build_static_site_and_deploy／deep_analyzer／new_trend_publisher。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location("cli_guard", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "cli_guard.py")); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == "__main__": _g.guard(__doc__, pos=(0, 0))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import json, os, subprocess, time, urllib.parse, urllib.request
from datetime import datetime


def _alert(text):
    try:
        env = {}
        for l in open(os.path.expanduser('~/.env'), encoding='utf-8'):
            if '=' in l and not l.startswith(('#', ' ')):
                k, v = l.rstrip('\n').split('=', 1); env[k.strip()] = v.strip().strip('\'"')
        t, c = env.get('TELEGRAM_BOT_TOKEN'), env.get('TELEGRAM_CHAT_ID')
        if t and c:
            urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{t}/sendMessage',
                data=urllib.parse.urlencode(dict(chat_id=c, text=text)).encode()), timeout=10)
    except Exception:
        pass


def page_current(url, path, waits=()):
    """線上 url 的內容與本次建置的本機檔 path 完全相同才算已部署（舊的同日頁回 200 不算）。
    waits＝每次不符後再等幾秒重試（空＝只查一次）。本機檔不存在或任何錯誤一律 False。2026-12-29。"""
    try:
        with open(path, 'rb') as f:
            want = f.read()
    except OSError:
        return False
    for w in (*waits, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'}), timeout=15) as r:
                if r.status == 200 and r.read() == want:
                    return True
        except Exception:
            pass
        if w is not None:
            time.sleep(w)
    return False


def deploy_flag(archive, kind):
    """部署失敗旗標路徑；kind＝main／deep。旗標存在＝該頁本次部署失敗，不得發文。"""
    return os.path.join(archive, f'deploy_failed_{kind}.txt')


def mark_deploy_failed(archive, kind, why):
    alert_link(f'deploy_{kind}', f'部署失敗，中止發文：{why}')
    try:
        _write_atomic(deploy_flag(archive, kind), time.strftime('%F %T ') + str(why)[-500:] + '\n')
    except OSError as e:
        alert_link(f'deploy_{kind}', f'部署失敗旗標寫入失敗（仍有內容比對守門）：{e}')


def clear_deploy_failed(archive, kind):
    try:
        os.remove(deploy_flag(archive, kind))
    except FileNotFoundError:
        pass


def _write_atomic(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


# ── 發文 intent（2026-12-29）：發文前寫 <marker>.intent，marker 寫成功才刪。
#    有 intent 無 marker＝結果不明，重跑時先回查平台，查到就認領、不重發。
def fb_get(path, token, **params):
    q = urllib.parse.urlencode(dict(params, access_token=token))
    with urllib.request.urlopen(f'https://graph.facebook.com/v20.0/{path}?{q}', timeout=30) as r:
        return json.loads(r.read().decode())


def write_intent(marker, message, url):
    _write_atomic(marker + '.intent', json.dumps(dict(message=message, url=url, at=time.time()), ensure_ascii=False))


def write_marker(marker, text):
    _write_atomic(marker, text)
    try:
        os.remove(marker + '.intent')
    except OSError:
        pass   # marker 已在，intent 殘留無害


def find_posted(marker, page_id, token):
    """回傳 (post_id, intent)：平台上已有未完成 intent 的那篇。(None, None)＝沒有 intent，或已確認平台上沒有。
    intent 讀不到或平台查不到 → 丟例外（呼叫端不得發文）。"""
    try:
        with open(marker + '.intent', encoding='utf-8') as f:
            it = json.load(f)
    except FileNotFoundError:
        return None, None
    for p in fb_get(f'{page_id}/feed', token, fields='id,message,created_time', limit=100)['data']:
        at = datetime.strptime(p['created_time'], '%Y-%m-%dT%H:%M:%S%z').timestamp()
        if p.get('message', '').strip() == it['message'].strip() and at >= it['at'] - 600:
            return p['id'], it
    return None, None


def has_link_comment(post_id, url, token):
    return any(url in c.get('message', '') for c in fb_get(f'{post_id}/comments', token, fields='message', limit=100)['data'])


def alert_link(tag, msg):
    """連結守門告警：寫 ~/.hermes/logs/alerts.log 並發 Telegram；任何一步失敗都不丟例外。"""
    text = f'[{tag}] {msg}'
    print(f'[ALERT] {text}', flush=True)
    try:
        p = os.path.expanduser('~/.hermes/logs/alerts.log'); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S') + f' [ALERT] {text}\n')
    except Exception:
        pass
    _alert('⚠️ 全球衝擊雷達連結守門：' + text)


def _run(args, cwd, timeout=180):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def safe_push(repo_dir, branch, tag='site'):
    try:
        r = _run(['git', 'pull', '--rebase', '-q', 'origin', branch], repo_dir)
        if r.returncode != 0:
            # 衝突只在「建站產物」（非 docs/、video/）→ 以本次 build 為準自動續行；碰到 docs/ video/ 或其他情形 → 中止告警
            for _ in range(20):
                conf = _run(['git', 'diff', '--name-only', '--diff-filter=U'], repo_dir).stdout.split()
                if not conf or any(f.startswith(('docs/', 'video/')) for f in conf):
                    break
                _run(['git', 'checkout', '--theirs', '--'] + conf, repo_dir)   # rebase 中 theirs＝正在重放的本機 build
                _run(['git', 'add', '--'] + conf, repo_dir)
                r = subprocess.run(['git', '-c', 'core.editor=true', 'rebase', '--continue'], cwd=repo_dir, capture_output=True, text=True)
                if r.returncode == 0:
                    break
            if r.returncode != 0:
                _run(['git', 'rebase', '--abort'], repo_dir)
                msg = f'[{tag}] pull --rebase 失敗（衝突涉及 docs/video 或無法自動解），已停止推送、未強推。本機已 commit 待人工處理：{(r.stderr or r.stdout)[-200:]}'
                _alert('⚠️ 全球衝擊雷達站台推送中止：' + msg); return False, msg
        try:   # 2026-12-27 Workers Build 單次新增資產預算：只告警不擋（擋了站台會停更；超限時 CF 建置會失敗、線上停舊版）
            _rr = _run(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'check_asset_budget.py'), '--repo', repo_dir, '--base', f'origin/{branch}', '--warn-only'], repo_dir, timeout=60)
            if _rr.stdout.startswith('OVER'): _alert(f'⚠️ [{tag}] 本次推送新增資產超過 Workers Build 預算（可能建置失敗、線上停舊版）：' + _rr.stdout.strip()[:300])
        except Exception: pass
        p = _run(['git', 'push', 'origin', branch], repo_dir)
        if p.returncode != 0:
            msg = f'[{tag}] push 被拒（非 fast-forward 或認證）：{(p.stderr or p.stdout)[-200:]}；未強推'
            _alert('⚠️ 全球衝擊雷達站台推送失敗：' + msg); return False, msg
        return True, 'ok'
    except Exception as e:
        msg = f'[{tag}] 推送例外 {type(e).__name__}：{e}'; _alert('⚠️ ' + msg); return False, msg
