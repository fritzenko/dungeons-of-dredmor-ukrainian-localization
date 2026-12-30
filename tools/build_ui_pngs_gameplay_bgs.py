import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BACKUP = 'localization_ua/backup'
OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_CONSTAN_B = r'C:\Windows\Fonts\constanb.ttf'
FONT_CONSTAN = r'C:\Windows\Fonts\constan.ttf'
FONT_TAHOMA = r'C:\Windows\Fonts\tahoma.ttf'
FONT_TAHOMA_B = r'C:\Windows\Fonts\tahomabd.ttf'
FONT_GEORGIA_B = r'C:\Windows\Fonts\georgiab.ttf'


def open_orig(rel):
    b = os.path.join(BACKUP, rel)
    return Image.open(b if os.path.exists(b) else rel)


def save_ua_png(rel, im):
    orig = open_orig(rel)
    out = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.convert(orig.mode).save(out)


def fit_font(font_path, text, max_w, max_h, start_size=28, min_size=9, stroke_width=0):
    d = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
    for sz in range(start_size, min_size - 1, -1):
        f = ImageFont.truetype(font_path, sz)
        bb = d.textbbox((0, 0), text, font=f, stroke_width=stroke_width)
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return f
    return ImageFont.truetype(font_path, min_size)


def draw_text_in_box(im, text, box, font_path, fill, align='center', shadow=None,
                     start_size=24, min_size=9, stroke_width=0, stroke_fill=None, y_nudge=0):
    im = im.convert('RGBA')
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    f = fit_font(font_path, text, x1 - x0, y1 - y0, start_size, min_size, stroke_width)
    bb = d.textbbox((0, 0), text, font=f, stroke_width=stroke_width)
    lw, lh = bb[2] - bb[0], bb[3] - bb[1]
    if align == 'center':
        cx = x0 + (x1 - x0 - lw) / 2.0 - bb[0]
    elif align == 'right':
        cx = x1 - lw - bb[0]
    else:
        cx = x0 - bb[0]
    cy = y0 + (y1 - y0 - lh) / 2.0 - bb[1] + y_nudge
    if shadow:
        sx, sy, scol = shadow
        d.text((cx + sx, cy + sy), text, font=f, fill=scol,
               stroke_width=stroke_width, stroke_fill=scol if stroke_width else None)
    d.text((cx, cy), text, font=f, fill=fill,
           stroke_width=stroke_width, stroke_fill=stroke_fill)
    return im


