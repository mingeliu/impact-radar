#!/usr/bin/env python3
"""上架後逐支檢視（2026-12-30）。每支影片發布後自動跑：抽第 0 格／中段／結尾畫面、查字幕文字（標點／殘碼／截斷）、量響度，
寫檢視紀錄到 ~/work/analytics/post-check/DATE/KEY.{json,md}（畫面同目錄），有 FAIL 時經 hermes 發 Telegram。
只讀成品與 marker：不發布、不重試、不改任何產線狀態。SOP：docs/POST-PUBLISH-CHECK.md。
用法: post_check.py KEY [--notify]      KEY＝DATE｜DATE-eN｜DATE-trend｜long-weekly-DATE
結束碼 0＝PASS／僅 WARN，1＝有 FAIL（含檢視本身出錯）。"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
KEY_RE = r'(\d{4}-\d{2}-\d{2}(-e\d+|-trend)?|long-weekly-\d{4}-\d{2}-\d{2})'
if __name__ == '__main__': _g.guard(__doc__, flags={'--notify'}, pos=(1, 1), pos_re=[KEY_RE])
import datetime, hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import subtext

PROD = os.environ.get('POSTCHECK_PROD') or HERE
TREND = os.environ.get('POSTCHECK_TREND') or os.path.expanduser('~/work/trend-video-sched')
OUT = os.environ.get('POSTCHECK_DIR') or os.path.expanduser('~/work/analytics/post-check')
FFPROBE = os.path.expanduser('~/.local/hf-bin/ffprobe')
RESIDUE = re.compile(r'\ufffd|□|&[A-Za-z]{2,8};|&#\d+;|[{}<>\\|^~`]|(?<![A-Za-z])(None|nan|null|undefined)(?![A-Za-z])|\*\*|##')
MAXROW_FAIL = 16          # 一行超過這個字數在 390px 手機上會超出畫面


def jload(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def locate(key):
    """KEY → 成品、字幕清單、旁白稿、響度目標。"""
    import loudness
    if key.startswith('long-weekly-'):
        wd = f'{PROD}/out/{key}'
        # render.json 沒記 target 的是改 -14 之前的長片
        return dict(base=PROD, wd=wd, video=f'{wd}/video.mp4', captions=f'{wd}/comp/captions.json', target=(jload(f'{wd}/render.json') or {}).get('target', -16.0), size=(1920, 1080), marker={})
    base = TREND if key.endswith('-trend') else PROD
    m = jload(f'{base}/state/{key}.video.json')
    if not m:
        raise FileNotFoundError(f'沒有影片 marker {base}/state/{key}.video.json')
    wd = f'{base}/out/{key}'; ren = m.get('renderer'); sty = m.get('style')
    if ren == 'redesign':
        hd = 'hf_rt' if sty == 'RT' else 'rd_' + {'RG': 'G'}.get(sty, (sty or 'RA')[1:])
    elif base == TREND:
        hd = 'hf'
    else:
        hd = {'opuscar': 'opus', 'theme': f's{sty}', 'hyperframes': 'hf', 'static': '.'}.get(ren, '.')
    return dict(base=base, wd=wd, video=m.get('video'), captions=os.path.normpath(f'{wd}/{hd}/captions.json'),
                target=loudness.TARGET, size=(1080, 1920), marker=m)


def narration_lines(key, loc):
    """畫面字幕應涵蓋的旁白：長片取 script.json、新趨勢取 meta.json（可能依時長刪過句），其餘取 lines.txt。"""
    if key.startswith('long-weekly-'):
        return (jload(f"{loc['wd']}/script.json") or {}).get('lines') or []
    if key.endswith('-trend'):
        return (jload(f"{loc['wd']}/meta.json") or {}).get('lines') or []
    try:
        return [l for l in open(f"{loc['wd']}/lines.txt", encoding='utf-8').read().split('\n') if l.strip()]
    except OSError:
        return []


def check_captions(add, cap, lines, duration):
    if not cap or not cap.get('cues'):
        add('FAIL', '字幕清單', '找不到本支影片的字幕清單（captions.json），無法檢查字幕'); return
    rows = [r for c in cap['cues'] for r in c['rows']]
    bad = [r for r in rows if subtext.has_punct(r)]
    add('FAIL' if bad else 'PASS', '字幕標點', f'{len(bad)} 行含標點：{bad[:3]}' if bad else f'{len(rows)} 行皆無標點')
    import narration
    junk = [r for r in rows if RESIDUE.search(r) or narration.has_code_noise(r)]
    add('FAIL' if junk else 'PASS', '字幕殘碼', f'{junk[:3]}' if junk else '無亂碼代碼／樣板殘留')
    if not lines:
        add('FAIL', '字幕截斷', '讀不到旁白稿，無法比對'); return
    want = subtext.bare(''.join(lines)); got = subtext.bare(''.join(rows))
    cut = [l[-12:] for l in lines if not re.search(r'[。？！?!]$', l.strip())]
    late = max(c['t'] + c['d'] for c in cap['cues']) - duration
    why = []
    if want != got:
        i = next((i for i, (a, b) in enumerate(zip(want, got)) if a != b), min(len(want), len(got)))
        why.append(f'字幕與旁白不符（旁白 {len(want)} 字、字幕 {len(got)} 字，第 {i} 字起「{want[i:i + 10]}」）')
    if cut:
        why.append(f'旁白句沒有收尾：{cut[:3]}')
    if late > 0.6:
        why.append(f'字幕超出片尾 {late:.1f} 秒')
    add('FAIL' if why else 'PASS', '字幕截斷', '；'.join(why) if why else f'{len(lines)} 句旁白完整上字幕')
    wide = [r for r in rows if len(subtext.bare(r)) > MAXROW_FAIL]
    if wide and duration and cap.get('rhythm') != 'long':
        add('WARN', '字幕行寬', f'超過 {MAXROW_FAIL} 字的行：{wide[:2]}')


CARD_RX = re.compile(r'<div class="(?:kwbig[^"]*|hk1|hk2|hkt|nkw|ask|ans)"[^>]*>(.*?)</div>', re.S)


def check_cards(add, page):
    """大字卡不帶標點（讀渲染用的 index.html；沒有這個檔的版型略過）。"""
    try: doc = open(page, encoding='utf-8').read()
    except OSError: return
    doc = doc.replace('<b>？</b>', '')   # 提問卡的裝飾問號圖示不是文字，否則會黏到第一行（2027-01-01 誤報）
    rows = [r.strip() for m in CARD_RX.findall(doc) for r in re.sub(r'<(?!br)[^>]*>', '', m).split('<br>')]
    rows = [r for r in rows if r and r != '？']
    if not rows: return
    bad = [r for r in rows if subtext.has_punct(r)]
    add('WARN' if bad else 'PASS', '大字卡標點', f'{len(bad)} 行含標點：{bad[:3]}' if bad else f'{len(rows)} 行皆無標點')


def frame(video, t, path):
    """抽一格存 jpg；回傳灰階起伏（全黑／全單色接近 0）。"""
    import loudness
    ff = loudness.ffmpeg()
    subprocess.run([ff, '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', video, '-frames:v', '1', '-vf', 'scale=540:-2', path], check=True, timeout=120)
    raw = subprocess.run([ff, '-v', 'error', '-i', path, '-vf', 'scale=54:96,format=gray', '-f', 'rawvideo', '-'], capture_output=True, check=True, timeout=60).stdout
    mean = sum(raw) / len(raw)
    return (sum((x - mean) ** 2 for x in raw) / len(raw)) ** 0.5


def inspect(key, outdir):
    res = []
    add = lambda s, k, m: res.append(dict(status=s, item=k, detail=m))
    loc = locate(key); v = loc['video']; info = dict(key=key, video=v)
    if not v or not os.path.exists(v):
        add('FAIL', '成品', f'影片檔不存在 {v}'); return res, info
    p = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'stream=codec_type,width,height', '-show_entries', 'format=duration', '-of', 'json', v],
                       capture_output=True, text=True, timeout=60, check=True)
    j = json.loads(p.stdout); dur = float(j['format']['duration'])
    vs = [s for s in j['streams'] if s['codec_type'] == 'video']; au = [s for s in j['streams'] if s['codec_type'] == 'audio']
    ok = vs and au and (vs[0]['width'], vs[0]['height']) == loc['size']
    add('PASS' if ok else 'FAIL', '成品', f"{vs[0]['width'] if vs else '?'}x{vs[0]['height'] if vs else '?'}、{dur:.1f}s、音訊 {len(au)} 軌")
    info['duration'] = round(dur, 2); info['sha256'] = hashlib.sha256(open(v, 'rb').read()).hexdigest()
    sha = loc['marker'].get('sha256')
    if sha and sha != info['sha256']:
        add('FAIL', '成品指紋', '影片與產製紀錄的 sha256 不符（發布後被改動或重產）')
    frames = {}
    for name, label, t in (('f0', '第 0 格', 0), ('mid', '中段', dur / 2), ('end', '結尾', max(0, dur - 0.15))):
        path = f'{outdir}/{key}_{name}.jpg'
        try:
            sd = frame(v, t, path); frames[name] = path
            add('PASS' if sd > 6 else 'FAIL', f'畫面 {label}', f'{t:.1f}s' + ('' if sd > 6 else '：幾乎全黑或單色'))
        except Exception as e:
            add('FAIL', f'畫面 {label}', f'抽幀失敗 {type(e).__name__}')
    info['frames'] = frames
    cap = jload(loc['captions'])
    if cap and os.path.getmtime(loc['captions']) > os.path.getmtime(v) + 5:
        cap = None; add('FAIL', '字幕清單', '字幕清單比影片新，不是這支成品的字幕')
    info['rhythm'] = (cap or {}).get('rhythm')
    check_captions(add, cap, narration_lines(key, loc), dur)
    check_cards(add, os.path.join(os.path.dirname(loc['captions']), 'index.html'))
    if info['rhythm'] == 'v1' and subtext.setting(f'{PROD}/config.json') == 'v2':
        add('WARN', '節奏', '設定為 v2 但本支退回 v1，見產線 log')
    try:
        import loudness
        i, tp = loudness.measure(v); info['lufs'], info['true_peak'] = i, tp
        bad = abs(i - loc['target']) > 1.0 or (tp is not None and tp > -1.0)
        add('FAIL' if bad else 'PASS', '響度', f"{i:.1f} LUFS（目標 {loc['target']:.0f}±1）、真峰值 {tp} dBFS（上限 -1）")
    except Exception as e:
        add('FAIL', '響度', f'量測失敗 {type(e).__name__}')
    mk = {n: f"{loc['base']}/state/{key}.{n}.json" for n in ('yt', 'ig', 'threads')}
    if key.startswith('long-weekly-'):
        mk = {'yt': f"{loc['wd']}/yt.json"}
    info['platform_markers'] = [n for n, f in mk.items() if os.path.exists(f)]   # 本機留下送出憑證的平台（FB 憑證在 hermes，由 verify_run 查）
    return res, info


def notify(text):
    """經 hermes 既有 Telegram 通知；主機取自產線 pipeline.py（不寫進 repo）。"""
    host = re.search(r"host='([^']+)'", open(f'{PROD}/pipeline.py', encoding='utf-8').read()).group(1)
    code = "import sys,os;sys.path.insert(0,os.path.expanduser('~/.hermes/scripts'));import fb_token_tool as t;t.tg(t.load_env(),sys.stdin.read())"
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', host, 'python3', '-c', '"' + code + '"'], input=text.encode(), capture_output=True, timeout=60)
    if r.returncode or b'WARN' in r.stdout:   # tg() 失敗只印 WARN 不丟例外
        raise RuntimeError('Telegram 送出失敗')


def main():
    key = next(a for a in sys.argv[1:] if not a.startswith('--'))
    day = re.search(r'\d{4}-\d{2}-\d{2}', key).group(0); outdir = f'{OUT}/{day}'; os.makedirs(outdir, exist_ok=True)
    try:
        res, info = inspect(key, outdir)
    except Exception as e:
        res, info = [dict(status='FAIL', item='檢視程式', detail=f'{type(e).__name__}: {str(e)[:200]}')], dict(key=key)
    fails = [r for r in res if r['status'] == 'FAIL']; warns = [r for r in res if r['status'] == 'WARN']
    rec = dict(info, checked_at=f'{datetime.datetime.now():%F %T}', result='FAIL' if fails else 'WARN' if warns else 'PASS', checks=res)
    old = jload(f'{outdir}/{key}.json') or {}
    sig = hashlib.sha256(json.dumps([(r['item'], r['detail']) for r in fails], ensure_ascii=False).encode()).hexdigest()[:16]
    rec['notified'] = old.get('notified')
    if fails and '--notify' in sys.argv and old.get('notified') != sig:
        try:
            notify(f'⚠️ 上架後檢視 {key}：{len(fails)} 項異常\n' + '\n'.join(f"• {r['item']}：{r['detail'][:120]}" for r in fails[:6]))
            rec['notified'] = sig
        except Exception as e:
            print(f'通知失敗 {type(e).__name__}: {e}', file=sys.stderr)
    json.dump(rec, open(f'{outdir}/{key}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    md = [f"# 上架後檢視 {key}｜{rec['result']}｜{rec['checked_at']}", '']
    md += [f"- {r['status']} **{r['item']}**：{r['detail']}" for r in res]
    md += [''] + [f'![{n}]({os.path.basename(p)})' for n, p in (info.get('frames') or {}).items()]
    open(f'{outdir}/{key}.md', 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    print(f"post_check {key}: {rec['result']}（FAIL {len(fails)}／WARN {len(warns)}）{outdir}/{key}.md")
    return 1 if fails else 0


def after_publish(key, log, alert):
    """發布流程呼叫：跑檢視並留痕。任何問題只記錄，絕不影響發布結果。"""
    try:
        r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'post_check.py'), key, '--notify'], capture_output=True, text=True, timeout=600)
        log((r.stdout + r.stderr).strip()[-300:])
        if r.returncode:
            alert(f'上架後檢視有異常（rc={r.returncode}），見 {OUT}')
    except Exception as e:
        try:
            alert(f'上架後檢視沒跑成 {type(e).__name__}: {e}')
        except Exception:
            pass


def summary(day, root=OUT):
    """某日檢視結果：{key: record}，供每日分析引用。"""
    out = {}
    try:
        for f in sorted(os.listdir(f'{root}/{day}')):
            if f.endswith('.json'):
                r = jload(f'{root}/{day}/{f}')
                if r:
                    out[r['key']] = r
    except OSError:
        pass
    return out


if __name__ == '__main__':
    sys.exit(main())
