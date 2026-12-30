import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_CONSTAN_B = r'C:\Windows\Fonts\constanb.ttf'
FONT_CONSTAN_R = r'C:\Windows\Fonts\constan.ttf'

def save_ua_png(rel_path, pil_img):
    orig = Image.open(rel_path)
    out_path = os.path.join(OUT, rel_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if orig.mode in ('RGB', 'RGBA'):
        pil_img = pil_img.convert(orig.mode)
    else:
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

def draw_centered_text(im, text, box, font_path, fill, shadow=None, start_size=36, min_size=9, y_nudge=0):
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
            sx, sy, scol = shadow
            draw.text((cx + sx, ty + sy), ln, font=f, fill=scol)
        draw.text((cx, ty), ln, font=f, fill=fill)
        cy += lh + gap
    return im

def clean_plate_by_row_deviation(im, margin_x=6, margin_y=4, delta=18):
    """Remove BOTH dark text AND light emboss/halo pixels relative to each row's median tone."""
    rgba = im.convert('RGBA')
    arr = np.array(rgba)
    bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape
    mask = np.zeros((h, w), dtype=np.uint8)
    inner = gray[margin_y:h-margin_y, margin_x:w-margin_x]
    # Use 60th percentile per row (or median of outer clean columns) as clean plate tone
    if inner.shape[1] >= 16:
        clean_cols = np.concatenate([inner[:, :6], inner[:, -6:]], axis=1)
        row_ref = np.median(clean_cols, axis=1, keepdims=True)
    else:
        row_ref = np.median(inner, axis=1, keepdims=True)
    diff = np.abs(inner - row_ref)
    mask[margin_y:h-margin_y, margin_x:w-margin_x] = (diff > delta).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
    inpainted = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
    arr[:, :, :3] = cv2.cvtColor(inpainted, cv2.COLOR_BGR2RGB)
    return Image.fromarray(arr)

def make_tiled_strip(src_arr, x_start, x_end, y_start, y_end, target_x0, target_x1):
    """Mirror-tile a spotless texture strip horizontally across a target region."""
    strip = src_arr[y_start:y_end, x_start:x_end]
    mirror = strip[:, ::-1]
    pair = np.concatenate([strip, mirror], axis=1)
    tw = target_x1 - target_x0
    reps = (tw // pair.shape[1]) + 2
    tiled = np.tile(pair, (1, reps, 1))[:, :tw]
    return tiled

count = 0

# ==============================================================================
# GROUP A: Main menu parchment buttons (190x32 RGB, states 0, 1, 2)
# Use pixel-wise MEDIAN across all 7 main menu buttons -> spotless blank parchment!
# ==============================================================================
main_buttons = [
    ('ui/menus/main_newgame', 'Нова гра'),
    ('ui/menus/main_loadgame', 'Завантажити'),
    ('ui/menus/main_tutorial', 'Навчання'),
    ('ui/menus/main_achievements', 'Досягнення'),
    ('ui/menus/main_highscores', 'Рекорди'),
    ('ui/menus/main_credits', 'Титри'),
    ('ui/menus/main_quit', 'Вихід'),
    ('expansion3/menus/main_collections', 'Досягнення+'),
]

for state in (0, 1, 2):
    # Take spotless left strip (x=5..46) from main_quit (text only in center ~65..125) and tile cleanly inside!
    q_arr = np.array(Image.open(f'ui/menus/main_quit{state}.png').convert('RGB'))
    # Also verify by taking pixel-wise 65th percentile across all 7 buttons, then cleaning center with quit's spotless margins
    all_refs = [np.array(Image.open(f'ui/menus/main_{k}{state}.png').convert('RGB'))
                for k in ('quit', 'credits', 'tutorial', 'newgame', 'loadgame', 'highscores', 'achievements')]
    med = np.median(np.stack(all_refs, axis=0), axis=0).astype(np.uint8)
    # Replace interior x=14..176, y=3..29 with mirror-tiled spotless parchment from quit's clean left strip (x=14..58)
    tiled = make_tiled_strip(q_arr, 14, 58, 3, 29, 14, 176)
    blank = q_arr.copy()
    blank[3:29, 14:176] = tiled
    blank_bg = Image.fromarray(blank)

    ink = (26, 15, 7, 255) if state != 1 else (54, 24, 6, 255)
    shad = (1, 1, (245, 232, 200, 130)) if state == 1 else (1, 1, (230, 215, 185, 85))
    yn = 1 if state == 2 else 0
    for prefix, label in main_buttons:
        p = f'{prefix}{state}.png'
        if not os.path.exists(p): continue
        res = draw_centered_text(blank_bg.copy(), label, (10, 4, 180, 28), FONT_SERIF_BOLD, ink, shadow=shad, start_size=21, min_size=13, y_nudge=yn)
        save_ua_png(p, res)
        count += 1

# ==============================================================================
# GROUP B: Menu Title Plaques (408x68 RGBA)
# Recover 100% spotless dark slate plaque from clean left area of title_credits.png!
# ==============================================================================
cred_rgba = np.array(Image.open('ui/menus/title_credits.png').convert('RGBA'))
blank_title_arr = cred_rgba.copy()
# In title_credits.png (408x68), "Credits" is centered around x=140..270; x=20..120, y=10..58 is 100% pure slate!
tiled_slate = make_tiled_strip(cred_rgba, 20, 118, 10, 58, 20, 388)
blank_title_arr[10:58, 20:388] = tiled_slate
blank_title = Image.fromarray(blank_title_arr)

titles = [
    ('ui/menus/title_choosedifficulty.png', 'Оберіть складність'),
    ('ui/menus/title_choosename.png', "Оберіть ім'я"),
    ('ui/menus/title_chooseskills.png', 'Оберіть навички'),
    ('ui/menus/title_loadgame.png', 'Завантажити гру'),
    ('ui/menus/title_achievements.png', 'Сумнівні досягнення'),
    ('ui/menus/title_credits.png', 'Титри'),
    ('ui/menus/title_manual.png', 'Посібник'),
    ('ui/menus/title_tutorial.png', 'Навчання'),
    ('ui/menus/title_tutorials.png', 'Навчання'),
    ('expansion3/ui/menus/title_menagerie.png', 'Монструозний звіринець'),
    ('expansion3/ui/menus/title_trophies.png', 'Трофеї та скарби'),
]
for p, label in titles:
    if not os.path.exists(p): continue
    res = draw_centered_text(blank_title.copy(), label, (22, 12, 386, 56), FONT_SERIF_REG, (246, 242, 232, 255), shadow=(2, 2, (8, 6, 5, 225)), start_size=33, min_size=18)
    save_ua_png(p, res)
    count += 1

# ==============================================================================
# GROUP C: Small Labels & Stone/Dark Menu Elements
# ==============================================================================
for st in (0, 1, 2):
    p = f'ui/menus/random_name{st}.png'
    if os.path.exists(p):
        bg = clean_plate_by_row_deviation(Image.open(p), margin_x=10, margin_y=7, delta=16)
        res = draw_centered_text(bg, "Випадкове ім'я", (8, 6, 156, 32), FONT_SERIF_REG, (20, 20, 22, 255), shadow=(0, 1, (225, 228, 232, 110)), start_size=18, min_size=11, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

for st in (0, 1, 2):
    p = f'ui/menus/loadgame_delete{st}.png'
    if os.path.exists(p):
        bg = clean_plate_by_row_deviation(Image.open(p), margin_x=6, margin_y=4, delta=16)
        res = draw_centered_text(bg, 'видалити', (5, 3, 100, 21), FONT_SERIF_REG, (22, 16, 14, 255), start_size=14, min_size=10, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res); count += 1

for p, label in [
    ('expansion3/ui/menus/label_achievements.png', 'ДОСЯГНЕННЯ'),
    ('expansion3/ui/menus/label_menagerie.png', 'ЗВІРИНЕЦЬ'),
    ('expansion3/ui/menus/label_trophies.png', 'ТРОФЕЇ'),
]:
    if os.path.exists(p):
        im = Image.open(p).convert('RGBA')
        bg = Image.new('RGBA', im.size, (8, 8, 8, 255))
        res = draw_centered_text(bg, label, (3, 1, im.width - 3, im.height - 1), FONT_CONSTAN_B, (240, 236, 226, 255), start_size=12, min_size=8)
        save_ua_png(p, res); count += 1

# skillchoose_skillsremaining_bg.png (320x72 RGBA — dark box on left: x=10..248, y=8..64!)
p = 'ui/menus/skillchoose_skillsremaining_bg.png'
if os.path.exists(p):
    im = Image.open(p).convert('RGBA')
    arr = np.array(im)
    # Find the exact dark inner rectangle of the left box (x: 12..246, y: 10..62) and fill cleanly with solid dark bg
    bg_col = np.median(arr[10:15, 14:30, :3].reshape(-1, 3), axis=0).astype(np.uint8)
    arr[10:62, 12:246, :3] = bg_col
    im_clean = Image.fromarray(arr)
    res = draw_centered_text(im_clean, 'залишилось\nнавичок', (14, 10, 244, 62), FONT_SERIF_REG, (245, 240, 228, 255), shadow=(1, 1, (0, 0, 0, 210)), start_size=22, min_size=12)
    save_ua_png(p, res); count += 1

# panel_choosehero.png (480x224 RGBA)
p = 'ui/menus/panel_choosehero.png'
if os.path.exists(p):
    im = Image.open(p).convert('RGBA')
    sub = im.crop((46, 10, 434, 54))
    sub_clean = clean_plate_by_row_deviation(sub, margin_x=4, margin_y=3, delta=20)
    im.paste(sub_clean, (46, 10))
    res = draw_centered_text(im, 'Також оберіть героя', (52, 10, 428, 52), FONT_SERIF_REG, (24, 18, 12, 255), start_size=27, min_size=16)
    save_ua_png(p, res); count += 1

# ==============================================================================
# GROUP D: Brass / Gold / Parchment Action Buttons (all states 0..2)
# ==============================================================================
brass_buttons = [
    ('ui/startup/startup_but_start', (0, 1), 'ПОЧАТИ ГРУ', 20),
    ('ui/startup/startup_but_basic', (0, 1), 'БАЗОВИЙ ЗАПУСК', 16),
    ('ui/startup/startup_but_mods', (0, 1), 'МОДИ', 16),
    ('ui/startup/startup_but_quit', (0, 1), 'ВИХІД', 17),
    ('ui/tutorial/back_to_menu', (0, 1, 2), 'ДО МЕНЮ', 21),
    ('ui/tutorial/next_tutorial', (0, 1, 2), 'ДАЛІ', 21),
    ('ui/tutorial/retry', (0, 1, 2), 'ЩЕ РАЗ', 21),
    ('ui/gameplay/settings_button_return', (0, 1, 2), 'ПОВЕРНУТИСЯ', 20),
    ('ui/gameplay/settings_button_savegame', (0, 1, 2), 'ЗБЕРЕГТИ ГРУ', 20),
    ('ui/gameplay/settings_button_saveandquit', (0, 1, 2), 'ЗБЕРЕГТИ Й ВИЙТИ', 18),
    ('ui/gameplay/settings_button_quit', (0, 1, 2), 'ВИЙТИ', 20),
    ('ui/gameplay/settings_button_justquit', (0, 1, 2), 'ПРОСТО ВИЙТИ', 19),
    ('ui/gameplay/settings_button_refresh', (0, 1, 2), 'оновити', 16),
    ('ui/gameplay/settings_config_keys', (0, 1, 2), 'налаштувати клавіші', 15),
    ('ui/gameplay/settings_config_pickup', (0, 1, 2), 'налаштувати автолут', 15),
    ('ui/gameplay/settings_save_continue', (0, 1, 2), 'ЗБЕРЕГТИ Й ДАЛІ', 18),
    ('ui/gameplay/settings_save_quit', (0, 1, 2), 'ЗБЕРЕГТИ Й ВИЙТИ', 18),
    ('ui/gameplay/settings_tutorial_exit', (0, 1, 2), 'ВИЙТИ З НАВЧАННЯ', 18),
    ('ui/gameplay/panel_quest_inprogress', (0, 1), 'у процесі', 15),
    ('ui/gameplay/panel_quest_completed', (0, 1), 'виконано', 15),
    ('ui/crafting/generic_but_craft', (0, 1, 2), 'КРАФТ', 20),
    ('ui/crafting/alchemy_but_craft', (0, 1, 2), 'ВАРИТИ', 19),
    ('ui/crafting/distilling_but_craft', (0, 1, 2), 'ГНАТИ', 19),
    ('ui/crafting/grinder_but_craft', (0, 1, 2), 'МОЛОТИ', 19),
    ('ui/crafting/lutefisk_cube_craft', (0, 1, 2), 'СКОЛЬ!', 19),
    ('ui/crafting/smelt_but_craft', (0, 1, 2), 'ПЛАВИТИ', 18),
    ('ui/crafting/smith_but_craft', (0, 1, 2), 'КУВАТИ', 19),
    ('ui/crafting/tinker_but_craft', (0, 1, 2), 'МАЙСТР.', 18),
    ('ui/crafting/findrecipe_but', (0, 1), 'Круто.', 22),
    ('expansion3/ui/crafting/craft', (0, 1, 2), 'КРАФТ', 13),
    ('expansion3/ui/crafting/encrust', (0, 1, 2), 'ІНКРУСТ.', 13),
    ('expansion3/ui/dialog_crust_ok', (0, 1, 2), 'ОК', 22),
    ('expansion3/ui/gameplay/dialog_arcane_address_confirm', (0, 1), 'Ясно.', 20),
    ('expansion3/ui/gameplay/magicbox_tileset_makeitso', (0, 1, 2), 'ЗРОБИТИ\nТАК', 13),
    ('expansion3/ui/gameplay/slipgate_engage', (0, 1, 2), 'ЗАПУСК', 18),
]

for prefix, states, label, max_sz in brass_buttons:
    for st in states:
        p = f'{prefix}{st}.png'
        if not os.path.exists(p): continue
        im = Image.open(p)
        w, h = im.size
        mx = max(4, min(7, w // 15))
        my = max(3, min(5, h // 9))
        bg = clean_plate_by_row_deviation(im, margin_x=mx, margin_y=my, delta=15)
        ink = (24, 15, 7, 255)
        shad = (0, 1, (238, 212, 148, 95))
        res = draw_centered_text(bg, label, (mx, my - 1, w - mx, h - my + 1), FONT_CONSTAN_B, ink, shadow=shad, start_size=max_sz, min_size=9, y_nudge=(1 if st == 2 else 0))
        save_ua_png(p, res)
        count += 1

for p in ('ui/gameplay/autoloot_on.png', 'ui/gameplay/autoloot_off.png'):
    if os.path.exists(p):
        im = Image.open(p)
        w, h = im.size
        bg = clean_plate_by_row_deviation(im, margin_x=3, margin_y=2, delta=16)
        res = draw_centered_text(bg, 'автолут', (2, 1, w - 2, h - 1), FONT_SERIF_BOLD, (22, 14, 8, 255), start_size=12, min_size=8)
        save_ua_png(p, res); count += 1

for st in (0, 1, 2):
    p = f'ui/crafting/filter_skill{st}.png'
    if os.path.exists(p):
        im = Image.open(p)
        w, h = im.size
        bg = clean_plate_by_row_deviation(im, margin_x=4, margin_y=3, delta=16)
        res = draw_centered_text(bg, 'є навичка', (3, 2, w - 3, h - 2), FONT_SERIF_REG, (238, 228, 212, 255), shadow=(1, 1, (20, 12, 8, 180)), start_size=12, min_size=8)
        save_ua_png(p, res); count += 1

print(f'Regenerated {count} spotless localized button/title UI PNGs in {OUT}/')
