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
    def f(wd, lines, hero, date, out, style='01'): open(out, 'wb').write(b'v'); f.style = style; return result
    return f
CASES = [({}, 'opuscar', '01', '01'), (dict(style_fixed='07'), 'theme', '07', '07'), (dict(style_fixed='07'), 'opuscar', '07', '01'), (dict(style_fixed='07'), 'static', '07', None)]
for i, (cfg, renderer, sel, used) in enumerate(CASES):
    P.CFG.update(style_fixed=None, style_rotation=False); P.CFG.update(cfg); P.make_video = fake(renderer)
    d = f'2027-01-0{i + 1}'; ok = P.produce(d, 1, text, f'{tmp}/hero.png', False)
    m = json.load(open(f'{tmp}/state/{d}.video.json')) if ok else {}
    got = (ok, m.get('renderer'), m.get('style_selected'), m.get('style'), P.make_video.style)
    good = got == (True, renderer, sel, used, sel); fail += not good; print('PASS' if good else 'FAIL', cfg, got)
shutil.rmtree(tmp); print('失敗', fail); sys.exit(1 if fail else 0)
