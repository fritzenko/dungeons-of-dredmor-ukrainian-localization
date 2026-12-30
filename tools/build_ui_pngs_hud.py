import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

BACKUP = 'localization_ua/backup'
OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_CONSTAN_B = r'C:\Windows\Fonts\constanb.ttf'
FONT_TAHOMA = r'C:\Windows\Fonts\tahoma.ttf'

def open_orig(rel):
    b = os.path.join(BACKUP, rel)
    return Image.open(b if os.path.exists(b) else rel)

def save_ua_png(rel, im):
    orig = open_orig(rel)
    out = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.convert(orig.mode).save(out)

def fit_font(font_path, text, max_w, max_h, start_size=14, min_size=8):
    for sz in range(start_size, min_size - 1, -1):
        f = ImageFont.truetype(font_path, sz)
        d = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
        bb = d.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return f
    return ImageFont.truetype(font_path, min_size)

def draw_centered(im, text, box, font_path, fill, shadow=None, start_size=14, min_size=8, y_nudge=0):
    im = im.convert('RGBA')
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    f = fit_font(font_path, text, x1 - x0, y1 - y0, start_size, min_size)
    bb = d.textbbox((0, 0), text, font=f)
    lw, lh = bb[2] - bb[0], bb[3] - bb[1]
    cx = x0 + (x1 - x0 - lw) / 2.0 - bb[0]
    cy = y0 + (y1 - y0 - lh) / 2.0 - bb[1] + y_nudge
    if shadow:
        d.text((cx + shadow[0], cy + shadow[1]), text, font=f, fill=shadow[2])
    d.text((cx, cy), text, font=f, fill=fill)
    return im

count = 0

# 1. Bottom HUD bar buttons (ui/gameplay/game_button_*0..3 & ui/minimal/game_button_*0..3, 56x24 RGBA)
hud_defs = [
    ('game_button_menu', 'Меню'),
    ('game_button_character', 'Герой'),
    ('game_button_inventory', 'Сумка'),
    ('game_button_skills', 'Вміння'),
    ('game_button_quests', 'Квести'),
    ('game_button_crafting', 'Крафт'),
]
for folder in ('ui/gameplay', 'ui/minimal'):
    for prefix, label in hud_defs:
        for st in (0, 1, 2, 3):
            p = f'{folder}/{prefix}{st}.png'
            if not os.path.exists(p): continue
            im = open_orig(p).convert('RGBA')
            arr = np.array(im)
            # Clean dark inner box (x=4..52, y=4..20) by sampling top dark row inside border (y=4..5)
            inner_col = np.median(arr[4:6, 6:50, :3].reshape(-1, 3), axis=0).astype(np.uint8)
            arr[4:20, 4:52, :3] = inner_col
            clean = Image.fromarray(arr)
            # Subtle warm highlight on hover (st=1) or active (st=2/3)
            col = (242, 234, 214, 255) if st == 0 else ((255, 232, 148, 255) if st == 1 else (238, 214, 152, 255))
            res = draw_centered(clean, label, (4, 3, 52, 19), FONT_SERIF_REG, col, shadow=(1, 1, (8, 6, 4, 220)), start_size=13, min_size=9, y_nudge=(0 if st == 2 else -1))
            save_ua_png(p, res); count += 1

# 2. ui/gameplay/digest0..1 & digest_inactive (60x24 RGBA) + bottombar_autorest0..1
for fn, txt, ink, shad in [
    ('ui/gameplay/digest0.png', 'ТРАВЛ.', (28, 16, 8, 255), (0, 1, (242, 216, 156, 95))),
    ('ui/gameplay/digest1.png', 'ТРАВЛ.', (28, 16, 8, 255), (0, 1, (242, 216, 156, 95))),
    ('ui/gameplay/digest_inactive.png', 'ТРАВЛ.', (68, 66, 64, 255), (0, 1, (180, 178, 174, 80))),
    ('ui/gameplay/bottombar_autorest0.png', 'відпоч.', (28, 16, 8, 255), (0, 1, (242, 216, 156, 95))),
    ('ui/gameplay/bottombar_autorest1.png', 'відпоч.', (28, 16, 8, 255), (0, 1, (242, 216, 156, 95))),
]:
    if not os.path.exists(fn): continue
    im = open_orig(fn).convert('RGBA')
    arr = np.array(im)
    w, h = im.size
    for y in range(4, h - 4):
        row_col = np.percentile(arr[y, 5:w-5, :3], 88, axis=0).astype(np.uint8)
        arr[y, 5:w-5, :3] = row_col
    clean = Image.fromarray(arr)
    res = draw_centered(clean, txt, (5, 4, w - 5, h - 4), FONT_CONSTAN_B, ink, shadow=shad, start_size=12, min_size=8)
    save_ua_png(fn, res); count += 1

# 3. ui/minimal/game_button_wait0..2.png (44x16 RGBA)
for st in (0, 1, 2):
    p = f'ui/minimal/game_button_wait{st}.png'
    if not os.path.exists(p): continue
    im = open_orig(p).convert('RGBA')
    arr = np.array(im)
    col_bg = np.median(arr[3:5, 5:39, :3].reshape(-1, 3), axis=0).astype(np.uint8)
    arr[3:13, 4:40, :3] = col_bg
    clean = Image.fromarray(arr)
    res = draw_centered(clean, 'чекати', (3, 2, 41, 14), FONT_TAHOMA, (238, 228, 206, 255), start_size=10, min_size=8)
    save_ua_png(p, res); count += 1

print(f'Generated {count} localized bottom HUD button PNGs in {OUT}/')
