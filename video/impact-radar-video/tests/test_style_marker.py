#!/usr/bin/env python3
"""produce() 的 marker 記錄測試：暫存目錄＋替身（不配音、不渲染、不寫正式 state）。"""
import json, os, sys, shutil, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import pipeline as P, narration, loudness
tmp = tempfile.mkdtemp(); os.makedirs(f'{tmp}/state'); P.HERE = tmp
P.log = lambda *a, **k: None; P.alert = lambda *a: None; loudness.normalize = lambda p: (-24, -24)
P.synth_fixed = P.synth = lambda lines, wd: lines
text = open(f'{HERE}/tests/sample_twrel_final.txt', encoding='utf-8').read()
open(f'{tmp}/hero.png', 'wb').write(b'x'); fail = 0
def fake(result):
    def f(wd, lines, hero, date, out, style='01', rank=None): open(out, 'wb').write(b'v'); f.style = style; return result
    return f
# (config, 是否看板題, 替身回傳, style_selected, marker.style, marker.renderer)
ROT = dict(layout_mode=None)                          # 移除 layout_mode＝回到風格輪替／指定
NEW = dict(layout_mode='redesign', layout_morning='RA')   # 2026-12-26 起現行：固定版式 RA
CASES = [(ROT, False, 'opuscar', '01', '01', 'opuscar'),
         (dict(ROT, style_fixed='07'), False, 'theme', '07', '07', 'theme'),
         (dict(ROT, style_fixed='07'), False, 'opuscar', '07', '01', 'opuscar'),
         (dict(ROT, style_fixed='07'), False, 'static', '07', None, 'static'),
         (NEW, False, 'redesign', 'RA', 'RA', 'redesign'),
         (NEW, False, 'opuscar', 'RA', '01', 'opuscar'),
         (NEW, False, 'static', 'RA', None, 'static'),
         (NEW, True, 'board', 'RG', 'RG', 'redesign'),
         (NEW, True, 'redesign', 'RG', 'RA', 'redesign')]     # 看板版失敗退回 A
for i, (cfg, board, renderer, sel, used, marked) in enumerate(CASES):
    P.CFG.update(style_fixed=None, style_rotation=False); P.CFG.update(cfg); P.make_video = fake(renderer)
    P.board_for = lambda key, title, board=board: {'rank': None} if board else None
    d = f'2027-01-0{i + 1}'; ok = P.produce(d, 1, text, f'{tmp}/hero.png', False)
    m = json.load(open(f'{tmp}/state/{d}.video.json')) if ok else {}
    got = (ok, m.get('renderer'), m.get('style_selected'), m.get('style'), getattr(P.make_video, 'style', None))
    good = got == (True, marked, sel, used, sel); fail += not good; print('PASS' if good else 'FAIL', renderer, sel, got)
shutil.rmtree(tmp); print('失敗', fail); sys.exit(1 if fail else 0)
