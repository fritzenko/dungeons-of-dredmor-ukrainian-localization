import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BACKUP = 'localization_ua/backup'
OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_CONSTAN_B = r'C:\Windows\Fonts\constanb.ttf'
FONT_TAHOMA = r'C:\Windows\Fonts\tahoma.ttf'
FONT_TAHOMA_B = r'C:\Windows\Fonts\tahomabd.ttf'
FONT_IMPACT = r'C:\Windows\Fonts\impact.ttf'


def open_orig(rel):
    b = os.path.join(BACKUP, rel)
    return Image.open(b if os.path.exists(b) else rel)


def save_ua_png(rel, im):
    orig = open_orig(rel)
    out = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.convert(orig.mode).save(out)


def fit_font(font_path, text, max_w, max_h, start_size=20, min_size=7, stroke_width=0):
    d = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
    for sz in range(start_size, min_size - 1, -1):
        f = ImageFont.truetype(font_path, sz)
        bb = d.multiline_textbbox((0, 0), text, font=f, align='center', stroke_width=stroke_width)
        if (bb[2] - bb[0]) <= max_w and (bb[3] - bb[1]) <= max_h:
            return f
    return ImageFont.truetype(font_path, min_size)


def draw_centered(im, text, box, font_path, fill, shadow=None, start_size=14, min_size=7,
                  stroke_width=0, stroke_fill=None, y_nudge=0):
    im = im.convert('RGBA')
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    f = fit_font(font_path, text, x1 - x0, y1 - y0, start_size, min_size, stroke_width)
    bb = d.multiline_textbbox((0, 0), text, font=f, align='center', stroke_width=stroke_width)
    lw, lh = bb[2] - bb[0], bb[3] - bb[1]
    cx = x0 + (x1 - x0 - lw) / 2.0 - bb[0]
    cy = y0 + (y1 - y0 - lh) / 2.0 - bb[1] + y_nudge
    if shadow:
        sx, sy, scol = shadow
        d.multiline_text((cx + sx, cy + sy), text, font=f, fill=scol, align='center',
                         stroke_width=stroke_width, stroke_fill=scol if stroke_width else None)
    d.multiline_text((cx, cy), text, font=f, fill=fill, align='center',
                     stroke_width=stroke_width, stroke_fill=stroke_fill)
    return im


def make_popup(size, text, font_path, top_rgb, bot_rgb, stroke_w=2,
               stroke_rgb=(12, 8, 6, 255), glow_rgb=None, start_size=26, min_size=9):
    w, h = size
    pad_x, pad_y = 3, 2
    f = fit_font(font_path, text, w - 2 * pad_x, h - 2 * pad_y, start_size, min_size, stroke_w)
    tmp = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.multiline_textbbox((0, 0), text, font=f, align='center', stroke_width=stroke_w)
    lw, lh = bb[2] - bb[0], bb[3] - bb[1]
    cx = (w - lw) / 2.0 - bb[0]
    cy = (h - lh) / 2.0 - bb[1]

    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if glow_rgb is not None:
        gl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.multiline_text((cx, cy), text, font=f, fill=glow_rgb, align='center',
                          stroke_width=stroke_w + 2, stroke_fill=glow_rgb)
        gl = gl.filter(ImageFilter.GaussianBlur(radius=2))
        out = Image.alpha_composite(out, gl)

    # Outline
    if stroke_w > 0:
        st = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.multiline_text((cx, cy), text, font=f, fill=stroke_rgb, align='center',
                          stroke_width=stroke_w, stroke_fill=stroke_rgb)
        out = Image.alpha_composite(out, st)

    # Vertical gradient fill
    mask_im = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(mask_im)
    md.multiline_text((cx, cy), text, font=f, fill=255, align='center')
    m_arr = np.array(mask_im)
    ys, _ = np.where(m_arr > 0)
    if len(ys) > 0:
        gy0, gy1 = int(ys.min()), int(ys.max())
        span = max(1, gy1 - gy0)
        grad = np.zeros((h, w, 4), dtype=np.uint8)
        for y in range(gy0, gy1 + 1):
            t = (y - gy0) / span
            for c in range(3):
                grad[y, :, c] = int(top_rgb[c] * (1 - t) + bot_rgb[c] * t)
        grad[:, :, 3] = m_arr
        out = Image.alpha_composite(out, Image.fromarray(grad, 'RGBA'))
    return out


