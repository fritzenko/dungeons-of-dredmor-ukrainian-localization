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

def fit_font(font_path, text, max_w, max_h, start_size=18, min_size=8):
    for sz in range(start_size, min_size - 1, -1):
        f = ImageFont.truetype(font_path, sz)
        d = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
        bb = d.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return f
    return ImageFont.truetype(font_path, min_size)

def draw_centered(im, text, box, font_path, fill, shadow=None, start_size=16, min_size=8, y_nudge=0):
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

def clean_box_by_row_pct(im, box, pct=50):
    arr = np.array(im.convert('RGBA'))
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        col = np.percentile(arr[y, x0:x1, :3], pct, axis=0).astype(np.uint8)
        arr[y, x0:x1, :3] = col
    return Image.fromarray(arr)

def clean_box_inpaint(im, box, delta=18):
    arr = np.array(im.convert('RGBA'))
    x0, y0, x1, y1 = box
    sub = arr[y0:y1, x0:x1, :3].copy()
    bgr = cv2.cvtColor(sub, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ref = np.median(gray, axis=1, keepdims=True)
    mask = (np.abs(gray - ref) > delta).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    inp = cv2.inpaint(bgr, mask, 4, cv2.INPAINT_TELEA)
    arr[y0:y1, x0:x1, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
    return Image.fromarray(arr)

count = 0

# 1. filter_ingredients0..2 & filter_secret0..2 (106x20 RGB, brown stone tab, light text)
for prefix, label in [
    ('ui/crafting/filter_ingredients', 'є інгредієнти'),
    ('ui/crafting/filter_secret', 'таємні рецепти'),
]:
    for st in (0, 1, 2):
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        im = open_orig(p)
        clean = clean_box_by_row_pct(im, (4, 3, 102, 17), pct=32)
        res = draw_centered(clean, label, (3, 2, 103, 18), FONT_SERIF_REG, (238, 228, 212, 255), shadow=(1, 1, (20, 12, 8, 190)), start_size=12, min_size=8, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

# 2. craft_button0..2 (192x88), craft_button_grid0..2 (192x88), encrust_button0..2 (192x88)
# Inspecting _preview_craft_extra.png: the arrow text bar sits around x=104..166 (for craft_button & encrust_button)
# and for craft_button_grid around x=96..158! Let's detect exact bright horizontal bar in each PNG dynamically!
for prefix, label in [
    ('ui/crafting/craft_button', 'КРАФТ'),
    ('ui/crafting/craft_button_grid', 'КРАФТ'),
    ('expansion3/ui/crafting/encrust_button', 'ІНКРУСТ.'),
]:
    for st in (0, 1, 2):
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        im = open_orig(p).convert('RGBA')
        arr = np.array(im)
        # Find the narrow arrow region on the right half (x > 85, middle y=34..54)
        # Specifically: find x range where alpha > 200 inside y=38..50 and x > 92
        mid_a = arr[39:49, :, 3]
        # The box border ends around x=86 (for craft_button/encrust_button) or x=94 (grid)
        # Look for the bright parchment inner plaque where gray > 155 and alpha > 220
        gray = arr[:, :, :3].mean(axis=2)
        if 'grid' in prefix:
            bx0, by0, bx1, by1 = 104, 37, 160, 51
        elif 'encrust' in prefix:
            bx0, by0, bx1, by1 = 94, 37, 174, 51
        else:
            bx0, by0, bx1, by1 = 104, 37, 162, 51
        clean = clean_box_by_row_pct(im, (bx0, by0, bx1, by1), pct=82)
        res = draw_centered(clean, label, (bx0, by0, bx1, by1), FONT_CONSTAN_B, (32, 20, 10, 255), shadow=(0, 1, (242, 224, 175, 110)), start_size=12, min_size=8, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

# 3. uber_top0..2 (home), uber_pageup0..2 (pg.up), uber_pagedown0..2 (pg.dn), uber_bot0..2 (end)
# Text sits on the right side of the icon (x=28..68, y=6..28)
for prefix, label in [
    ('ui/crafting/uber_top', 'почат.'),
    ('ui/crafting/uber_pageup', 'вгору'),
    ('ui/crafting/uber_pagedown', 'вниз'),
    ('ui/crafting/uber_bot', 'кінець'),
]:
    for st in (0, 1, 2):
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        im = open_orig(p).convert('RGBA')
        w, h = im.size
        bx0, by0, bx1, by1 = int(w * 0.39), 5, w - 5, h - 5
        clean = clean_box_by_row_pct(im, (bx0, by0, bx1, by1), pct=35)
        res = draw_centered(clean, label, (bx0, by0, bx1, by1), FONT_SERIF_REG, (238, 226, 202, 255), shadow=(1, 1, (20, 12, 8, 200)), start_size=13, min_size=8, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

# 4. but_recipe_craft0..2 (50x16 RGBA) & crafting_autofill0..3 (80x20 RGB)
for st in (0, 1, 2):
    p = f'ui/crafting/but_recipe_craft{st}.png'
    if not os.path.exists(p): continue
    im = open_orig(p)
    clean = clean_box_by_row_pct(im, (3, 2, 47, 14), pct=85)
    res = draw_centered(clean, 'КРАФТ', (2, 1, 48, 15), FONT_CONSTAN_B, (28, 16, 8, 255), start_size=11, min_size=8)
    save_ua_png(p, res); count += 1

for st in (0, 1, 2, 3):
    p = f'ui/crafting/crafting_autofill{st}.png'
    if not os.path.exists(p): continue
    im = open_orig(p)
    clean = clean_box_by_row_pct(im, (4, 3, 76, 17), pct=85)
    res = draw_centered(clean, 'АВТОЗАП.', (3, 2, 77, 18), FONT_CONSTAN_B, (26, 16, 8, 255), start_size=11, min_size=8, y_nudge=(1 if st == 2 else 0))
    save_ua_png(p, res); count += 1

print(f'Generated {count} localized crafting window PNGs in {OUT}/')
