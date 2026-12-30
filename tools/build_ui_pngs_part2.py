import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_CONSTAN_B = r'C:\Windows\Fonts\constanb.ttf'
FONT_CONSTAN_R = r'C:\Windows\Fonts\constan.ttf'
FONT_SEGOE = r'C:\Windows\Fonts\segoeui.ttf'
FONT_TAHOMA = r'C:\Windows\Fonts\tahoma.ttf'

def open_orig(rel):
    b = os.path.join('localization_ua/backup', rel)
    return Image.open(b if os.path.exists(b) else rel)

def save_ua_png(rel_path, pil_img):
    orig = open_orig(rel_path)
    out_path = os.path.join(OUT, rel_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pil_img = pil_img.convert(orig.mode)
    pil_img.save(out_path)

def fit_font(font_path, text, max_w, max_h, start_size=30, min_size=8):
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

def draw_text_in_box(im, text, box, font_path, fill, align='center', shadow=None, start_size=26, min_size=8):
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
    cy = y0 + (bh - total_h) / 2.0
    for ln, bx0, by0, lw, lh in metrics:
        if align == 'right':
            cx = x1 - lw - bx0
        elif align == 'left':
            cx = x0 - bx0
        else:
            cx = x0 + (bw - lw) / 2.0 - bx0
        ty = cy - by0
        if shadow:
            draw.text((cx + shadow[0], ty + shadow[1]), ln, font=f, fill=shadow[2])
        draw.text((cx, ty), ln, font=f, fill=fill)
        cy += lh + gap
    return im

def fill_solid_box(im, box, sample_box=None, color=None):
    im = im.convert('RGBA')
    arr = np.array(im)
    x0, y0, x1, y1 = box
    if color is None:
        sx0, sy0, sx1, sy1 = sample_box
        col = np.median(arr[sy0:sy1, sx0:sx1, :3].reshape(-1, 3), axis=0).astype(np.uint8)
    else:
        col = np.array(color, dtype=np.uint8)
    arr[y0:y1, x0:x1, :3] = col
    return Image.fromarray(arr)

def inpaint_region(im, box, mode='dark', delta=22, radius=4):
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
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    inp = cv2.inpaint(bgr, mask, radius, cv2.INPAINT_TELEA)
    arr[y0:y1, x0:x1, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
    return Image.fromarray(arr)

count = 0

# ==============================================================================
# 1. FIX skillchoose_skillsremaining_bg.png (320x72 RGBA, dark box at x=101..244, y=10..62)
# ==============================================================================
p = 'ui/menus/skillchoose_skillsremaining_bg.png'
im = open_orig(p).convert('RGBA')
arr = np.array(im)
# Sample clean dark interior inside left box (x=104..116, y=12..20)
col = np.median(arr[12:20, 104:116, :3].reshape(-1, 3), axis=0).astype(np.uint8)
arr[10:62, 101:244, :3] = col
im = Image.fromarray(arr)
im = draw_text_in_box(im, 'залишилось\nнавичок', (104, 10, 241, 62), FONT_SERIF_REG, (245, 240, 228, 255), shadow=(1, 1, (0, 0, 0, 210)), start_size=21, min_size=11)
save_ua_png(p, im); count += 1

# ==============================================================================
# 2. ui/gameplay/panel_char_bg.png (288x512 RGBA) — Character Sheet labels!
# Always read from original backup so repeated runs stay spotless!
# ==============================================================================
p = 'ui/gameplay/panel_char_bg.png'
bak_p = os.path.join('localization_ua/backup', p)
im = Image.open(bak_p if os.path.exists(bak_p) else p).convert('RGBA')

# Top-left "resistances" tab header (x=47..109, y=35..51)
im = fill_solid_box(im, (47, 36, 108, 49), sample_box=(52, 54, 96, 68))
im = draw_text_in_box(im, 'опори', (47, 35, 108, 49), FONT_TAHOMA, (232, 224, 212, 255), align='center', start_size=11, min_size=8)

# Clean & redraw Melee/Ranged attack (full vertical height including descenders!)
im = fill_solid_box(im, (11, 227, 88, 244), sample_box=(76, 246, 86, 254))
im = draw_text_in_box(im, 'Ближній бій', (13, 227, 87, 243), FONT_TAHOMA, (224, 210, 182, 255), align='left', start_size=11, min_size=8)
im = fill_solid_box(im, (11, 245, 88, 262), sample_box=(76, 246, 86, 254))
im = draw_text_in_box(im, 'Дальній бій', (13, 245, 87, 261), FONT_TAHOMA, (224, 210, 182, 255), align='left', start_size=11, min_size=8)

# Level + Archetypes (Warrior/Wizard/Rogue — full vertical span y=266..321!)
im = fill_solid_box(im, (16, 282, 59, 300), color=(22, 18, 16))
im = draw_text_in_box(im, 'Рівень', (16, 282, 59, 300), FONT_SERIF_REG, (235, 228, 210, 255), align='center', start_size=13, min_size=9)

im = fill_solid_box(im, (68, 266, 122, 321), color=(20, 16, 14))
for label, box, col in [
    ('Воїн', (68, 267, 121, 282), (218, 102, 66, 255)),
    ('Чарівник', (68, 284, 121, 299), (112, 172, 232, 255)),
    ('Розбійник', (68, 301, 121, 317), (212, 182, 134, 255)),
]:
    im = draw_text_in_box(im, label, box, FONT_SERIF_REG, col, align='right', start_size=12, min_size=8)

# 6 Primary Stats (Burliness..Stubbornness — full height per row y0..y0+17)
for label, y0, col in [
    ('Кремезність', 329, (224, 72, 68, 255)),
    ('Мудрість', 347, (112, 158, 234, 255)),
    ('Спритність', 365, (236, 218, 72, 255)),
    ('Зухвалість', 383, (232, 142, 54, 255)),
    ('Кмітливість', 401, (108, 204, 86, 255)),
    ('Впертість', 419, (192, 112, 224, 255)),
]:
    box = (24 if y0 > 346 else 36, y0, 96, y0 + 17)
    im = fill_solid_box(im, box, color=(18, 14, 12))
    im = draw_text_in_box(im, label, box, FONT_TAHOMA, col, align='right', start_size=11, min_size=8)

# Life / Mana
im = fill_solid_box(im, (36, 444, 78, 463), color=(18, 14, 12))
im = draw_text_in_box(im, 'Життя', (36, 444, 77, 462), FONT_SERIF_REG, (218, 92, 108, 255), align='right', start_size=12, min_size=8)
im = fill_solid_box(im, (148, 444, 189, 463), color=(18, 14, 12))
im = draw_text_in_box(im, 'Мана', (148, 444, 188, 462), FONT_SERIF_REG, (104, 174, 232, 255), align='right', start_size=12, min_size=8)
save_ua_png(p, im); count += 1

# ==============================================================================
# 3. ui/menus/panel_choosedifficulty107.png (460x600 RGBA)
# ==============================================================================
p = 'ui/menus/panel_choosedifficulty107.png'
im = open_orig(p).convert('RGBA')
# Clean each of the 5 text zones via gentle dark-text inpainting preserving parchment grain!
im = inpaint_region(im, (134, 76, 396, 108), mode='dark', delta=25, radius=4)
im = draw_text_in_box(im, 'Ельфійські забавки', (136, 75, 394, 109), FONT_SERIF_BOLD, (42, 76, 36, 255), start_size=24, min_size=14)

im = inpaint_region(im, (134, 146, 396, 188), mode='dark', delta=25, radius=4)
im = draw_text_in_box(im, 'Дворфська помірність', (136, 144, 394, 170), FONT_SERIF_BOLD, (26, 22, 18, 255), start_size=22, min_size=13)
im = draw_text_in_box(im, 'практичний підхід до підземель', (136, 170, 394, 187), FONT_SERIF_REG, (46, 38, 30, 255), start_size=14, min_size=10)

im = inpaint_region(im, (134, 214, 396, 266), mode='dark', delta=22, radius=5)
im = draw_text_in_box(im, 'Шлях розбійника.', (136, 214, 394, 246), FONT_SERIF_BOLD, (158, 20, 20, 255), shadow=(1, 1, (220, 180, 160, 100)), start_size=28, min_size=16)
im = draw_text_in_box(im, 'бо Програвати Весело', (154, 246, 380, 265), FONT_SERIF_BOLD, (36, 24, 18, 255), start_size=15, min_size=11)

im = inpaint_region(im, (176, 306, 344, 350), mode='dark', delta=22, radius=4)
im = draw_text_in_box(im, 'Остаточна смерть?', (168, 306, 352, 330), FONT_SERIF_BOLD, (58, 30, 18, 255), start_size=20, min_size=13)
im = draw_text_in_box(im, 'без завантажень після загибелі', (150, 330, 370, 349), FONT_SERIF_REG, (64, 42, 28, 255), start_size=13, min_size=10)

im = inpaint_region(im, (134, 396, 386, 444), mode='dark', delta=22, radius=4)
im = draw_text_in_box(im, 'Нема часу на ґрінд?', (138, 396, 382, 422), FONT_SERIF_BOLD, (58, 30, 18, 255), start_size=21, min_size=13)
im = draw_text_in_box(im, 'менші поверхи, той самий досвід', (138, 423, 382, 442), FONT_SERIF_REG, (64, 42, 28, 255), start_size=14, min_size=10)
save_ua_png(p, im); count += 1

# ==============================================================================
# 4. expansion/ui/menus/panel_choosedifficulty_expansion.png (460x600 RGBA)
# ==============================================================================
p = 'expansion/ui/menus/panel_choosedifficulty_expansion.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = fill_solid_box(im, (104, 492, 434, 552), color=(24, 18, 15))
    im = draw_text_in_box(im, 'Царство Богів Дігглів', (106, 492, 432, 526), FONT_SERIF_BOLD, (238, 206, 122, 255), shadow=(1, 1, (8, 5, 4, 220)), start_size=25, min_size=14)
    im = draw_text_in_box(im, 'копай глибше й жадібніше: 15 поверхів', (106, 527, 432, 549), FONT_SERIF_REG, (230, 222, 202, 255), start_size=15, min_size=10)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 5. ui/gameplay/settings_bg.png & settings_tutorial_bg.png (630x200 RGBA)
# ==============================================================================
p = 'ui/gameplay/settings_bg.png'
im = open_orig(p).convert('RGBA')
for box, label, sz in [
    ((18, 14, 144, 32), 'інвертувати клік', 13),
    ((18, 34, 144, 52), 'рух як бій/дія', 13),
    ((18, 54, 144, 72), 'автопідбір', 13),
    ((224, 54, 370, 72), 'вимкн. рух кліком', 13),
    ((58, 82, 224, 106), 'гучність музики', 16),
    ((58, 114, 224, 138), 'гучність ефектів', 16),
]:
    im = fill_solid_box(im, box, sample_box=(box[0], box[1], box[0]+8, box[1]+4))
    im = draw_text_in_box(im, label, box, FONT_SERIF_REG, (238, 228, 205, 255), align='right', shadow=(1, 1, (10, 8, 6, 180)), start_size=sz, min_size=9)
save_ua_png(p, im); count += 1

p = 'ui/gameplay/settings_tutorial_bg.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = fill_solid_box(im, (190, 12, 440, 64), sample_box=(140, 20, 180, 50))
    im = draw_text_in_box(im, 'Налаштування', (195, 14, 435, 58), FONT_SERIF_BOLD, (218, 178, 92, 255), shadow=(1, 1, (10, 8, 6, 200)), start_size=28, min_size=16)
    for box, label in [
        ((58, 72, 224, 96), 'гучність музики'),
        ((58, 104, 224, 128), 'гучність ефектів'),
    ]:
        im = fill_solid_box(im, box, sample_box=(box[0], box[1], box[0]+8, box[1]+4))
        im = draw_text_in_box(im, label, box, FONT_SERIF_REG, (238, 228, 205, 255), align='right', shadow=(1, 1, (10, 8, 6, 180)), start_size=16, min_size=10)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 6. ui/gameplay/config_autopickup_bg.png (478x218 RGBA) & panel_quest_bg.png (504x496 RGBA)
# ==============================================================================
p = 'ui/gameplay/config_autopickup_bg.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = fill_solid_box(im, (110, 14, 368, 46), sample_box=(40, 18, 80, 40))
    im = draw_text_in_box(im, 'налаштувати автолут', (100, 14, 378, 46), FONT_SERIF_REG, (224, 182, 86, 255), shadow=(1, 1, (12, 8, 4, 200)), start_size=23, min_size=14)
    save_ua_png(p, im); count += 1

p = 'ui/gameplay/panel_quest_bg.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = inpaint_region(im, (48, 10, 310, 58), mode='dark', delta=22, radius=5)
    im = draw_text_in_box(im, 'Твої завдання', (54, 12, 300, 52), FONT_SERIF_BOLD, (36, 24, 14, 255), start_size=28, min_size=16)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 7. ui/startup/startup_bg.png (+ expansion + expansion3) (640x480 RGB)
# ==============================================================================
btn_quit = Image.open(os.path.join(OUT, 'ui/startup/startup_but_quit0.png')).convert('RGBA')
btn_mods = Image.open(os.path.join(OUT, 'ui/startup/startup_but_mods0.png')).convert('RGBA')
btn_start = Image.open(os.path.join(OUT, 'ui/startup/startup_but_start0.png')).convert('RGBA')

for p in ('ui/startup/startup_bg.png', 'expansion/ui/startup/startup_bg.png', 'expansion3/ui/startup/startup_bg.png'):
    if not os.path.exists(p): continue
    im = open_orig(p).convert('RGBA')
    # Clean full label regions cleanly with exact dark brown panel color sampled from (48, 305..355)
    im = fill_solid_box(im, (46, 300, 191, 366), sample_box=(44, 305, 58, 355))
    im = fill_solid_box(im, (220, 318, 398, 356), sample_box=(220, 300, 380, 315))
    im = fill_solid_box(im, (66, 370, 238, 422), sample_box=(44, 375, 64, 415))
    im = fill_solid_box(im, (554, 370, 616, 422), sample_box=(585, 372, 614, 380))
    for box, label, align, sz in [
        ((48, 303, 189, 321), 'повний екран?', 'right', 13),
        ((48, 324, 189, 342), 'плавне масшт.?', 'right', 13),
        ((48, 345, 189, 363), 'дальтонізм?', 'right', 13),
        ((222, 322, 396, 350), 'роздільність екрана', 'center', 17),
        ((68, 372, 236, 394), 'гучність музики', 'right', 16),
        ((68, 397, 236, 419), 'гучність ефектів', 'right', 16),
        ((556, 372, 614, 394), 'тихо', 'left', 14),
        ((556, 397, 614, 419), 'тихо', 'left', 14),
    ]:
        im = draw_text_in_box(im, label, box, FONT_SERIF_REG, (238, 228, 204, 255), align=align, shadow=(1, 1, (10, 8, 6, 180)), start_size=sz, min_size=9)
    im.alpha_composite(btn_quit, (42, 434))
    im.alpha_composite(btn_mods, (272, 434))
    im.alpha_composite(btn_start, (374, 428))
    save_ua_png(p, im); count += 1

# ==============================================================================
# 8. expansion3/ui/gameplay/dialog_arcane_address.png (382x304 RGBA)
# ==============================================================================
p = 'expansion3/ui/gameplay/dialog_arcane_address.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = inpaint_region(im, (40, 42, 342, 76), mode='dark', delta=25, radius=4)
    im = draw_text_in_box(im, 'Ви знайшли Таємничу адресу.', (36, 42, 346, 76), FONT_SERIF_BOLD, (26, 18, 12, 255), start_size=21, min_size=13)
    im = inpaint_region(im, (40, 198, 346, 246), mode='dark', delta=22, radius=4)
    im = draw_text_in_box(im, 'Це може стати десь у пригоді.', (38, 198, 344, 220), FONT_SERIF_BOLD, (26, 18, 12, 255), start_size=16, min_size=11)
    im = draw_text_in_box(im, '(Дружня порада — краще запишіть це.)', (36, 222, 346, 244), FONT_SERIF_REG, (42, 32, 22, 255), start_size=13, min_size=10)
    save_ua_png(p, im); count += 1

# ==============================================================================
# 9. ui/tutorial/tutorial_complete_bg.png & tutorial_incomplete_bg.png (600x528 RGBA)
# Reconstruct spotless cream parchment scroll interior by mirror-tiling clean left margin!
# ==============================================================================
def clean_parchment_box(im, x0, y0, x1, y1, sample_box):
    arr = np.array(im.convert('RGBA'))
    sx0, sy0, sx1, sy1 = sample_box
    base_col = np.median(arr[sy0:sy1, sx0:sx1, :3].reshape(-1, 3), axis=0)
    h, w = y1 - y0, x1 - x0
    # Smooth subtle parchment grain matching sampled tone
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 2.2, (h, w, 3))
    patch = np.clip(base_col + noise, 0, 255).astype(np.uint8)
    arr[y0:y1, x0:x1, :3] = patch
    return Image.fromarray(arr)

p = 'ui/tutorial/tutorial_complete_bg.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = clean_parchment_box(im, 158, 102, 442, 232, (162, 100, 178, 112))
    im = draw_text_in_box(im, 'Навчання\nпройдено!', (162, 106, 438, 226), FONT_SERIF_BOLD, (238, 188, 36, 255), shadow=(2, 2, (46, 28, 10, 235)), start_size=44, min_size=20)
    im = clean_parchment_box(im, 152, 254, 448, 294, (152, 256, 162, 266))
    im = draw_text_in_box(im, 'і ось тобі золота зірка!', (154, 254, 446, 292), FONT_SERIF_BOLD, (62, 44, 22, 255), shadow=(1, 1, (245, 238, 215, 160)), start_size=21, min_size=12)
    save_ua_png(p, im); count += 1

p = 'ui/tutorial/tutorial_incomplete_bg.png'
if os.path.exists(p):
    im = open_orig(p).convert('RGBA')
    im = clean_parchment_box(im, 158, 102, 442, 232, (162, 100, 178, 112))
    im = draw_text_in_box(im, 'Навчання\nпровалено', (162, 106, 438, 226), FONT_SERIF_BOLD, (198, 48, 32, 255), shadow=(2, 2, (42, 18, 10, 235)), start_size=44, min_size=20)
    save_ua_png(p, im); count += 1

print(f'Generated {count} localized big UI panel PNGs in {OUT}/')
