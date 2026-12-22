#!/usr/bin/env python3
"""FB Page token 長效化與到期監看（hermes ~/.hermes/scripts/fb_token_tool.py）。2026-12-22

  check            檢查 ~/.env 的 FB_ACCESS_TOKEN／FB_PAGE_ACCESS_TOKEN（debug_token）；到期前 7／1 天、
                   已失效、data access 剩 14／3 天 → Telegram 告警（同一狀態一天只告警一次）。排程每日 02:30 跑。
  install [--dry]  使用者貼一次新 token（stdin 或 --file；不要放在指令列），自動：
                   USER token → fb_exchange_token 換 60 天長效 user token → /me/accounts 取該粉專 Page token（不過期）
                   PAGE token → 直接驗證；SYSTEM_USER token → 以 /{page}?fields=access_token 換 Page token
                   驗證 Page token 為 type=PAGE 且 expires_at=0 才寫入 ~/.env（先備份 .env.bak-DATE-fbtool）。
                   --dry 只驗證不寫入。
絕不輸出 token 值。需要 ~/.env：FB_PAGE_ID、FB_APP_SECRET、FB_APP_ID（缺則用 FB_APP_ID_DEFAULT）、TELEGRAM_*。
"""
import os, sys, re, json, time, shutil, datetime, urllib.request, urllib.error, urllib.parse

ENV_PATH = os.path.expanduser('~/.env')
STATE = os.path.expanduser('~/.hermes/state/fb_token_alert.json')
G = 'https://graph.facebook.com/v20.0'
KEYS = ('FB_ACCESS_TOKEN', 'FB_PAGE_ACCESS_TOKEN')
FB_APP_ID_DEFAULT = ''   # 由 .env 的 FB_APP_ID 提供


def load_env():
    e = {}
    for l in open(ENV_PATH, encoding='utf-8'):
        if '=' in l and not l.startswith(('#', ' ')):
            k, v = l.rstrip('\n').split('=', 1); e[k.strip()] = v.strip().strip('\'"')
    return e


def get(url):
    try:
        return json.loads(urllib.request.urlopen(url, timeout=25).read())
    except urllib.error.HTTPError as ex:
        try: return json.loads(ex.read())
        except Exception: return {'error': {'message': f'HTTP {ex.code}'}}
    except Exception as ex:
        return {'error': {'message': f'{type(ex).__name__}'}}


def q(**kw): return urllib.parse.urlencode(kw)


def debug(env, tok):
    app = f"{env.get('FB_APP_ID') or FB_APP_ID_DEFAULT}|{env['FB_APP_SECRET']}"
    r = get(f"{G}/debug_token?" + q(input_token=tok, access_token=app))
    return r.get('data', {'error': r.get('error')})


def ts(v): return datetime.datetime.fromtimestamp(v).strftime('%Y-%m-%d %H:%M') if v else None


def tg(env, text):
    t, c = env.get('TELEGRAM_BOT_TOKEN'), env.get('TELEGRAM_CHAT_ID')
    if not (t and c): print('[WARN] 無 Telegram 設定，告警只印出'); return
    try:
        urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{t}/sendMessage',
            data=q(chat_id=c, text=text).encode()), timeout=10)
    except Exception as ex:
        print('[WARN] Telegram 失敗', type(ex).__name__)


def summarize(d):
    exp, dae = d.get('expires_at'), d.get('data_access_expires_at')
    return dict(type=d.get('type'), valid=bool(d.get('is_valid')), expires_at=ts(exp) if exp else '永不過期',
                data_access_expires_at=ts(dae), scopes=len(d.get('scopes') or []),
                err=((d.get('error') or {}).get('message') or '')[:90] if isinstance(d.get('error'), dict) else '')


def cmd_check():
    env = load_env(); now = time.time(); problems = []; lines = []
    for k in KEYS:
        tok = env.get(k, '')
        if not tok: problems.append((f'{k}:missing', f'{k} 未設定')); continue
        d = debug(env, tok); s = summarize(d); lines.append(f'{k}: {json.dumps(s, ensure_ascii=False)}')
        if not s['valid']:
            problems.append((f'{k}:invalid', f'{k} 已失效（{s["err"] or "invalid"}）')); continue
        exp = d.get('expires_at') or 0
        if exp:
            left = (exp - now) / 86400
            if left <= 1: problems.append((f'{k}:exp1', f'{k} 剩 {left:.1f} 天到期（{ts(exp)}）'))
            elif left <= 7: problems.append((f'{k}:exp7', f'{k} 剩 {left:.1f} 天到期（{ts(exp)}）'))
        dae = d.get('data_access_expires_at') or 0
        if dae:
            dl = (dae - now) / 86400
            if dl <= 3: problems.append((f'{k}:dae3', f'{k} data access 剩 {dl:.1f} 天（{ts(dae)}），需重新授權'))
            elif dl <= 14: problems.append((f'{k}:dae14', f'{k} data access 剩 {dl:.1f} 天（{ts(dae)}），請排時間重新授權'))
    print('\n'.join(lines))
    st = {}
    try: st = json.load(open(STATE))
    except Exception: pass
    today = datetime.date.today().isoformat(); new = {}
    send = []
    for key, msg in problems:
        new[key] = today
        if st.get(key) != today: send.append(msg)
    if problems: print('[PROBLEM]', ' | '.join(m for _, m in problems))
    else: print('[OK] token 皆有效且無近期到期')
    if send:
        tg(env, '⚠️ 全球衝擊雷達 FB token 告警：\n' + '\n'.join(send) + '\n處理：貼新 token 後執行 fb_token_tool.py install（見 docs/CREDENTIALS.md）')
    os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(new, open(STATE, 'w'))
    return 1 if problems else 0