def draw_gradient_outlined_text(im, text, box, font_path, top_rgb, bot_rgb,
                                stroke_width=3, stroke_fill=(24, 12, 6, 255),
                                shadow=(2, 3, (0, 0, 0, 175)), start_size=48, min_size=14,
                                mid_rgb=None, y_nudge=0):
    im = im.convert('RGBA')
    x0, y0, x1, y1 = box
    f = fit_font(font_path, text, x1 - x0, y1 - y0, start_size, min_size, stroke_width)
    tmp = Image.new('RGBA', im.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=f, stroke_width=stroke_width)
    lw, lh = bb[2] - bb[0], bb[3] - bb[1]
    cx = x0 + (x1 - x0 - lw) / 2.0 - bb[0]
    cy = y0 + (y1 - y0 - lh) / 2.0 - bb[1] + y_nudge

    # 1. Shadow layer
    if shadow:
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sx, sy, scol = shadow
        sd.text((cx + sx, cy + sy), text, font=f, fill=scol,
                stroke_width=stroke_width, stroke_fill=scol)
        im = Image.alpha_composite(im, sh)

    # 2. Stroke layer
    if stroke_width > 0:
        st = Image.new('RGBA', im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.text((cx, cy), text, font=f, fill=stroke_fill,
                stroke_width=stroke_width, stroke_fill=stroke_fill)
        im = Image.alpha_composite(im, st)

    # 3. Gradient fill mask
    mask_im = Image.new('L', im.size, 0)
    md = ImageDraw.Draw(mask_im)
    md.text((cx, cy), text, font=f, fill=255)
    m_arr = np.array(mask_im)
    ys, xs = np.where(m_arr > 0)
    if len(ys) > 0:
        gy0, gy1 = int(ys.min()), int(ys.max())
        grad = np.zeros((im.size[1], im.size[0], 4), dtype=np.uint8)
        span = max(1, gy1 - gy0)
        for y in range(gy0, gy1 + 1):
            t = (y - gy0) / span
            if mid_rgb is None:
                rgb = [int(top_rgb[c] * (1 - t) + bot_rgb[c] * t) for c in range(3)]
            else:
                if t < 0.5:
                    u = t * 2.0
                    rgb = [int(top_rgb[c] * (1 - u) + mid_rgb[c] * u) for c in range(3)]
                else:
                    u = (t - 0.5) * 2.0
                    rgb = [int(mid_rgb[c] * (1 - u) + bot_rgb[c] * u) for c in range(3)]
            grad[y, :, 0] = rgb[0]
            grad[y, :, 1] = rgb[1]
            grad[y, :, 2] = rgb[2]
        grad[:, :, 3] = m_arr
        im = Image.alpha_composite(im, Image.fromarray(grad, 'RGBA'))
    return im


def inpaint_region(im, box, mode='dark', delta=20, radius=5, dilate_iter=1):
    im = im.convert('RGBA')
    arr = np.array(im)
    x0, y0, x1, y1 = box
    sub = arr[y0:y1, x0:x1, :3].copy()
    bgr = cv2.cvtColor(sub, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    med = np.median(gray)
    if mode == 'dark':
        mask = (gray < med - delta).astype(np.uint8) * 255
    elif mode == 'light':
        mask = (gray > med + delta).astype(np.uint8) * 255
    else:
        mask = (np.abs(gray - med) > delta).astype(np.uint8) * 255
    if dilate_iter > 0:
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=dilate_iter)
    inp = cv2.inpaint(bgr, mask, radius, cv2.INPAINT_TELEA)
    arr[y0:y1, x0:x1, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
    return Image.fromarray(arr)


def tile_clean_strip_h(im, dest_box, strip_box):
    """Fill dest_box by mirror-tiling a clean vertical strip horizontally (exact row shading preserved!)."""
    im = im.convert('RGBA')
    arr = np.array(im)
    dx0, dy0, dx1, dy1 = dest_box
    sx0, sy0, sx1, sy1 = strip_box
    strip = arr[sy0:sy1, sx0:sx1, :3]
    if strip.shape[0] != (dy1 - dy0):
        strip = cv2.resize(strip, (strip.shape[1], dy1 - dy0), interpolation=cv2.INTER_LINEAR)
    mirror = np.concatenate([strip, strip[:, ::-1, :]], axis=1)
    reps = ((dx1 - dx0) // mirror.shape[1]) + 2
    tiled = np.tile(mirror, (1, reps, 1))[:, :dx1 - dx0, :]
    arr[dy0:dy1, dx0:dx1, :3] = tiled
    return Image.fromarray(arr)


count = 0

# ==============================================================================
# 1. ui/gameplay/config_keys_bg.png (450x430)
# ==============================================================================
p = 'ui/gameplay/config_keys_bg.png'
im = open_orig(p).convert('RGBA')
# Title bar: clean wood strip x=336..362 (zero corner trim!) across x=42..340, y=14..46
im = tile_clean_strip_h(im, (42, 14, 340, 46), (336, 14, 362, 46))
im = draw_text_in_box(im, 'налаштування клавіш', (34, 13, 358, 45), FONT_SERIF_BOLD,
                      (218, 174, 84, 255), shadow=(1, 1, (16, 10, 6, 220)), start_size=24, min_size=14)
# Column headers: clean strip x=24..92 across action (108..236) and key (308..378), y=52..76
im = tile_clean_strip_h(im, (108, 52, 236, 76), (24, 52, 92, 76))
im = tile_clean_strip_h(im, (308, 52, 378, 76), (24, 52, 92, 76))
im = draw_text_in_box(im, 'дія', (24, 52, 286, 76), FONT_SERIF_REG,
                      (224, 212, 186, 255), shadow=(1, 1, (16, 12, 8, 180)), start_size=16, min_size=10)
im = draw_text_in_box(im, 'клавіша', (294, 52, 386, 76), FONT_SERIF_REG,
                      (224, 212, 186, 255), shadow=(1, 1, (16, 12, 8, 180)), start_size=16, min_size=10)
save_ua_png(p, im); count += 1

# ==============================================================================
# 2. ui/gameplay/dialog_gain.png & dialog_steal.png (320x192)
# ==============================================================================
p = 'ui/gameplay/dialog_gain.png'
im = open_orig(p).convert('RGBA')
im = inpaint_region(im, (34, 34, 290, 72), mode='dark', delta=18, radius=5, dilate_iter=2)
im = draw_text_in_box(im, 'Ви отримали предмет', (30, 34, 292, 70), FONT_SERIF_BOLD,
                      (28, 22, 16, 255), start_size=22, min_size=13)
save_ua_png(p, im); count += 1

p = 'ui/gameplay/dialog_steal.png'
im = open_orig(p).convert('RGBA')
im = inpaint_region(im, (34, 34, 290, 72), mode='dark', delta=18, radius=5, dilate_iter=2)
im = draw_text_in_box(im, 'Ви вкрали предмет', (30, 34, 292, 70), FONT_SERIF_BOLD,
                      (28, 22, 16, 255), start_size=22, min_size=13)
im = inpaint_region(im, (120, 148, 200, 174), mode='dark', delta=18, radius=4, dilate_iter=2)
im = draw_text_in_box(im, 'цап!', (120, 148, 200, 172), FONT_SERIF_REG,
                      (36, 28, 22, 255), start_size=15, min_size=10)
save_ua_png(p, im); count += 1

# ==============================================================================
# 3. ui/gameplay/inventory_quicksell0.png & inventory_quicksell1.png (320x288)
# ==============================================================================
p = 'ui/gameplay/inventory_quicksell0.png'
im = open_orig(p).convert('RGBA')
arr = np.array(im)
# Clean grey banner interior x=56..258, y=10..27 via per-row 85th percentile
for y in range(10, 27):
    arr[y, 56:258, :3] = np.percentile(arr[y, 56:258, :3], 85, axis=0).astype(np.uint8)
im = Image.fromarray(arr)
im = draw_text_in_box(im, 'Shift — швидкий продаж', (56, 9, 258, 27), FONT_SERIF_REG,
                      (26, 24, 20, 255), start_size=13, min_size=9)
save_ua_png(p, im); count += 1

p = 'ui/gameplay/inventory_quicksell1.png'
im = open_orig(p).convert('RGBA')
arr = np.array(im)
# Clean gold banner interior x=84..222, y=10..27 via per-row 85th percentile
for y in range(10, 27):
    arr[y, 84:222, :3] = np.percentile(arr[y, 84:222, :3], 85, axis=0).astype(np.uint8)
im = Image.fromarray(arr)
im = draw_text_in_box(im, 'швидкий продаж!', (84, 9, 222, 27), FONT_SERIF_BOLD,
                      (30, 20, 8, 255), start_size=13, min_size=9)
save_ua_png(p, im); count += 1

# ==============================================================================
# 4. ui/gameplay/levelup_bg.png & levelup_bg_fem.png (736x528)
# ==============================================================================
for p in ('ui/gameplay/levelup_bg.png', 'ui/gameplay/levelup_bg_fem.png'):
    if not os.path.exists(p): continue
    im = open_orig(p).convert('RGBA')
    arr = np.array(im)
    # Full dark banner interior x=220..588, y=77..152 (covers the right '!' up to x=584!)
    banner_col = np.array([54, 28, 18], dtype=np.uint8)
    for y in range(77, 152):
        t = (y - 77) / 74.0
        shade = 0.76 + 0.30 * np.sin(t * np.pi)
        col = np.clip(banner_col * shade, 18, 90).astype(np.uint8)
        arr[y, 220:588, :3] = col
    # Clean the tiny descender of 'p' dipping onto the pale top lip of the scroll (x=485..545, y=151..164)
    im = Image.fromarray(arr)
    im = tile_clean_strip_h(im, (485, 151, 545, 164), (350, 151, 410, 164))
    im = draw_gradient_outlined_text(
        im, 'Новий рівень!', (222, 76, 586, 150), FONT_SERIF_BOLD,
        top_rgb=(255, 248, 130), mid_rgb=(248, 212, 56), bot_rgb=(208, 142, 16),
        stroke_width=4, stroke_fill=(22, 10, 4, 255),
        shadow=(2, 3, (0, 0, 0, 180)), start_size=56, min_size=24, y_nudge=-2
    )
    save_ua_png(p, im); count += 1

# ==============================================================================
# 5. ui/gameplay/lutefisk_god_bg.png (520x400)
# ==============================================================================
p = 'ui/gameplay/lutefisk_god_bg.png'
im = open_orig(p).convert('RGBA')
im = inpaint_region(im, (52, 15, 468, 49), mode='dark', delta=18, radius=5, dilate_iter=2)
im = draw_text_in_box(im, 'Лютефіск для Бога Лютефіску', (50, 14, 470, 50), FONT_SERIF_BOLD,
                      (36, 32, 30, 255), shadow=(0, 1, (226, 224, 220, 130)), start_size=24, min_size=14)
save_ua_png(p, im); count += 1

# ==============================================================================
# 6. ui/gameplay/krong_pleased.png & krong_displeased.png (520x400)
# ==============================================================================
for p, bottom_txt in [
    ('ui/gameplay/krong_pleased.png', 'Він задоволений вами.'),
    ('ui/gameplay/krong_displeased.png', 'Він розгніваний на вас.'),
]:
    if not os.path.exists(p): continue
    im = open_orig(p).convert('RGBA')
    # Top plaque: "All exaltations unto" (x=54..326, y=22..48)
    im = inpaint_region(im, (54, 22, 326, 49), mode='dark', delta=15, radius=5, dilate_iter=2)
    im = draw_text_in_box(im, 'Хвала великому', (56, 21, 324, 50), FONT_SERIF_BOLD,
                          (30, 24, 24, 255), shadow=(0, 1, (220, 212, 210, 110)), start_size=24, min_size=13)
    # Middle slab: "KRONG" (x=76..292, y=64..105) -> smooth vertical stone interpolation from spotless top (y=58..63) & bottom (y=105..109)!
    arr = np.array(im)
    top_row = np.median(arr[59:64, 76:292, :3], axis=0)
    bot_row = np.median(arr[105:110, 76:292, :3], axis=0)
    for y in range(64, 105):
        t = (y - 64) / 40.0
        row_rgb = top_row * (1.0 - t) + bot_row * t
        arr[y, 76:292, :3] = np.clip(row_rgb, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr)
    im = draw_gradient_outlined_text(
        im, 'КРОНГУ', (78, 63, 290, 106), FONT_SERIF_BOLD,
        top_rgb=(244, 238, 234), bot_rgb=(188, 174, 174),
        stroke_width=2, stroke_fill=(38, 28, 30, 255),
        shadow=(1, 2, (20, 14, 16, 150)), start_size=38, min_size=18
    )
    # Bottom ribbon: "He is pleased/displeased by you." (x=72..308, y=124..150)
    im = inpaint_region(im, (72, 124, 308, 150), mode='dark', delta=14, radius=5, dilate_iter=2)
    im = draw_text_in_box(im, bottom_txt, (74, 124, 306, 150), FONT_SERIF_BOLD,
                          (32, 24, 24, 255), shadow=(0, 1, (215, 206, 206, 100)), start_size=18, min_size=11)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 7. ui/gameplay/monster_zoo_cleared.png & monster_zoo_cleared_fem.png (580x390)
# ==============================================================================
for p in ('ui/gameplay/monster_zoo_cleared.png', 'ui/gameplay/monster_zoo_cleared_fem.png'):
    if not os.path.exists(p): continue
    is_fem = '_fem' in p
    im = open_orig(p).convert('RGBA')
    arr = np.array(im)
    arr[0:76, :, :] = 0
    # Smooth vertical stone interpolation for "CLEARED!" plaque (zero vertical stripes!)
    rx1 = 326 if is_fem else 305
    top_row = np.median(arr[84:90, 36:rx1, :3], axis=0)
    bot_row = np.median(arr[148:153, 36:rx1, :3], axis=0)
    for y in range(90, 148):
        t = (y - 90) / 57.0
        arr[y, 36:rx1, :3] = np.clip(top_row * (1.0 - t) + bot_row * t, 0, 255).astype(np.uint8)
    if not is_fem:
        sub_exc = arr[92:148, 305:324]
        stone_med = np.median(arr[100:140, 36:60, :3].reshape(-1, 3), axis=0).astype(np.uint8)
        bright_white = (sub_exc[:, :, 0] > 180) & (sub_exc[:, :, 1] > 175) & (sub_exc[:, :, 2] > 165) & (sub_exc[:, :, 3] > 120)
        sub_exc[bright_white, :3] = stone_med
        arr[92:148, 305:324] = sub_exc
    im = Image.fromarray(arr)
    im = draw_gradient_outlined_text(
        im, 'Монстрозоопарк', (14, 4, 566, 74), FONT_SERIF_BOLD,
        top_rgb=(255, 42, 12), mid_rgb=(255, 138, 18), bot_rgb=(255, 232, 64),
        stroke_width=3, stroke_fill=(32, 8, 4, 255),
        shadow=(2, 3, (0, 0, 0, 175)), start_size=62, min_size=26, y_nudge=-2
    )
    im = draw_gradient_outlined_text(
        im, 'ЗАЧИЩЕНО!', (36, 94, 304, 148), FONT_SERIF_BOLD,
        top_rgb=(252, 250, 244), bot_rgb=(218, 212, 200),
        stroke_width=2, stroke_fill=(56, 52, 46, 255),
        shadow=(2, 2, (30, 26, 22, 160)), start_size=44, min_size=20
    )
    im = inpaint_region(im, (88, 308, 348, 346), mode='dark', delta=18, radius=5, dilate_iter=2)
    im = draw_text_in_box(im, 'Кривава нагорода', (88, 308, 348, 346), FONT_SERIF_BOLD,
                          (38, 30, 28, 255), shadow=(0, 1, (220, 214, 204, 120)), start_size=28, min_size=15)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 8. ui/gameplay/questcomplete_bg.png (600x400)
# ==============================================================================
p = 'ui/gameplay/questcomplete_bg.png'
im = open_orig(p).convert('RGBA')
# Top scroll "Quest Complete!" (x=72..394, y=38..84) -> clean parchment scroll via horizontal tiling from clean edges!
im = tile_clean_strip_h(im, (78, 38, 392, 84), (66, 38, 78, 84))
im = draw_gradient_outlined_text(
    im, 'Квест виконано!', (76, 36, 394, 84), FONT_SERIF_BOLD,
    top_rgb=(255, 222, 54), bot_rgb=(232, 132, 12),
    stroke_width=2, stroke_fill=(64, 28, 8, 255),
    shadow=(1, 2, (36, 18, 6, 140)), start_size=36, min_size=18
)
# Lower scroll "Your reward" (x=140..326, y=98..136)
im = inpaint_region(im, (140, 98, 326, 136), mode='dark', delta=18, radius=5, dilate_iter=2)
im = draw_text_in_box(im, 'Ваша нагорода', (138, 98, 328, 136), FONT_SERIF_BOLD,
                      (38, 24, 14, 255), start_size=24, min_size=14)
save_ua_png(p, im); count += 1

# ==============================================================================
# 9. ui/gameplay/questoffer_bg.png (600x420)
# ==============================================================================
p = 'ui/gameplay/questoffer_bg.png'
im = open_orig(p).convert('RGBA')
# Top scroll "Your Quest" (x=76..350, y=38..86)
im = tile_clean_strip_h(im, (82, 38, 344, 86), (68, 38, 82, 86))
im = draw_gradient_outlined_text(
    im, 'Ваш квест', (78, 36, 348, 86), FONT_SERIF_BOLD,
    top_rgb=(255, 222, 54), bot_rgb=(232, 132, 12),
    stroke_width=2, stroke_fill=(64, 28, 8, 255),
    shadow=(1, 2, (36, 18, 6, 140)), start_size=38, min_size=18
)
# Lower scroll "If you choose to accept it" (x=54..354, y=104..136)
im = inpaint_region(im, (54, 102, 354, 138), mode='dark', delta=18, radius=5, dilate_iter=2)
im = draw_text_in_box(im, 'Якщо приймете його', (54, 102, 354, 136), FONT_SERIF_BOLD,
                      (34, 22, 14, 255), start_size=23, min_size=13)
save_ua_png(p, im); count += 1

# ==============================================================================
# 10. ui/gameplay/skilltome_bg.png (832x608)
# ==============================================================================
p = 'ui/gameplay/skilltome_bg.png'
im = open_orig(p).convert('RGBA')
arr = np.array(im)
# Top title "Ye Skill Tome": fill interior x=276..520, y=9..44 via per-row 90th percentile (spotless parchment, no border!)
for y in range(9, 45):
    arr[y, 276:520, :3] = np.percentile(arr[y, 260:525, :3], 90, axis=0).astype(np.uint8)
# Bottom left bar "Skill points to assign:": fill interior x=290..484, y=563..590 via per-row 90th percentile!
for y in range(563, 591):
    arr[y, 290:484, :3] = np.percentile(arr[y, 286:486, :3], 90, axis=0).astype(np.uint8)
im = Image.fromarray(arr)
im = draw_text_in_box(im, 'Книга вмінь', (268, 7, 528, 41), FONT_SERIF_BOLD,
                      (26, 20, 16, 255), start_size=26, min_size=14)
im = draw_text_in_box(im, 'Очки вмінь:', (284, 561, 482, 591), FONT_SERIF_BOLD,
                      (28, 22, 18, 255), align='right', start_size=19, min_size=12)
save_ua_png(p, im); count += 1

# ==============================================================================
# 11. ui/fountain_bg_drink.png (416x404) + fountain_drink0..2 & fountain_dontdrink0..2
# ==============================================================================
p = 'ui/fountain_bg_drink.png'
im = open_orig(p).convert('RGBA')
blank_fnt = open_orig('ui/fountain_bg_text.png').convert('RGBA')
# Copy spotless stone plaque from fountain_bg_text.png (x=36..380, y=280..334)
arr = np.array(im)
barr = np.array(blank_fnt)
arr[280:334, 36:380] = barr[280:334, 36:380]
im = Image.fromarray(arr)
im = draw_text_in_box(im, 'Випити з фонтана?', (46, 286, 370, 328), FONT_SERIF_BOLD,
                      (50, 46, 42, 255), shadow=(0, 1, (215, 212, 206, 130)), start_size=26, min_size=15)
save_ua_png(p, im); count += 1

for prefix, label in [('ui/fountain_drink', 'Випити'), ('ui/fountain_dontdrink', 'Не пити')]:
    for st in (0, 1, 2):
        fn = f'{prefix}{st}.png'
        if not os.path.exists(fn): continue
        im = open_orig(fn).convert('RGBA')
        # Stone button 160x32: clean left strip x=8..22 tiled across x=12..148, y=4..28
        im = tile_clean_strip_h(im, (14, 4, 146, 28), (6, 4, 18, 28))
        col = (242, 236, 224, 255) if st == 0 else ((255, 236, 160, 255) if st == 1 else (216, 206, 188, 255))
        im = draw_text_in_box(im, label, (12, 3, 148, 29), FONT_SERIF_BOLD, col,
                              shadow=(1, 1, (18, 16, 14, 210)), start_size=20, min_size=12, y_nudge=(1 if st == 2 else 0))
        save_ua_png(fn, im); count += 1

# ==============================================================================
# 12. ui/menus/panel_choosedifficulty.png (520x448 — legacy difficulty scroll)
# ==============================================================================
p = 'ui/menus/panel_choosedifficulty.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = inpaint_region(im, (166, 94, 405, 118), mode='dark', delta=16, radius=4, dilate_iter=2)
    im = draw_text_in_box(im, 'Ельфійські забавки', (166, 92, 405, 120), FONT_SERIF_BOLD,
                          (42, 76, 36, 255), start_size=22, min_size=13)
    im = inpaint_region(im, (166, 160, 408, 198), mode='dark', delta=14, radius=5, dilate_iter=2)
    im = draw_text_in_box(im, 'Дворфська помірність', (168, 160, 408, 182), FONT_SERIF_BOLD,
                          (26, 22, 18, 255), start_size=20, min_size=12)
    im = draw_text_in_box(im, 'практичний підхід до підземель', (168, 182, 408, 197), FONT_SERIF_REG,
                          (46, 38, 30, 255), start_size=13, min_size=9)
    im = inpaint_region(im, (166, 232, 396, 288), mode='dark', delta=14, radius=5, dilate_iter=2)
    im = draw_text_in_box(im, 'Шлях розбійника.', (168, 230, 390, 262), FONT_SERIF_BOLD,
                          (158, 20, 20, 255), shadow=(1, 1, (220, 180, 160, 100)), start_size=26, min_size=14)
    im = draw_text_in_box(im, 'бо Програвати Весело', (180, 263, 382, 284), FONT_SERIF_BOLD,
                          (36, 24, 18, 255), start_size=15, min_size=10)
    im = inpaint_region(im, (204, 336, 366, 378), mode='dark', delta=16, radius=4, dilate_iter=2)
    im = draw_text_in_box(im, 'Остаточна смерть?', (196, 335, 374, 358), FONT_SERIF_BOLD,
                          (58, 30, 18, 255), start_size=19, min_size=12)
    im = draw_text_in_box(im, 'без завантажень після загибелі', (186, 358, 384, 376), FONT_SERIF_REG,
                          (64, 42, 28, 255), start_size=12, min_size=9)
    save_ua_png(p, im); count += 1

print(f'Generated {count} localized gameplay BG & event banner PNGs in {OUT}/')
