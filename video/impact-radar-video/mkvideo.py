#!/usr/bin/env python3 -I
"""合成 1080x1920 直式影片：hero 圖 + 逐句字幕 + BlueMagpie 旁白。
用法: mkvideo_bm.py LINES_TXT WAV_DIR HERO_PNG OUT_MP4 WORKDIR"""
import importlib.util as _iu, os as _os
_sp = _iu.spec_from_file_location('cli_guard', _os.path.expanduser('~/work/impact-radar-video/cli_guard.py')); _g = _iu.module_from_spec(_sp); _sp.loader.exec_module(_g)
if __name__ == '__main__': _g.guard(__doc__, pos=(5, 5))   # 2026-12-27 入口守門：--help 零副作用、未知參數不執行
import sys, wave, time, subprocess, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio_ffmpeg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import subtext as SUB
lines_f, wav_d, hero_f, out, wd = sys.argv[1:6]
os.makedirs(wd, exist_ok=True)
FF = imageio_ffmpeg.get_ffmpeg_exe()
FONT = os.path.expanduser('~/.local/share/fonts/NotoSansCJKtc-Regular.otf')
W, H, FPS, GAP = 1080, 1920, 10, 0.3
lines = [l.strip() for l in open(lines_f, encoding='utf-8') if l.strip()]
t0 = time.time()
# 1 音檔串接
pcm, durs = b'', []
sil = b'\0\0' * int(16000 * GAP)
for k in range(len(lines)):
    w = wave.open(f'{wav_d}/{k:04d}.wav'); assert w.getframerate() == 16000 and w.getnchannels() == 1
    d = w.readframes(w.getnframes()); pcm += d + sil; durs.append(len(d) / 2 / 16000 + GAP)
with wave.open(f'{wd}/all.wav', 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(pcm)
t1 = time.time()
# 2 字幕影格
hero = Image.open(hero_f).convert('RGB'); hero = hero.resize((W, round(hero.height * W / hero.width)))
# 全版背景：hero 圖 cover 放大填滿 1080x1920、模糊、壓暗；下方再蓋深色字幕底
_s = max(W / hero.width, H / hero.height); _b = Image.open(hero_f).convert('RGB'); _b = _b.resize((round(_b.width * H / _b.height), H)) if _b.width * H / _b.height >= W else _b.resize((W, round(_b.height * W / _b.width)))
_l, _t = (_b.width - W) // 2, (_b.height - H) // 2
BG = _b.crop((_l, _t, _l + W, _t + H)).filter(ImageFilter.GaussianBlur(45))
_g = Image.new('RGB', (1, H)); _hb = hero.height
for _y in range(H):
    _k = min(1, max(0, (_y - _hb) / (H - _hb))); _g.putpixel((0, _y), tuple(round(c0 + (c1 - c0) * _k) for c0, c1 in zip((92, 48, 190), (22, 16, 62))))
BG = Image.blend(_g.resize((W, H)), BG, 0.18)
fb, fs = ImageFont.truetype(FONT, 64), ImageFont.truetype(FONT, 40)
def wrap(d, text, maxw):
    # 先估行數，再平均切，避免孤字；盡量在標點處斷
    n = 1
    while d.textlength(text, font=fb) / n > maxw: n += 1
    if n == 1: return [text]
    target = len(text) / n; out, s = [], 0
    for i in range(1, n):
        c = round(s + target); best = c
        for j in range(max(s + 4, c - 4), min(len(text) - 3, c + 4) + 1):
            if text[j - 1] in '，、：；。？' : best = j; break
        out.append(text[s:best]); s = best
    out.append(text[s:]); return out
for k, t in enumerate(lines):
    im = BG.copy(); d = ImageDraw.Draw(im)
    im.paste(hero, (0, 0))  # hero 圖自帶「全球衝擊雷達」標頭，模板不再另加
    d.rectangle([0, hero.height, W, hero.height + 6], fill=(124, 58, 237))
    ls = wrap(d, t, W - 160); lh = 100; y = 985 + (3 - len(ls)) * lh // 2
    cy0, cy1 = 900, 1330
    card = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(card).rounded_rectangle([50, cy0, W - 50, cy1], 36, fill=(10, 8, 30, 175))
    im = Image.alpha_composite(im.convert('RGBA'), card).convert('RGB'); d = ImageDraw.Draw(im)
    for ln in map(SUB.clean, ls):
        d.text((W // 2, y), ln, font=fb, fill='white', anchor='ma', stroke_width=1, stroke_fill='white'); y += lh
    d.text((W // 2, 1790), '僅供資訊參考，非投資建議', font=fs, fill=(150, 150, 170), anchor='ma')
    im.save(f'{wd}/f{k:04d}.png')
_at = [sum(durs[:k]) for k in range(len(durs))]
SUB.write_captions(os.path.dirname(os.path.abspath(out)), lines, [(_at[k], durs[k], [SUB.clean(x) for x in wrap(ImageDraw.Draw(BG.copy()), t, W - 160)], k) for k, t in enumerate(lines)], 'v1', sum(durs))
t2 = time.time()
# 3 編碼
with open(f'{wd}/list.txt', 'w') as f:
    for k, dur in enumerate(durs): f.write(f"file 'f{k:04d}.png'\nduration {dur:.3f}\n")
    f.write(f"file 'f{len(durs)-1:04d}.png'\n")
subprocess.run([FF, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{wd}/list.txt', '-i', f'{wd}/all.wav',
    '-r', str(FPS), '-c:v', 'libx264', '-preset', 'medium', '-crf', '23', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart', out], check=True)
t3 = time.time()
print(f'audio_concat {t1-t0:.1f}s frames {t2-t1:.1f}s encode {t3-t2:.1f}s total {t3-t0:.1f}s audio {sum(durs):.1f}s')
