#!/usr/bin/env python3
"""版式試點 B「看板」（2026-12-27）：深藍格線底、橘色大數字、編號個股卡、章節籤、底部字幕帶、結尾回顧表＋追蹤 CTA。
同一素材（meta.lines＋wav＋04_final）對照現行 A 版（redesign.py）。**試點：不發布、不寫 state、產線不引用。**
用法: redesign_board.py WD DATE  → WD/rd_G/index.html ＋ WD/pilot_board.mp4（-16 LUFS）；失敗自動退 A 版並在結尾印出實際用的版式"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, flags={'--no-render'}, pos=(2, 2), pos_re=[None, r'\d{4}-\d{2}-\d{2}(-e\d)?'])
import os, sys, re, json, wave, shutil, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import hfvideo as HF, redesign as R, opusvideo as O, subtext as ST, retention as RT, narration

ASSETS = os.path.expanduser('~/work/impact-radar-video-hyperframes/assets')
GAP, W, HT, X0, WIDE = R.GAP, 1080, 1920, 60, 880
esc = R.esc
CHIPS = ['事件', '受益', '承壓', '時間軸', '回顧']


def reasons(final_text):
    """04_final 第一則事件的 名稱→理由第一個子句；超過 16 字就不顯示（不在詞中間截斷）。"""
    m = re.search(r'^I\.\s.*?(?=^II\.\s|\Z)', final_text, re.S | re.M)
    out = {}
    for line in (m.group(0) if m else '').splitlines():
        mm = re.match(r'\s*[•·]\s*(\S+?)\s+\d{4}\b.*?：(.+)$', line)
        if mm:
            first = re.split(r'[，。；]', mm.group(2))[0].strip()
            if first and len(first) <= 16:
                out[mm.group(1)] = first
    return out


STOP = {'同時', '此外', '另外', '因此', '目前', '可望', '影響', '相關', '我們', '以及', '其中', '反向來看'}


def keyword(line, txt, off, used=()):
    """本段的關鍵詞卡文字：先取本段、再取整句；不重複用過的詞、略過虛詞、不在詞中間截斷（中文 ≤8 字，英文專名整詞）。"""
    spans = []
    for a, b in HF.pick_kw(line, limit=6):
        tail = re.match(r'[零一二三四五六七八九\d]+', line[b:]) if line[b - 1] == '點' else None   # 七十二點＋三
        if tail:
            b += tail.end()
        if b - a <= 8 or HF.long_num(line[a:b]) or (line[a:b].isascii() and b - a <= 14):
            spans.append((a, line[a:b]))
    here = [w for i, w in spans if off <= i < off + len(txt)]
    whole = set(re.split(r'[，。；：、？！]', line))   # 只收完整子句：字幕段切出來的半句（「傳導路徑是客戶」）不上卡
    clauses = [c for c in re.split(r'[，。；：、？！]', txt) if 2 <= len(c) <= 8 and c in whole]
    words = [t for t in O.tokens(txt) if len(t) >= 3 and not re.search(r'[，。；：、]', t)]
    for cand in here + clauses + sorted(words, key=len, reverse=True) + [w for _, w in spans]:
        if cand not in STOP and cand not in used and not R.weak_word(cand):
            return cand
    if used: return used[-1]
    return R.card_word(line, txt, off)   # 退路同 A 版：完整詞組或完整子句，不硬切


RECAP_MIN = 5.0   # 回顧表至少停留秒數（旁白較短就在片尾補靜音）


def build(wd, date, outdir, lines=None, rank=None, rhythm='v1'):
    lines = lines or json.load(open(f'{wd}/meta.json', encoding='utf-8'))['lines']
    final_text = open(f'{wd}/04_final.txt', encoding='utf-8').read()
    roles = HF.split_roles(lines); codes = HF.stock_codes(final_text); why = reasons(final_text)
    narration.check_stocks(lines, final_text)
    ben, harm = (HF.names_of(lines[roles[x]]) if roles[x] is not None else [] for x in ('ben', 'harm'))
    os.makedirs(f'{outdir}/assets', exist_ok=True)
    pcm, durs, voice, gp = b'', [], [], ST.gaps(lines, rhythm)
    ins = []
    for k in range(len(lines)):
        w = wave.open(f'{wd}/wav/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
        d = w.readframes(w.getnframes()); x, add = R.ST.stretch(d, lines[k], rhythm); sec = len(x) / 2 / 16000 + gp[k]; voice.append(d); ins.append(add); pad = max(0.0, RECAP_MIN - sec) if k == roles['disc'] else 0.0
        pcm += x + b'\0\0' * int(16000 * (gp[k] + pad)); durs.append(sec + pad)
    with wave.open(f'{outdir}/assets/all.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
    for f in ('gsap.min.js', 'NotoSansCJKtc-Regular.otf'):
        shutil.copyfile(f'{ASSETS}/{f}', f'{outdir}/assets/{f}')
    starts = [sum(durs[:k]) for k in range(len(durs))]; total = sum(durs)
    tl = []; T = tl.append; stage = ''; subs = ''; used = []
    clip = lambda i, t0, dur, track, cls, body: f'<div class="{cls} clip" id="{i}" data-start="{t0:.3f}" data-duration="{dur:.3f}" data-track-index="{track}">{body}</div>'

    beats = []; cues = []; n = 0; tags = []
    for k, line in enumerate(lines):
        parts = [(p, R.ST.segments(p, ben + harm, rhythm)) for p in (RT.split_a(line) if k == roles['disc'] else RT.split_q(line)) if p]   # 問題／答案各自成段
        segs = [x for _, s in parts for x in s]; times = ST.timing(segs, durs[k] - gp[k], voice[k] if rhythm == 'v2' else None, ins[k])
        if rhythm == 'v2': times[-1] = (times[-1][0], durs[k] - times[-1][0])   # 停頓期間字幕與字卡留在畫面上（數字停留），不留白
        for s, (rel, share) in zip(segs, times):
            t0 = starts[k] + rel
            subs += clip(f'u{n}', t0, share, 5, 'sub', f'<p>{ST.html_rows(s)}</p>')
            if n: T(f'tl.fromTo("#u{n}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:0.18}},{t0:.2f});')   # 第 0 格要完整可讀
            cues.append((t0, share, ST.show(s), k)); n += 1
        vb, at = [], 0
        for part, ps in parts:
            tag = 'q' if part.startswith(RT.ASKS) else 'a' if k == roles['disc'] and part == RT.split_a(line)[0] else ''
            one = bool(tag) or k in (roles['hook'], roles['ben'], roles['harm'], roles['disc'])
            sub_t = times[at:at + len(ps)]; at += len(ps)
            got = ST.beats(ps, sub_t, one) if rhythm == 'v2' else [(rel, share, ''.join(s), None) for s, (rel, share) in zip(ps, sub_t)]
            vb += [b + (tag,) for b in got]
        off = 0
        for rel, share, txt, num, tag in vb:
            beats.append((starts[k] + rel, share, k, txt, off, num)); tags.append(tag); off += len(txt)
    ST.write_captions(outdir, lines, cues, rhythm, total)

    def cards(names, role, bid, t0, dur):
        compact = len(names) > 3
        out = ''
        for j, name in enumerate(names):
            reason = '' if compact else why.get(name, '')
            out += (f'<div class="stk {role}" id="{bid}c{j}"><i class="bdg">{j + 1}</i><div class="body"><div class="row"><span class="nm">{esc(name)}</span>'
                    f'<span class="cd">{esc(codes.get(name, ""))}</span></div>{f"<div class=rs>{esc(reason)}</div>" if reason else ""}</div></div>')
            T(f'tl.fromTo("#{bid}c{j}",{{opacity:0,x:-70}},{{opacity:1,x:0,duration:0.3,ease:"back.out(1.4)"}},{t0 + 0.12 + j * min(0.8, dur / (len(names) + 1)):.2f});')
        title = '▲ 受益股' if role == 'ben' else '▼ 承壓股'
        head = f'<div class="lt {role}">{title}<small>編號非排名</small></div>'
        return f'{head}<div class="stks{" two" if compact else ""}">{out}</div>'

    def recap(bid):
        cta = lambda what: f'<div class="cta" id="{bid}cta"><b>追蹤・訂閱</b><span>{what}</span></div>'
        if not (ben or harm):   # 沒有個股：回顧事件標題，不放受益／承壓欄
            return f'<div class="rt">本集回顧</div><div class="rhead">{"<br>".join(map(esc, R.wrap_head(narration.first_event(final_text).splitlines()[0].split(". ", 1)[1], (), 13)))}</div>' + cta('每天早上看台股焦點')
        col = lambda names, role, title: (f'<div class="col {role}"><h3>{title}</h3>' + ''.join(
            f'<div class="rr"><span class="nm">{esc(x)}</span><span class="cd">{esc(codes.get(x, ""))}</span></div>' for x in names) + '</div>')
        many = max(len(ben), len(harm)) > 3; stack = max(map(len, ben + harm), default=0) > 6   # 檔數多或名稱長：省掉重複標題（章節籤已標「回顧」）、行距收緊
        return (('' if many or stack else '<div class="rt">本集回顧</div>') + f'<div class="rc{" many" if many or stack else ""}{" stack" if stack else ""}">{col(ben, "ben", "▲ 受益") if ben else ""}{col(harm, "harm", "▼ 承壓") if harm else ""}</div>'
                + cta('每天早上看受益受害名單'))

    disc_at = starts[roles['disc']]
    # 舞台畫面：相鄰字幕段內容相同就併成一個畫面（避免同一張卡反覆淡入淡出）
    scenes = []
    for (t0, dur, k, txt, off, num), tag in zip(beats, tags):
        kw = None
        if not tag and k != roles['hook'] and k in roles['sums']:
            kw = num or keyword(RT.split_q(lines[k])[0], txt, off, used); used.append(kw)
        key = (tag, k) if tag else ('line', k) if not kw or (rank and k == roles['sums'][0]) else ('kw', kw)
        if scenes and scenes[-1]['key'] == key:
            scenes[-1]['dur'] = t0 + dur - scenes[-1]['t0']
        else:
            scenes.append(dict(key=key, t0=t0, dur=dur, k=k, kw=kw, num=num))
    pace = RT.enabled()
    for i, sc in enumerate(scenes):
        t0, dur, k = sc['t0'], sc['dur'], sc['k']
        bid = f'b{i}'
        if sc['key'][0] == 'q':
            role, inner = 'sum', f'<div class="proj"><div class="ask">{"<br>".join(map(esc, R.wrap_head(RT.split_q(lines[k])[1].split("？")[0] + "？", (), 9)))}</div></div>'
        elif sc['key'][0] == 'a':
            body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，?', '', RT.split_a(lines[k])[0]).rstrip('。')
            role, inner = 'sum', f'<div class="proj"><div class="ask">{"<br>".join(map(esc, R.wrap_head(body, (), 11)))}</div></div>'
        elif k == roles['hook']:
            a, b = (lines[k].split('，', 1) + [''])[:2]
            fs = max(84, min(100, int(WIDE / (1.04 * max([len(x) for x in R.wrap_head(a + '，', ben + harm) + R.wrap_head(b, ben + harm)] or [1])))))
            head_html = '<br>'.join(map(esc, R.wrap_head(a + ('，' if b else ''), ben + harm)))
            tail_html = '<br>'.join(map(esc, R.wrap_head(b, ben + harm)))
            tall = head_html.count('<br>') + tail_html.count('<br>') >= 1   # 主標三行以上：大數字縮小讓位
            n_lines = sum(h.count('<br>') + 1 for h in (head_html, tail_html) if h)
            if n_lines >= 4:   # 2026-12-29：四行以上會超出 740px 舞台、蓋住分頁列與字幕帶 → 大數字改單列，字級隨行數設上限
                tall, fs = 'row', min(fs, int(540 / (1.28 * n_lines)))
            role, inner = 'hook', (f'<div class="hk1" style="font-size:{fs}px">{head_html}</div><div class="hk2" style="font-size:{fs}px">{tail_html}</div>'
                                   + (f'<div class="nums{" row" if tall == "row" else " tall" if tall else ""}">' + ''.join(f'<div class="n {c}"><b>{len(v)}</b><span>檔{w}</span></div>' for c, v, w in (('ben', ben, '受益 ▲'), ('harm', harm, '承壓 ▼')) if v) + '</div>' if ben or harm else ''))
        elif k in (roles['ben'], roles['harm']):
            role = 'ben' if k == roles['ben'] else 'harm'
            inner = cards(HF.names_of(lines[k]), role, bid, t0, dur)
        elif k in roles['hz']:
            role, cur = 'hz', roles['hz'].index(k)
            body = re.sub(r'^(短期一週內|一到三個月|三個月以上)，?', '', lines[k])
            nodes = [('短期', '1 週內'), ('中期', '1–3 個月'), ('長期', '3 個月以上')]
            cur = {'短期': 0, '中期': 1, '長期': 2}[R.hz_tag(lines, roles['hz'], k)]
            inner = ''.join(f'<div class="node{" on" if j == cur else ""}"><div class="when"><b>{a}</b><span>{b}</span></div>'
                            + (f'<div class="nkw">{esc((rhythm == "v2" and ST.numbers(body)) or keyword(body, body, 0))}</div>' if j == cur else '') + '</div>' for j, (a, b) in enumerate(nodes))
        elif k == roles['disc']:
            role, inner = 'recap', recap(bid)
            dur = total - t0   # 回顧表留到片尾
        else:
            if rank and k == roles['sums'][0]:   # 排行型：第一句摘要用排行板（數字出自核准定稿）
                rows = ''.join(f'<div class="rk{" top" if j == 0 else ""}"><i>{j + 1}</i><span class="nm">{esc(x["name"])}</span><b>{esc(x["value"])}</b></div>' for j, x in enumerate(rank['rows']))
                many = len(rank['rows']) > 3   # 2026-12-28：超過 3 列改用加高區並收掉結論條，否則會壓到章節籤與字幕帶
                two = len(rank['rows']) > 6   # 超過 6 列單欄放不下：兩欄直排（先左欄由上往下），名稱與數值上下兩行
                if two:
                    rows = f'<div class="grid" style="grid-template-rows:repeat({(len(rank["rows"]) + 1) // 2},auto)">' + ''.join(
                        f'<div class="rk{" top" if j == 0 else ""}"><i>{j + 1}</i><div class="cell"><span class="nm">{esc(x["name"])}</span><b>{esc(x["value"])}</b></div></div>' for j, x in enumerate(rank['rows'])) + '</div>'
                role, inner = 'many' if many else 'sum', f'<div class="rank{" two" if two else ""}"><div class="tag">{esc(rank["title"])}</div>{rows}<div class="note">{esc(rank["note"])}</div></div>'
            else:
                role, inner = 'sum', f'<div class="proj"><div class="tag">事件重點</div><div class="kwbig{" num" if sc["num"] else ""}" style="font-size:{ST.numsize(sc["kw"], 780)}px;white-space:nowrap">{esc(sc["kw"])}</div></div>'
        if pace:
            if role in ('ben', 'harm'):
                tl.extend(RT.spotlight([f'{bid}c{j}' for j in range(len(HF.names_of(lines[k])))], t0, dur, '#ff8a1f'))
            else:
                sel, on, off = {'hook': (f'#{bid} .hk2', ('#ff8a1f', '#0a1630'), ('transparent', '#ff8a1f')),
                                'hz': (f'#{bid} .node.on', ('#2b4683', '#ffffff'), ('#10214a', '#ffffff')),
                                'recap': (f'#{bid} .cta', ('#ffffff', '#0a1630'), ('#ff8a1f', '#0a1630')),
                                'sum': (f'#{bid} .proj', ('#2b4683', '#ffffff'), ('#10214a', '#ffffff')),
                                'many': (f'#{bid} .rank', ('#2b4683', '#ffffff'), ('transparent', '#ffffff'))}[role]
                tl.extend(RT.flip(sel, t0, dur, on, off))
                if role in ('sum', 'hz'):
                    html_dots, tw = RT.dots(bid, t0, dur); inner += html_dots; tl.extend(tw)
        stage += clip(bid, t0, dur, 2, f'beat {role}', f'<div class="bi" id="{bid}i">{inner}</div>')
        if role != 'hook':
            T(f'tl.set("#strip",{{opacity:{1 if role in ("sum", "hz") else 0}}},{t0:.2f});')
        T(f'tl.fromTo("#{bid}i",{{opacity:{0 if i else 1},y:{36 if i else 0}}},{{opacity:1,y:0,duration:0.28,ease:"power2.out"}},{t0:.2f});')   # 首畫面第 0 格即完整
        if role == 'sum' and sc['num']:
            T(f'tl.fromTo("#{bid} .num",{{scale:1.35}},{{scale:1,duration:0.4,ease:"back.out(2)"}},{t0:.2f});')   # 數字重拍
        if role != 'recap':
            T(f'tl.to("#{bid}i",{{opacity:0,duration:0.14}},{t0 + dur - 0.16:.2f});')
        if dur > 3.6 and role not in ('hook', 'recap'):
            T(f'tl.to("#{bid}i",{{scale:0.97,duration:{dur / 2:.2f},ease:"sine.inOut",yoyo:true,repeat:1}},{t0 + 0.3:.2f});')

    # 章節籤：目前章節亮橘
    at = [0] + [None if roles[x] is None else starts[roles[x]] for x in ('ben', 'harm')] + [starts[roles['hz'][0]], disc_at]
    shown = [(c, t) for c, t in zip(CHIPS, at) if t is not None]; marks = [t for _, t in shown] + [total]
    chips = ''.join(f'<span class="chip" id="ch{j}">{c}</span>' for j, (c, _) in enumerate(shown))
    for j in range(len(shown)):
        T(f'tl.set("#ch{j}",{{backgroundColor:"#ff8a1f",color:"#0a1630"}},{marks[j]:.2f});')
        if j < len(shown) - 1:
            T(f'tl.set("#ch{j}",{{backgroundColor:"#16284d",color:"#c7d2e8"}},{marks[j + 1]:.2f});')
    hk_end = durs[0]
    srows = ST.rows_of(lines[roles["hook"]], ben + harm, 13); small = len(srows) > 2   # 三行以上的結論條會被下方卡片蓋住：併兩行＋小字
    if small:   # 併成兩行：挑較長那行最短的切點
        srows = min((['　'.join(srows[:i]), '　'.join(srows[i:])] for i in range(1, len(srows))), key=lambda r: max(map(len, r)))
    strip = clip('strip', hk_end, max(0.1, disc_at - hk_end), 3, 'strip small' if small else 'strip', f'<b>結論</b><span>{ST.html_rows(srows)}</span>')
    T(f'tl.fromTo("#bar",{{width:"0%"}},{{width:"100%",duration:{total:.2f},ease:"none"}},0);')

    css = RT.DOTS_CSS + f'''
@font-face{{font-family:"NotoTC";src:url("assets/NotoSansCJKtc-Regular.otf");}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{HT}px;overflow:hidden;background:#0a1630;color:#fff;font-family:"NotoTC","Noto Sans CJK TC",sans-serif}}
#root{{position:relative;width:{W}px;height:{HT}px;overflow:hidden;background-color:#0a1630;
 background-image:linear-gradient(rgba(120,160,230,.13) 2px,transparent 2px),linear-gradient(90deg,rgba(120,160,230,.13) 2px,transparent 2px);background-size:72px 72px}}
#top,#bar,#chips,.strip,.beat,.sub,#foot{{position:absolute;left:{X0}px;width:{WIDE}px}}
#top{{top:250px;height:64px;display:flex;justify-content:space-between;align-items:center;font-size:46px;font-weight:700;color:#ff8a1f}}#top .d{{color:#c7d2e8;font-weight:400}}
#bar{{top:318px;height:8px;background:#ff8a1f;border-radius:4px}}
#chips{{top:340px;display:flex;justify-content:space-between}}
.chip{{font-size:46px;font-weight:700;padding:4px 18px;border-radius:12px;background:#16284d;color:#c7d2e8;white-space:nowrap}}
.strip{{top:432px;padding:14px 22px;border:3px solid #ff8a1f;border-radius:14px;background:#10214a;font-size:52px;font-weight:700;line-height:1.3;display:flex;gap:18px;align-items:center;opacity:0}}
.strip b{{flex:none;font-size:46px;color:#ff8a1f}}
.strip.small{{font-size:40px;padding:10px 18px}}
.beat{{top:610px;height:540px;display:flex;align-items:center}}.beat .bi{{width:100%;opacity:0}}
.beat.hook{{top:420px;height:740px}}.beat.recap,.beat.ben,.beat.harm{{top:420px;height:740px}}
.hk1,.hk2{{white-space:nowrap;font-weight:700;line-height:1.28}}.hk2{{color:#ff8a1f}}
.nums{{display:flex;gap:28px;margin-top:44px}}.n{{flex:1;background:#10214a;border:3px solid #2b4683;border-top:14px solid;border-radius:20px;padding:10px 20px 22px;text-align:center}}
.nums.tall{{margin-top:24px}}.nums.tall .n b{{font-size:160px}}
.nums.row{{margin-top:20px}}.nums.row .n{{padding:4px 12px 8px;display:flex;justify-content:center;align-items:baseline;gap:18px;white-space:nowrap}}.nums.row .n b{{font-size:130px}}.nums.row .n span{{font-size:52px}}
.n b{{display:block;font-size:220px;line-height:1.05;color:#ff8a1f}}.n span{{font-size:60px;font-weight:700}}.n.ben{{border-top-color:#22c55e}}.n.harm{{border-top-color:#ff5a4f}}
.rhead{{font-size:72px;font-weight:700;line-height:1.35;text-align:center;margin:24px 0 36px}}
.lt{{font-size:64px;font-weight:700;margin-bottom:12px;display:flex;justify-content:space-between;align-items:baseline}}.lt small{{font-size:46px;font-weight:400;color:#c7d2e8}}.lt.ben{{color:#4ade80}}.lt.harm{{color:#ff7b72}}
.stks{{display:flex;flex-direction:column;gap:14px}}.stks.two{{flex-direction:row;flex-wrap:wrap}}
.stk{{display:flex;align-items:center;gap:22px;background:#10214a;border:3px solid #2b4683;border-left:16px solid;border-radius:16px;padding:10px 22px;min-height:142px;opacity:0;white-space:nowrap}}
.stk.ben{{border-left-color:#22c55e}}.stk.harm{{border-left-color:#ff5a4f}}
.bdg{{flex:none;font-style:normal;width:76px;height:76px;border-radius:38px;background:#ff8a1f;color:#0a1630;font-size:52px;font-weight:700;display:flex;align-items:center;justify-content:center}}
.stk .body{{flex:1;min-width:0}}.stk .row{{display:flex;justify-content:space-between;align-items:baseline}}.stk .nm{{font-size:68px;font-weight:700}}.stk .cd{{font-size:52px;color:#ffb366}}
.stk .rs{{font-size:45px;color:#c7d2e8;line-height:1.3}}
.stks.two .stk{{width:433px;padding:8px 14px;gap:14px}}.stks.two .row{{display:block}}.stks.two .nm{{display:block;font-size:62px;line-height:1.2}}.stks.two .cd{{font-size:46px}}
.proj{{background:#10214a;border:3px solid #2b4683;border-radius:24px;padding:30px 36px 44px;text-align:center}}
.tag{{display:inline-block;font-size:48px;font-weight:700;color:#0a1630;background:#ff8a1f;border-radius:10px;padding:2px 24px;margin-bottom:18px}}
.kwbig{{font-size:132px;font-weight:700;color:#ff8a1f;line-height:1.25}}
.ask{{font-size:72px;font-weight:700;line-height:1.3;white-space:nowrap}}.note2{{font-size:52px;color:#ff8a1f;margin-top:18px}}
.rank{{text-align:center}}.rk{{display:flex;align-items:center;gap:20px;background:#10214a;border:3px solid #2b4683;border-radius:18px;padding:14px 24px;margin-bottom:14px;white-space:nowrap}}.rk.top{{border-color:#ff8a1f}}
.rk i{{font-style:normal;width:84px;height:84px;border-radius:42px;background:#2b4683;color:#fff;font-size:56px;font-weight:700;display:flex;align-items:center;justify-content:center}}.rk.top i{{background:#ff8a1f;color:#0a1630}}
.rk .nm{{font-size:64px;font-weight:700}}.rk b{{flex:1;text-align:right;font-size:76px;color:#ff8a1f}}.rank .note{{font-size:46px;color:#c7d2e8}}
.beat.many{{top:428px;height:736px}}.many .tag{{margin-bottom:6px}}.many .rk{{padding:0 20px;margin-bottom:6px}}.many .rk i{{width:64px;height:64px;border-radius:32px;font-size:44px}}.many .rk .nm{{font-size:54px}}.many .rk b{{font-size:60px}}.many .rank .note{{font-size:42px}}
.rank.two .grid{{display:grid;grid-auto-flow:column;grid-template-columns:1fr 1fr;gap:8px 14px;margin-bottom:2px}}.rank.two .rk{{margin:0;padding:2px 12px;gap:14px}}.rank.two .cell{{flex:1;text-align:left;line-height:1.05}}.rank.two .nm{{display:block;font-size:42px}}.rank.two .cell b{{display:block;text-align:left;font-size:46px}}.rank.two .tag{{margin-bottom:8px}}
.node{{border-left:14px solid #2b4683;padding:12px 30px;margin-bottom:14px;background:#10214a;border-radius:0 16px 16px 0}}.node.on{{border-left-color:#ff8a1f}}
.when b{{font-size:64px;color:#c7d2e8}}.when span{{font-size:50px;margin-left:24px;color:#c7d2e8}}.node.on .when b{{color:#ff8a1f}}.node.on .when span{{color:#fff}}.nkw{{font-size:88px;font-weight:700;line-height:1.25}}
.rt{{font-size:72px;font-weight:700;color:#ff8a1f;margin-bottom:12px}}.rc{{display:flex;gap:20px;align-items:stretch}}
.col{{flex:1;background:#10214a;border:3px solid #2b4683;border-radius:16px;padding:10px 16px}}.col h3{{font-size:52px;border-bottom:3px solid #2b4683;margin-bottom:6px;padding-bottom:4px}}
.col.ben h3{{color:#4ade80}}.col.harm h3{{color:#ff7b72}}.rr{{display:flex;justify-content:space-between;align-items:baseline;line-height:1.55;white-space:nowrap}}.rr .nm{{font-size:56px;font-weight:700}}.rr .cd{{font-size:46px;color:#ffb366}}
.rc.many .rr{{line-height:1.25}}.rc.stack{{flex-direction:column;gap:12px}}
.cta{{margin-top:22px;background:#ff8a1f;color:#0a1630;border-radius:20px;text-align:center;padding:10px}}.cta b{{display:block;font-size:72px}}.cta span{{font-size:48px;font-weight:700}}
.sub{{top:1170px;height:220px;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,.92);border-top:6px solid #ff8a1f}}
.sub p{{white-space:nowrap;font-size:64px;font-weight:700;line-height:1.36;text-align:center}}
#foot{{top:{R.FOOT['top']}px;text-align:center;font-size:{R.FOOT['size']}px;color:#e2e8f0}}
'''
    doc = f'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>board {date}</title><style>{css}</style></head>
<body>
<div id="root" data-composition-id="root" data-width="{W}" data-height="{HT}" data-start="0" data-duration="{total:.3f}" data-fps="30">
<div id="top"><span>全球衝擊雷達</span><span class="d">{date[:10]}</span></div><div id="bar"></div><div id="chips">{chips}</div>
{strip}{stage}{subs}
<div id="foot">AI 彙整與合成語音・僅供參考非投資建議</div>
<audio id="nar" src="assets/all.wav" data-start="0" data-duration="{total:.3f}" data-track-index="0" data-volume="1"></audio>
</div>
<script src="assets/gsap.min.js"></script>
<script>
const tl = gsap.timeline({{paused:true}});
{chr(10).join(tl)}
window.__timelines = window.__timelines || {{}};
window.__timelines["root"] = tl;
</script></body></html>'''
    open(f'{outdir}/index.html', 'w', encoding='utf-8').write(doc)
    return total


def produce(wd, lines, date, out, rank=None):
    """B 版建置→渲染→-16 LUFS→成品驗證；節奏 v2 失敗先退 v1，仍失敗丟例外（由呼叫端退 A）。"""
    return ST.attempt(lambda rhythm: _produce(wd, lines, date, out, rank, rhythm))


def _produce(wd, lines, date, out, rank, rhythm):
    import pipeline as P
    hd = f'{wd}/rd_G'
    if os.path.isdir(hd):
        os.rename(hd, f'{hd}.old-{int(time.time())}')
    total = build(wd, date, hd, lines=lines, rank=rank, rhythm=rhythm)
    raw = R.render(wd, date, 'G', hd); tmp = f'{wd}/video_rdG.final.mp4'
    R.loud16(raw, tmp); bad = P.hf_validate(tmp, total)
    if bad:
        raise RuntimeError(f'成品驗證不過: {bad}')
    os.replace(tmp, out)
    return total


def make(wd, lines, date, out):
    """B 版 → 失敗（建置、渲染、響度或成品驗證任一步）就退 A 版。回傳實際使用的版式 'board'／'A'。"""
    try:
        produce(wd, lines, date, out)
        return 'board'
    except Exception as e:
        print(f'[board] B 版失敗，退回 A 版：{type(e).__name__}: {str(e)[:200]}', flush=True)
        R.make(wd, lines, date, out, 'A')
        return 'A'


if __name__ == '__main__':
    wd = os.path.abspath(sys.argv[1]); date = sys.argv[2]
    if '--no-render' in sys.argv:
        print(f'總長 {build(wd, date, f"{wd}/rd_G"):.1f}s')
    else:
        t = time.time(); used = make(wd, None or json.load(open(f'{wd}/meta.json', encoding='utf-8'))['lines'], date, f'{wd}/pilot_board.mp4')
        print(f'版式 {used}，{time.time() - t:.0f}s，{wd}/pilot_board.mp4')