count = 0

# 1. inventory_sort0..2 (52x22) & 2x_inventory_sort0..2 (84x30)
for prefix, pad_x, pad_y, start_sz in [
    ('ui/gameplay/inventory_sort', 4, 3, 13),
    ('ui/gameplay/2x_inventory_sort', 6, 4, 20),
]:
    for st in (0, 1, 2):
        fn = f'{prefix}{st}.png'
        if not os.path.exists(fn): continue
        im = open_orig(fn).convert('RGBA')
        arr = np.array(im)
        w, h = im.size
        # Per-row 88th-percentile fill across interior preserves metallic sheen cleanly
        for y in range(pad_y, h - pad_y):
            arr[y, pad_x:w - pad_x, :3] = np.percentile(arr[y, pad_x:w - pad_x, :3], 88, axis=0).astype(np.uint8)
        clean = Image.fromarray(arr)
        ink = (18, 16, 14, 255) if st != 1 else (34, 18, 6, 255)
        res = draw_centered(clean, 'Сорт.!', (pad_x, pad_y - 1, w - pad_x, h - pad_y + 1),
                            FONT_SERIF_BOLD, ink, shadow=(0, 1, (220, 220, 220, 80)),
                            start_size=start_sz, min_size=8, y_nudge=(1 if st == 2 else 0))
        save_ua_png(fn, res); count += 1

# 2. ui/gameplay/bottom_craft0..2.png (75x24)
for st in (0, 1, 2):
    fn = f'ui/gameplay/bottom_craft{st}.png'
    if not os.path.exists(fn): continue
    im = open_orig(fn).convert('RGBA')
    arr = np.array(im)
    w, h = im.size
    for y in range(4, h - 4):
        arr[y, 5:w - 5, :3] = np.percentile(arr[y, 5:w - 5, :3], 80, axis=0).astype(np.uint8)
    clean = Image.fromarray(arr)
    ink = (42, 24, 12, 255) if st != 1 else (18, 10, 4, 255)
    res = draw_centered(clean, 'КРАФТ', (5, 3, w - 5, h - 3), FONT_SERIF_BOLD, ink,
                        shadow=(0, 1, (240, 200, 150, 90)), start_size=13, min_size=8)
    save_ua_png(fn, res); count += 1

# 3. ui/crafting/toggle_list-grid0..1.png (90x18)
for st in (0, 1):
    fn = f'ui/crafting/toggle_list-grid{st}.png'
    if not os.path.exists(fn): continue
    im = open_orig(fn).convert('RGBA')
    arr = np.array(im)
    w, h = im.size
    for y in range(3, h - 3):
        arr[y, 4:w - 4, :3] = np.percentile(arr[y, 4:w - 4, :3], 82, axis=0).astype(np.uint8)
    clean = Image.fromarray(arr)
    ink = (28, 18, 10, 255) if st == 0 else (18, 10, 4, 255)
    res = draw_centered(clean, 'список/сітка', (4, 2, w - 4, h - 2), FONT_TAHOMA, ink,
                        start_size=11, min_size=8)
    save_ua_png(fn, res); count += 1

# 4. ui/gameplay/skilltome_learn0..1 & skilltome_learn0000..0005 (64x64 transparent pulsing button)
learn_frames = [
    ('ui/gameplay/skilltome_learn0.png', (232, 220, 178), (186, 170, 128), (220, 200, 130, 80)),
    ('ui/gameplay/skilltome_learn1.png', (255, 246, 206), (224, 206, 148), (255, 232, 140, 150)),
    ('ui/gameplay/skilltome_learn0000.png', (232, 220, 178), (186, 170, 128), (220, 200, 130, 75)),
    ('ui/gameplay/skilltome_learn0001.png', (242, 232, 190), (200, 184, 138), (235, 215, 140, 105)),
    ('ui/gameplay/skilltome_learn0002.png', (250, 242, 200), (214, 198, 146), (250, 228, 145, 135)),
    ('ui/gameplay/skilltome_learn0003.png', (255, 250, 214), (228, 212, 158), (255, 240, 160, 165)),
    ('ui/gameplay/skilltome_learn0004.png', (250, 242, 200), (214, 198, 146), (250, 228, 145, 135)),
    ('ui/gameplay/skilltome_learn0005.png', (242, 232, 190), (200, 184, 138), (235, 215, 140, 105)),
]
for fn, top_c, bot_c, glow_c in learn_frames:
    if not os.path.exists(fn): continue
    im = make_popup((64, 64), 'Вчити!', FONT_SERIF_BOLD, top_c, bot_c,
                    stroke_w=2, stroke_rgb=(28, 18, 10, 255), glow_rgb=glow_c, start_size=18, min_size=10)
    save_ua_png(fn, im); count += 1

