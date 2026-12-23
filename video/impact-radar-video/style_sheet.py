#!/usr/bin/env python3
"""把多張 1080x1920 截圖拼成一張對照表。用法: style_sheet.py OUT.png COLS IMG..."""
import sys
from PIL import Image
out, cols, imgs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
w, h = 432, 768; rows = -(-len(imgs) // cols)
S = Image.new('RGB', (cols * w + (cols - 1) * 12, rows * h + (rows - 1) * 12), (255, 0, 255))
for i, f in enumerate(imgs): S.paste(Image.open(f).convert('RGB').resize((w, h)), ((i % cols) * (w + 12), (i // cols) * (h + 12)))
S.save(out)
