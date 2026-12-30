import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_CONSTAN_B = r'C:\Windows\Fonts\constanb.ttf'

def save_ua_png(rel_path, pil_img):
    orig = Image.open(rel_path)
    out_path = os.path.join(OUT, rel_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pil_img = pil_img.convert(orig.mode)
    pil_img.save(out_path)

def fit_font(font_path, text, max_w, max_h, start_size=36, min_size=9):
    lines = text.split('\n')
    for sz in range(start_size, min_size - 1, -1):
        f = ImageFont.truetype(font_path, sz)
        dummy = Image.new('RGBA', (10, 10))
        d = ImageDraw.Draw(dummy)
        max_lw = 0
        total_h = 0
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f)
            max_lw = max(max_lw, bb[2] - bb[0])
            total_h += (bb[3] - bb[1]) + 2
        if max_lw <= max_w and total_h <= max_h:
            return f
    return ImageFont.truetype(font_path, min_size)

def draw_centered_text(im, text, box, font_path, fill, shadow=None, start_size=34, min_size=9, y_nudge=0):
    im = im.convert('RGBA')
    draw = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    f = fit_font(font_path, text, bw, bh, start_size=start_size, min_size=min_size)
    lines = text.split('\n')
    metrics = []
    for ln in lines:
        bb = draw.textbbox((0, 0), ln, font=f)
        metrics.append((ln, bb[0], bb[1], bb[2] - bb[0], bb[3] - bb[1]))
    gap = 2
    total_h = sum(m[4] for m in metrics) + gap * (len(metrics) - 1)
    cy = y0 + (bh - total_h) / 2.0 + y_nudge
    for ln, bx0, by0, lw, lh in metrics:
        cx = x0 + (bw - lw) / 2.0 - bx0
        ty = cy - by0
        if shadow:
            draw.text((cx + shadow[0], ty + shadow[1]), ln, font=f, fill=shadow[2])
        draw.text((cx, ty), ln, font=f, fill=fill)
        cy += lh + gap
    return im