# 5. ui/monsterzoo.png (635x188 transparent banner)
if os.path.exists('ui/monsterzoo.png'):
    im = make_popup((635, 188), 'Монстрозоопарк!', FONT_SERIF_BOLD,
                    (255, 38, 12), (255, 214, 42), stroke_w=4,
                    stroke_rgb=(36, 6, 4, 255), glow_rgb=(220, 48, 8, 130), start_size=76, min_size=32)
    save_ua_png('ui/monsterzoo.png', im); count += 1

# 6. 13 Floating combat & event popups (ui/*.png)
popups = [
    ('ui/block.png', (80, 40), 'БЛОК', FONT_IMPACT, (255, 212, 72), (226, 118, 22), 2, (20, 10, 4, 255), None, 24),
    ('ui/caketown.png', (80, 30), 'ТОРТОГРАД', FONT_SERIF_BOLD, (255, 226, 104), (218, 144, 32), 2, (26, 14, 6, 255), None, 14),
    ('ui/corruption.png', (90, 34), 'Спаплюжено', FONT_SERIF_BOLD, (214, 132, 168), (118, 56, 86), 2, (22, 10, 18, 255), (160, 60, 120, 90), 15),
    ('ui/counter.png', (80, 40), 'Контра!', FONT_SERIF_BOLD, (242, 92, 68), (156, 28, 22), 2, (24, 8, 8, 255), None, 20),
    ('ui/crit.png', (70, 40), 'КРИТ!', FONT_IMPACT, (255, 58, 36), (168, 10, 8), 2, (24, 4, 4, 255), (220, 20, 10, 110), 23),
    ('ui/dodge.png', (70, 40), 'ухил', FONT_SERIF_BOLD, (226, 248, 255), (138, 204, 232), 2, (16, 36, 52, 255), None, 22),
    ('ui/haywire.png', (120, 40), 'СПЛЕСК!', FONT_IMPACT, (230, 190, 255), (124, 84, 244), 2, (24, 10, 56, 255), (150, 96, 255, 140), 26),
    ('ui/heroic_vandalism.png', (80, 40), 'ГЕРОЇЧНИЙ\nВАНДАЛІЗМ', FONT_TAHOMA_B, (255, 214, 72), (228, 122, 18), 1, (24, 10, 4, 255), None, 13),
    ('ui/lockpicked.png', (80, 40), 'Зламано!', FONT_SERIF_BOLD, (244, 226, 184), (194, 166, 114), 2, (26, 18, 10, 255), None, 17),
    ('ui/outofammo.png', (80, 40), 'Немає\nболтів!', FONT_SERIF_BOLD, (246, 246, 246), (186, 190, 198), 2, (16, 18, 22, 255), None, 16),
    ('ui/reflected.png', (100, 30), 'ВІДБИТО', FONT_TAHOMA_B, (184, 218, 255), (88, 138, 248), 2, (14, 22, 58, 255), (96, 152, 255, 130), 17),
    ('ui/resist.png', (72, 30), 'ОПІР', FONT_IMPACT, (164, 242, 255), (52, 176, 232), 2, (12, 36, 56, 255), (60, 192, 255, 110), 20),
    ('ui/theft.png', (64, 38), 'КРАДІЖ!', FONT_IMPACT, (186, 136, 232), (104, 56, 156), 2, (20, 8, 32, 255), None, 17),
]
for fn, sz, txt, fpath, top_c, bot_c, sw, s_rgb, gl_rgb, ssz in popups:
    if not os.path.exists(fn): continue
    im = make_popup(sz, txt, fpath, top_c, bot_c, stroke_w=sw, stroke_rgb=s_rgb, glow_rgb=gl_rgb, start_size=ssz, min_size=8)
    save_ua_png(fn, im); count += 1

print(f'Generated {count} localized gameplay button & combat popup PNGs in {OUT}/')