def read_user_token(args):
    if '--file' in args:
        return open(args[args.index('--file') + 1]).read().strip()
    return sys.stdin.read().strip()


def cmd_install(args):
    dry = '--dry' in args
    env = load_env(); page = env['FB_PAGE_ID']
    tok = read_user_token(args)
    if not tok: print('沒有收到 token（請用 stdin 或 --file）'); return 2
    d = debug(env, tok); s = summarize(d); print('輸入 token：', json.dumps(s, ensure_ascii=False))
    if not s['valid']: print('輸入 token 無效'); return 2
    typ = d.get('type'); page_tok = None
    if typ == 'PAGE':
        page_tok = tok
    elif typ == 'USER':
        r = get(f"{G}/oauth/access_token?" + q(grant_type='fb_exchange_token', client_id=env.get('FB_APP_ID') or FB_APP_ID_DEFAULT,
                                                client_secret=env['FB_APP_SECRET'], fb_exchange_token=tok))
        ll = r.get('access_token')
        if not ll: print('fb_exchange_token 失敗：', (r.get('error') or {}).get('message')); return 2
        dl = debug(env, ll); print('長效 user token：', json.dumps(summarize(dl), ensure_ascii=False))
        acc = get(f"{G}/me/accounts?" + q(access_token=ll, limit=100, fields='id,name,access_token'))
        page_tok = next((a.get('access_token') for a in acc.get('data', []) if a.get('id') == page), None)
        if not page_tok: print('該 user 的 /me/accounts 找不到粉專', page, '（需為粉專管理員並勾選此粉專）'); return 2
    elif typ == 'SYSTEM_USER':
        r = get(f"{G}/{page}?" + q(fields='access_token', access_token=tok)); page_tok = r.get('access_token')
        if not page_tok: print('system user 無法取得 Page token：', (r.get('error') or {}).get('message')); return 2
    else:
        print('不支援的 token 類型', typ); return 2
    dp = debug(env, page_tok); sp = summarize(dp); print('Page token：', json.dumps(sp, ensure_ascii=False))
    need = ('pages_manage_posts', 'instagram_content_publish')
    miss = [x for x in need if x not in (dp.get('scopes') or [])]
    if dp.get('type') != 'PAGE' or not dp.get('is_valid') or dp.get('expires_at'):
        print('驗證未過：Page token 必須 type=PAGE、有效、expires_at=0（不過期），拒絕寫入'); return 3
    if dp.get('profile_id') and str(dp.get('profile_id')) != str(page): print('Page token 不屬於 FB_PAGE_ID，拒絕寫入'); return 3
    if miss: print('缺權限', miss, '（FB 發文／IG 發布會失敗），拒絕寫入'); return 3
    if dry: print('[DRY] 驗證通過，未寫入'); return 0
    bak = ENV_PATH + '.bak-' + datetime.date.today().strftime('%Y%m%d') + '-fbtool'
    shutil.copy2(ENV_PATH, bak); os.chmod(bak, 0o600)
    out = []
    for l in open(ENV_PATH, encoding='utf-8'):
        m = re.match(r'^(FB_ACCESS_TOKEN|FB_PAGE_ACCESS_TOKEN)=', l)
        out.append(f'{m.group(1)}={page_tok}\n' if m else l)
    tmp = ENV_PATH + '.tmp'; open(tmp, 'w', encoding='utf-8').writelines(out); os.chmod(tmp, 0o600); os.replace(tmp, ENV_PATH)
    print('[OK] 已寫入 ~/.env（備份', os.path.basename(bak) + '），重新檢查：'); return cmd_check()


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] == 'check': sys.exit(cmd_check())
    if a[0] == 'install': sys.exit(cmd_install(a[1:]))
    print(__doc__); sys.exit(2)