def make_tiled_strip(src_arr, x_start, x_end, y_start, y_end, target_x0, target_x1):
    strip = src_arr[y_start:y_end, x_start:x_end]
    pair = np.concatenate([strip, strip[:, ::-1]], axis=1)
    tw = target_x1 - target_x0
    return np.tile(pair, (1, (tw // pair.shape[1]) + 2, 1))[:, :tw]

def clean_plate_by_row_deviation(im, margin_x=6, margin_y=4, delta=16):
    rgba = im.convert('RGBA')
    arr = np.array(rgba)
    bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape
    mask = np.zeros((h, w), dtype=np.uint8)
    inner = gray[margin_y:h-margin_y, margin_x:w-margin_x]
    if inner.shape[1] >= 14:
        clean_cols = np.concatenate([inner[:, :5], inner[:, -5:]], axis=1)
        row_ref = np.median(clean_cols, axis=1, keepdims=True)
    else:
        row_ref = np.median(inner, axis=1, keepdims=True)
    mask[margin_y:h-margin_y, margin_x:w-margin_x] = (np.abs(inner - row_ref) > delta).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    inp = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
    arr[:, :, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
    return Image.fromarray(arr)

count = 0

# ==============================================================================
# 1. ui/skillselect_back{0..2}.png (129x64) & ui/skillselect_done{0..2}.png (128x64)
# Parchment ribbon arrows with dark/red-brown serif ink!
# ==============================================================================
for prefix, label, text_box in [
    ('ui/skillselect_back', 'Назад', (10, 12, 108, 52)),
    ('ui/skillselect_done', 'Готово', (20, 12, 118, 52)),
]:
    for st in (0, 1, 2):
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        im = Image.open(p).convert('RGBA')
        arr = np.array(im)
        # Inpaint dark/colored text pixels ONLY where alpha > 200
        bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        alpha = arr[:, :, 3]
        # Clean parchment tone is very bright (> 195); text is dark (< 175) inside interior
        x0, y0, x1, y1 = text_box
        mask = np.zeros(gray.shape, dtype=np.uint8)
        sub_g = gray[y0-4:y1+4, x0-2:x1+2]
        sub_a = alpha[y0-4:y1+4, x0-2:x1+2]
        bg_med = np.percentile(sub_g[sub_a > 200], 85) if np.any(sub_a > 200) else 220
        mask[y0-4:y1+4, x0-2:x1+2] = ((sub_g < bg_med - 24) & (sub_a > 200)).astype(np.uint8) * 255
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
        inp = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
        arr[:, :, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
        clean_im = Image.fromarray(arr)
        ink = (48, 22, 10, 255) if st == 0 else ((136, 32, 16, 255) if st == 1 else (90, 56, 42, 255))
        shad = (1, 1, (245, 232, 204, 120))
        res = draw_centered_text(clean_im, label, text_box, FONT_SERIF_BOLD, ink, shadow=shad, start_size=28, min_size=16, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

# ==============================================================================
# 2. ui/achievements_but_next{0,1}.png & prev{0,1}.png (128x48)
# ==============================================================================
for prefix, label, text_box in [
    ('ui/achievements_but_next', 'далі', (14, 10, 102, 38)),
    ('ui/achievements_but_prev', 'назад', (26, 10, 114, 38)),
]:
    for st in (0, 1):
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        im = Image.open(p).convert('RGBA')
        arr = np.array(im)
        bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        alpha = arr[:, :, 3]
        x0, y0, x1, y1 = text_box
        mask = np.zeros(gray.shape, dtype=np.uint8)
        sub_g = gray[y0-3:y1+6, x0-2:x1+2]
        sub_a = alpha[y0-3:y1+6, x0-2:x1+2]
        bg_med = np.median(sub_g[sub_a > 200]) if np.any(sub_a > 200) else 160
        mask[y0-3:y1+6, x0-2:x1+2] = ((np.abs(sub_g.astype(np.float32) - bg_med) > 20) & (sub_a > 200)).astype(np.uint8) * 255
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
        inp = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
        arr[:, :, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
        clean_im = Image.fromarray(arr)
        ink = (250, 240, 212, 255) if st == 1 else (232, 218, 186, 255)
        res = draw_centered_text(clean_im, label, text_box, FONT_SERIF_BOLD, ink, shadow=(1, 1, (38, 28, 18, 220)), start_size=24, min_size=14)
        save_ua_png(p, res); count += 1

# ==============================================================================
# 3. ALL 51 ui/dialog_but_*.png (152x40 RGBA)
# Recover spotless blank dialog parchment button per state from dialog_but_ok{st}.png!
# ==============================================================================
dialog_buttons = [
    ('ui/dialog_but_accept', 'Прийняти'),
    ('ui/dialog_but_ascend', 'Піднятися'),
    ('ui/dialog_but_awesome', 'Круто!'),
    ('ui/dialog_but_buy', 'Купити'),
    ('ui/dialog_but_decline', 'Відмовитись'),
    ('ui/dialog_but_descend', 'Спуститися'),
    ('ui/dialog_but_dontbuy', 'Не купувати'),
    ('ui/dialog_but_dontquit', 'Не виходити'),
    ('ui/dialog_but_dontsell', 'Не продавати'),
    ('ui/dialog_but_nay', 'Ні'),
    ('ui/dialog_but_ok', 'ОК'),
    ('ui/dialog_but_pickup', 'Підібрати'),
    ('ui/dialog_but_quit', 'Вийти'),
    ('ui/dialog_but_sell', 'Продати'),
    ('ui/dialog_but_shucks', 'Ех, шкода!'),
    ('ui/dialog_but_stay', 'Лишитися'),
    ('ui/dialog_but_yea', 'Так'),
]

for st in (0, 1, 2):
    # dialog_but_ok has wide clean parchment margins on left (x=10..52) and right (x=100..142)
    ok_arr = np.array(Image.open(f'ui/dialog_but_ok{st}.png').convert('RGBA'))
    blank = ok_arr.copy()
    tiled = make_tiled_strip(ok_arr, 12, 52, 6, 34, 12, 140)
    blank[6:34, 12:140] = tiled
    blank_bg = Image.fromarray(blank)
    ink = (26, 16, 8, 255) if st != 1 else (58, 24, 6, 255)
    shad = (0, 1, (245, 232, 200, 110))
    yn = 1 if st == 2 else 0
    for prefix, label in dialog_buttons:
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        res = draw_centered_text(blank_bg.copy(), label, (10, 6, 142, 34), FONT_SERIF_BOLD, ink, shadow=shad, start_size=22, min_size=13, y_nudge=yn)
        save_ua_png(p, res); count += 1

# ==============================================================================
# 4. ui/dialog_gbut_accept{0..2}.png & decline{0..2}.png (92x32 RGB)
# ==============================================================================
for prefix, label in [
    ('ui/dialog_gbut_accept', 'Прийняти'),
    ('ui/dialog_gbut_decline', 'Відмова'),
]:
    for st in (0, 1, 2):
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        bg = clean_plate_by_row_deviation(Image.open(p), margin_x=5, margin_y=4, delta=18)
        res = draw_centered_text(bg, label, (5, 4, 87, 28), FONT_SERIF_BOLD, (26, 16, 8, 255), shadow=(0, 1, (250, 235, 160, 100)), start_size=18, min_size=11, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

# ==============================================================================
# 5. ui/menus/selected_skills_panel.png (800x104 RGB) -> RANDOM / LAST labels!
# ==============================================================================
p = 'ui/menus/selected_skills_panel.png'
if os.path.exists(p):
    im = Image.open(p).convert('RGBA')
    arr = np.array(im)
    # Clean top stone border strip from x=500..580, y=3..17 and cover RANDOM/LAST (x=632..786, y=3..17)
    tiled = make_tiled_strip(arr, 500, 580, 3, 17, 632, 786)
    arr[3:17, 632:786] = tiled
    im = Image.fromarray(arr)
    im = draw_centered_text(im, 'ВИПАДК.', (631, 3, 706, 17), FONT_CONSTAN_B, (232, 224, 198, 255), shadow=(1, 1, (16, 12, 8, 210)), start_size=12, min_size=8)
    im = draw_centered_text(im, 'ОСТАННІ', (711, 3, 786, 17), FONT_CONSTAN_B, (232, 224, 198, 255), shadow=(1, 1, (16, 12, 8, 210)), start_size=12, min_size=8)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 6. ui/gameover.png & ui/no_crossbow.png (pure transparent text PNGs!)
# ==============================================================================
p = 'ui/gameover.png'
if os.path.exists(p):
    orig = Image.open(p)
    canvas = Image.new('RGBA', orig.size, (0, 0, 0, 0))
    res = draw_centered_text(canvas, 'Вітаємо!\nВи померли.', (12, 8, orig.width - 12, orig.height - 8), FONT_SERIF_BOLD, (234, 196, 78, 255), shadow=(2, 2, (12, 8, 4, 240)), start_size=46, min_size=20)
    save_ua_png(p, res); count += 1

p = 'ui/no_crossbow.png'
if os.path.exists(p):
    orig = Image.open(p)
    canvas = Image.new('RGBA', orig.size, (0, 0, 0, 0))
    res = draw_centered_text(canvas, 'НЕМА\nАРБАЛЕТА!', (2, 2, orig.width - 2, orig.height - 2), FONT_CONSTAN_B, (242, 216, 128, 255), shadow=(1, 1, (12, 8, 4, 245)), start_size=16, min_size=9)
    save_ua_png(p, res); count += 1

print(f'Generated {count} additional UI root & panel PNGs in {OUT}/')
