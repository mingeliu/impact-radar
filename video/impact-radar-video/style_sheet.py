#!/usr/bin/env python3
"""把多張 1080x1920 截圖拼成一張對照表。用法: style_sheet.py OUT.png COLS IMG..."""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(3, 999))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys
from PIL import Image
out, cols, imgs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
w, h = 432, 768; rows = -(-len(imgs) // cols)
S = Image.new('RGB', (cols * w + (cols - 1) * 12, rows * h + (rows - 1) * 12), (255, 0, 255))
for i, f in enumerate(imgs): S.paste(Image.open(f).convert('RGB').resize((w, h)), ((i % cols) * (w + 12), (i // cols) * (h + 12)))
S.save(out)
