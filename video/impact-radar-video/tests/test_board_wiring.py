"""看板版接線（2026-12-27）：真正的 pipeline.produce，配音／渲染／響度用假函式，寫在暫存目錄，不碰正式 state。python3 tests/test_board_wiring.py"""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import pipeline as P, narration, loudness, redesign, redesign_board
report = json.load(open(os.path.expanduser('~/work/repos/impact-radar/video/hermes/event-selection/manual_events.json'), encoding='utf-8'))[0]['report']
text = 'I. ' + report + '\n'
P.alert = lambda k, m: None
P.synth_fixed = lambda lines, wd: lines
loudness.normalize = lambda p, t=None: (0, 0)
ok_render = lambda wd, lines, date, out, *a: open(out, 'wb').write(b'x')


def boom(*a, **k):
    raise RuntimeError('注入故障')


def run(date, board, plain=ok_render, body=text):
    tmp = tempfile.mkdtemp(); os.makedirs(f'{tmp}/state'); os.makedirs(f'{tmp}/logs'); open(f'{tmp}/hero.png', 'wb').write(b'x')
    P.HERE = tmp; redesign_board.produce, redesign.make = board, plain
    P.CFG['voice_fix'] = True
    assert P.produce(date, 1, body, f'{tmp}/hero.png', False)
    m = json.load(open(f'{tmp}/state/{date}.video.json')); P.HERE = HERE; shutil.rmtree(tmp)
    return m['renderer'], m['style'], m['style_selected']


assert run('2026-12-28', ok_render) == ('redesign', 'RG', 'RG'), '指定題目走 B'
assert run('2026-12-28', boom) == ('redesign', 'RA', 'RG'), 'B 失敗退 A，layout 記實際版式'
assert run('2026-12-29', ok_render) == ('redesign', 'RA', 'RA'), '非指定日期走 A'
assert run('2026-12-28', ok_render, body=text.replace('美國向台灣買', '別的題目')) == ('redesign', 'RA', 'RA'), '標題不符走 A'
print('OK 4 情境')
