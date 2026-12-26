#!/usr/bin/env python3
"""命令列入口守門（2026-12-27）：--help／-h／help 只印說明、零副作用；未知旗標、位置參數數量或格式不符一律印說明並以 exit 2 結束，絕不往下執行。
起因：對 trend_video_daily.py 用 --help 時旗標被忽略，實際跑了當日發布流程（所幸 marker 全命中而未重複發布）。
用法（置於腳本最前面、任何副作用之前，且只在直接執行時）：
    if __name__ == '__main__': <載入本模組>.guard(__doc__, flags={'--publish'}, value_flags={'--stop-after'}, pos=(1, 1), pos_re=[DATE])
發布類動作仍須明確旗標＋環境確認變數（FB_VIDEO_CONFIRM／IG_CONFIRM／SOCIAL_CONFIRM／THREADS_REPLY_CONFIRM），守門只負責「不誤觸發」。"""
import sys, re
DATE = r'\d{4}-\d{2}-\d{2}(-e\d+|-trend)?'
def _die(msg, doc, code=2):
    print(msg, file=sys.stderr); print((doc or '（此腳本沒有說明文字）').strip(), file=(sys.stdout if code == 0 else sys.stderr)); raise SystemExit(code)
def guard(doc, flags=(), value_flags=(), pos=(0, 0), pos_re=None, first_in=None):
    args = sys.argv[1:]
    if any(a in ('-h', '--help', 'help') for a in args):
        print((doc or '（此腳本沒有說明文字）').strip()); raise SystemExit(0)
    positional = []; i = 0
    while i < len(args):
        a = args[i]
        if a in value_flags:
            if i + 1 >= len(args): _die(f'旗標 {a} 缺少值', doc)
            i += 2; continue
        if a.startswith('-') and len(a) > 1:
            if a not in flags: _die(f'未知旗標 {a}（不執行任何動作）', doc)
            i += 1; continue
        positional.append(a); i += 1
    lo, hi = pos
    if not (lo <= len(positional) <= hi): _die(f'位置參數數量 {len(positional)} 不符（需要 {lo}–{hi} 個；不執行任何動作）', doc)
    for k, rx in enumerate(pos_re or []):
        if rx and k < len(positional) and not re.fullmatch(rx, positional[k]): _die(f'第 {k + 1} 個參數 {positional[k]!r} 格式不符（需符合 {rx}；不執行任何動作）', doc)
    if first_in and positional and positional[0] not in first_in: _die(f'第 1 個參數須為 {sorted(first_in)} 之一', doc)
    return positional
