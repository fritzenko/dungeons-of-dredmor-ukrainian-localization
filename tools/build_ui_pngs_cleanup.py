"""Runs after all other build_ui_pngs_* scripts and redraws the textures whose first version kept
traces of the English lettering, cut into a frame, or placed the text off centre.

How it works: inside a given box the real pixels of the old letters are found (they differ from the
local background), only those pixels are repaired from their surroundings, and the Ukrainian text is
placed so that its centre of mass is exactly where the centre of mass of the old line was.
"""
import os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BACKUP = 'localization_ua/backup'
OUT = 'localization_ua/ui_ua'
PALA_B = r'C:\Windows\Fonts\palab.ttf'
PALA = r'C:\Windows\Fonts\pala.ttf'
CONST_B = r'C:\Windows\Fonts\constanb.ttf'
TAHOMA = r'C:\Windows\Fonts\tahoma.ttf'


def open_orig(rel):
    b = os.path.join(BACKUP, rel)
    return Image.open(b if os.path.exists(b) else rel)


def find_letters(rgb, kind, delta, k):
    """Boolean mask of the letters in an RGB crop. kind: dark / light / both, or 'blue' for orange letters on pale paper."""
    g = rgb[:, :, 2] if kind == 'blue' else rgb.max(2) if kind == 'vivid' else cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    el = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    pad = cv2.copyMakeBorder(g, k, k, k, k, cv2.BORDER_REPLICATE)
    cut = lambda a: a[k:-k, k:-k].astype(int)
    m = np.zeros(g.shape, bool)
    if kind in ('dark', 'both', 'blue'):
        m |= cut(cv2.morphologyEx(pad, cv2.MORPH_CLOSE, el)) - g > delta
    if kind in ('light', 'both', 'vivid'):
        m |= g - cut(cv2.morphologyEx(pad, cv2.MORPH_OPEN, el)) > delta
    return m


def erase(im, box, kind='dark', delta=18, k=15, grow=2, radius=4, min_area=3, inside=False):
    """Remove the letters inside the box; returns (centre x, centre y, left, right) of what was removed."""
    x0, y0, x1, y1 = box
    a = np.array(im)
    m = find_letters(a[y0:y1, x0:x1, :3].copy(), kind, delta, k)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    for i in range(1, n):
        if st[i, 4] < min_area:
            m[lab == i] = False
    ys, xs = np.nonzero(m)
    full = np.zeros(a.shape[:2], np.uint8)
    full[y0:y1, x0:x1] = m
    if grow:
        full = cv2.dilate(full, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    lim = np.zeros_like(full)
    lim[max(0, y0 - grow):y1 + grow, max(0, x0 - grow):x1 + grow] = 1
    full = (full * lim * (a[:, :, 3] > 0 if a.shape[2] == 4 else 1)).astype(np.uint8)
    # transparent pixels carry arbitrary colours: do not let them bleed into the repair
    rgb = a[:, :, :3].copy()
    if inside:                              # repair from inside the box only: a frame right next to it must not bleed in
        full[:y0] = full[y1:] = 0
        full[:, :x0] = full[:, x1:] = 0
        part = cv2.inpaint(rgb[y0:y1, x0:x1, ::-1].copy(), full[y0:y1, x0:x1] * 255, radius, cv2.INPAINT_TELEA)
        rgb[y0:y1, x0:x1] = part[:, :, ::-1]
    else:
        rgb = cv2.inpaint(rgb[:, :, ::-1].copy(), full * 255, radius, cv2.INPAINT_TELEA)[:, :, ::-1]
    # paper and metal grain
    noise = np.random.default_rng(7).normal(0, 1.6, a.shape[:2])[:, :, None]
    sel = full > 0
    a[sel, :3] = np.clip(rgb[sel] + np.broadcast_to(noise, rgb.shape)[sel], 0, 255)
    im.paste(Image.fromarray(a))
    return (xs.min() + xs.max() + 1) / 2 + x0, ys.mean() + y0 + .5, x0 + int(xs.min()), x0 + int(xs.max()) + 1


def text_layer(size, text, font, stroke):
    l = Image.new('L', size, 0)
    d = ImageDraw.Draw(l)
    d.text((size[0] // 2, size[1] // 2), text, font=font, fill=255, anchor='mm', stroke_width=stroke)
    return l


def put(im, text, path, size, color, cx, cy, maxw, align='c', edge=None, shadow=None, stroke=0, stroke_fill=None,
        grad=None, min_size=8, maxh=None, base=None):
    while True:
        f = ImageFont.truetype(path, size)
        core = text_layer((im.width * 2, max(im.height, 120)), text, f, 0)
        b = core.getbbox()
        if (b[2] - b[0] + 2 * stroke <= maxw and (not maxh or b[3] - b[1] + 2 * stroke <= maxh)) or size <= min_size:
            break
        size -= 1
    core = core.crop(b)
    a = np.asarray(core).astype(float)
    my = (a.sum(1) * (np.arange(a.shape[0]) + .5)).sum() / a.sum()
    x = {'c': round(cx - core.width / 2), 'r': (edge or 0) - core.width, 'l': edge or 0}[align]
    y = round(cy - my) if base is None else base + ImageDraw.Draw(core).textbbox((0, 0), text, font=f, anchor='ls')[1]
    pad = stroke + 8
    big = lambda s: text_layer_at(core.width + 2 * pad, core.height + 2 * pad, text, f, s, b, core, pad)
    face = big(0)
    if shadow:
        dx, dy, col = shadow
        s = big(stroke)
        lay = Image.new('RGBA', s.size, col[:3] + (0,))
        lay.putalpha(s.point(lambda v: v * col[3] // 255))
        blit(im, lay, (x - pad + dx, y - pad + dy))
    if stroke:
        s = big(stroke)
        lay = Image.new('RGBA', s.size, stroke_fill[:3] + (0,))
        lay.putalpha(s)
        blit(im, lay, (x - pad, y - pad))
    if grad:
        h = face.size[1]
        t = np.clip((np.arange(h) - pad) / max(1, core.height - 1), 0, 1)[:, None]
        g = np.array(grad, float)
        pos = np.linspace(0, 1, len(g))
        col = np.stack([np.interp(t[:, 0], pos, g[:, c]) for c in range(3)], 1)
        arr = np.zeros((h, face.size[0], 4), np.uint8)
        arr[:, :, :3] = col[:, None, :]
        arr[:, :, 3] = np.asarray(face)
        blit(im, Image.fromarray(arr), (x - pad, y - pad))
    else:
        lay = Image.new('RGBA', face.size, tuple(color[:3]) + (0,))
        lay.putalpha(face)
        blit(im, lay, (x - pad, y - pad))
    return size


def text_layer_at(w, h, text, f, stroke, b, core, pad):
    """The same text as `core`, with a border of `pad` pixels and an optional outline."""
    W, H = 4000, 400
    l = Image.new('L', (W, H), 0)
    ImageDraw.Draw(l).text((W // 2, H // 2), text, font=f, fill=255, anchor='mm', stroke_width=stroke)
    c = Image.new('L', (W, H), 0)
    ImageDraw.Draw(c).text((W // 2, H // 2), text, font=f, fill=255, anchor='mm')
    bb = c.getbbox()
    return l.crop((bb[0] - pad, bb[1] - pad, bb[0] - pad + w, bb[1] - pad + h))


def blit(im, lay, pos):
    """alpha_composite that keeps the transparency of the texture untouched outside of the text"""
    base = Image.new('RGBA', im.size, (0, 0, 0, 0))
    base.paste(lay, pos)
    im.alpha_composite(base)


ERASE = ('kind', 'delta', 'k', 'grow', 'radius', 'min_area', 'inside')


def relabel(im, lines):
    """First remove all the old lines, then write all the new ones: neighbours do not smear into each other."""
    found = [erase(im, box, **{k: v for k, v in opt.items() if k in ERASE}) for box, _, _, _, _, opt in lines]
    for (box, text, font, size, color, opt), (ox, oy, l, r) in zip(lines, found):
        if not text:
            continue
        kw = {k: v for k, v in opt.items() if k not in ERASE + ('cx', 'cy', 'dy', 'maxw', 'align', 'edge')}
        al = opt.get('align', 'c')
        put(im, text, font, size, color, opt.get('cx', ox), opt.get('cy', oy) + opt.get('dy', 0),
            opt.get('maxw', box[2] - box[0]), al, opt.get('edge', r if al == 'r' else l), **kw)


count = 0


def save(rel, im, mode):
    global count
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    im.convert(mode).save(p)
    count += 1


def texture(rel, *lines):
    """lines: (box, text, font, size, colour, options)"""
    src = open_orig(rel)
    mode = src.mode if src.mode in ('RGB', 'RGBA') else 'RGBA'
    im = src.convert('RGBA')
    relabel(im, lines)
    save(rel, im, mode)
    return im


BLACK = (28, 20, 14)
PAPER_SHADE = (0, 1, (238, 230, 212, 120))
DARK_SHADE = (1, 1, (10, 8, 6, 200))

# ---- quest windows -------------------------------------------------------------------------------
GOLD = dict(kind='blue', delta=26, k=41, grow=3, radius=6, grad=[(255, 226, 60), (236, 140, 16)], stroke=2, stroke_fill=(64, 28, 8),
            shadow=(1, 2, (36, 18, 6, 130)))
texture('ui/gameplay/questoffer_bg.png',
        ((88, 40, 330, 94), 'Ваш квест', PALA_B, 38, None, dict(GOLD, cx=208)),
        ((58, 112, 356, 142), 'Якщо приймете його', PALA_B, 25, BLACK, dict(delta=30, k=21, grow=3, inside=True)))
texture('ui/gameplay/questcomplete_bg.png',
        ((80, 42, 391, 89), 'Квест виконано!', PALA_B, 38, None, dict(GOLD, cx=230, maxw=304)),
        ((146, 108, 315, 142), 'Ваша нагорода', PALA_B, 23, BLACK, dict(delta=30, k=21, grow=3, cx=234)))
texture('ui/gameplay/panel_quest_bg.png',
        ((50, 14, 292, 62), 'Твої завдання', PALA_B, 31, BLACK, dict(delta=40, k=25, grow=3)))

# ---- level-up window -----------------------------------------------------------------------------
# The glowing English letters hang over the curtain. Below the curtain edge the dark board is rebuilt row by row,
# above it the folds are repaired from the curtain only.
CURTAIN = [(222, 99), (240, 95), (262, 83), (277, 75), (290, 92), (310, 99), (330, 99), (360, 92), (376, 86), (396, 92), (412, 91),
           (426, 90), (440, 98), (462, 101), (482, 97), (500, 88), (517, 75), (530, 93), (550, 103), (568, 109), (590, 108)]
for rel in ('ui/gameplay/levelup_bg.png', 'ui/gameplay/levelup_bg_fem.png'):
    im = open_orig(rel).convert('RGBA')
    a = np.array(im)
    x0, y0, x1, y1 = 222, 76, 586, 161
    c = a[:, :, :3].astype(int)
    yel = ((c[:, :, 0] > 170) & (c[:, :, 1] > 160) & (c[:, :, 2] < 170) & (c[:, :, 1] - c[:, :, 2] > 90)).astype(np.uint8)
    yel[:y0] = yel[170:] = 0
    yel[:, :x0] = yel[:, x1:] = 0
    m = cv2.dilate(yel, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    m |= np.roll(m, 3, 0) | np.roll(m, 6, 0)                                                   # the shadow below the letters
    edge = np.interp(np.arange(a.shape[1]), *zip(*CURTAIN))
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    below = yy > edge[None, :]
    board = (yy >= y0) & (yy < y1) & (xx >= x0) & (xx < x1)
    clean = below & board & (m == 0) & (c.sum(2) < 260)
    prof = np.zeros((a.shape[0], 3))
    rows = [y for y in range(y0, y1) if clean[y].sum() > 8]
    for ch in range(3):
        v = np.interp(np.arange(a.shape[0]), rows, [np.median(c[y][clean[y]][:, ch]) for y in rows])
        prof[:, ch] = cv2.GaussianBlur(v.reshape(-1, 1), (1, 9), 0).ravel()
    grain = np.random.default_rng(3).normal(0, 1, a.shape[:2])
    grain = cv2.GaussianBlur(grain, (0, 0), 1.2) * 6
    # the board is darker right under the curtain
    shade = np.clip((yy - edge[None, :]) / 9.0, 0, 1) * .55 + .45
    fill = prof[:, None, :] * shade[:, :, None] + grain[:, :, None]
    upper = a[:, :, :3].copy()
    red = (c[:, :, 0] > 50) & (c[:, :, 0] > 2.2 * c[:, :, 1])
    hole = ((m > 0) | ~red) & (yy >= 60) & (yy < 125) & (xx >= 200) & (xx < 606)
    upper = cv2.inpaint(upper[:, :, ::-1].copy(), hole.astype(np.uint8) * 255, 7, cv2.INPAINT_NS)[:, :, ::-1]
    plain = cv2.inpaint(a[:, :, 2::-1].copy(), m * 255, 3, cv2.INPAINT_TELEA)[:, :, ::-1]
    corner = (yy < 84) & (xx < 245)                                         # the golden frame, not the curtain
    upper = np.where(corner[:, :, None], plain, upper)
    w = np.clip(yy - edge[None, :] + .5, 0, 1)[:, :, None]
    new = upper * (1 - w) + fill * w
    soft = cv2.GaussianBlur((m > 0).astype(np.float32), (0, 0), 1.0)[:, :, None] * board[:, :, None]
    soft = np.maximum(soft, ((m > 0) & board)[:, :, None])
    a[:, :, :3] = np.clip(c * (1 - soft) + new * soft, 0, 255)
    a[157:169, 518:542, :3] = c[157:169, 542:566]                           # the tail of "p" on the scroll edge
    im = Image.fromarray(a)
    put(im, 'Новий рівень!', PALA_B, 50, None, 402, 122, 344, grad=[(255, 248, 130), (248, 212, 56), (214, 150, 20)], stroke=3,
        stroke_fill=(22, 10, 4), shadow=(2, 3, (0, 0, 0, 150)))
    save(rel, im, 'RGBA')

# ---- skill choice, hero choice, difficulty -------------------------------------------------------
texture('ui/menus/selected_skills_panel.png',
        ((632, 4, 706, 19), 'ВИПАДКОВІ', PALA_B, 11, (214, 204, 182), dict(kind='light', delta=26, k=9, grow=1, maxw=70, shadow=(1, 1, (14, 12, 10, 220)))),
        ((716, 4, 790, 19), 'ОСТАННІ', PALA_B, 11, (214, 204, 182), dict(kind='light', delta=26, k=9, grow=1, maxw=62, shadow=(1, 1, (14, 12, 10, 220)))))
texture('ui/menus/panel_choosehero.png',
        ((80, 16, 412, 54), 'Також оберіть героя', PALA_B, 27, BLACK, dict(delta=30, k=17, grow=3)))
GREEN, RED, BROWN, SOFT = (52, 84, 30), (160, 10, 10), (92, 48, 32), (104, 62, 44)
DIFF = dict(delta=24, k=17, grow=2)
texture('ui/menus/panel_choosedifficulty107.png',
        ((136, 87, 376, 109), 'Ельфійські забавки', PALA_B, 22, GREEN, dict(DIFF, cx=255)),
        ((138, 150, 380, 173), 'Дворфська помірність', PALA_B, 22, BLACK, dict(DIFF, cx=255, maxw=234)),
        ((148, 172, 370, 186), 'практичний підхід до підземель', PALA, 14, (62, 52, 42), dict(DIFF, cx=255, dy=1)),
        ((136, 214, 350, 250), 'Шлях розбійника.', PALA_B, 27, RED, dict(DIFF, delta=50, cx=248)),
        ((190, 250, 350, 270), 'бо програвати весело', PALA_B, 15, BLACK, dict(DIFF, delta=60)),
        ((188, 311, 322, 334), 'Остаточна смерть?', PALA_B, 18, BROWN, dict(DIFF, cx=255, maxw=150)),
        ((178, 335, 330, 351), 'без завантажень після смерті', PALA, 13, SOFT, dict(DIFF, cx=255, maxw=162)),
        ((158, 402, 348, 427), 'Нема часу на ґрінд?', PALA_B, 20, BROWN, dict(DIFF)),
        ((138, 430, 366, 448), 'менші поверхи, той самий досвід', PALA, 14, SOFT, dict(DIFF)))
texture('ui/menus/panel_choosedifficulty.png',
        ((166, 99, 408, 121), 'Ельфійські забавки', PALA_B, 22, GREEN, dict(DIFF, cx=285)),
        ((168, 166, 408, 188), 'Дворфська помірність', PALA_B, 22, BLACK, dict(DIFF, cx=285, maxw=234)),
        ((178, 188, 400, 202), 'практичний підхід до підземель', PALA, 14, (62, 52, 42), dict(DIFF, cx=285, dy=1)),
        ((166, 240, 380, 276), 'Шлях розбійника.', PALA_B, 27, RED, dict(DIFF, delta=50, cx=278)),
        ((220, 276, 380, 294), 'бо програвати весело', PALA_B, 15, BLACK, dict(DIFF, delta=60)),
        ((218, 344, 352, 368), 'Остаточна смерть?', PALA_B, 18, BROWN, dict(DIFF, cx=285, maxw=150)),
        ((208, 368, 360, 385), 'без завантажень після смерті', PALA, 13, SOFT, dict(DIFF, cx=285, maxw=162)))

# ---- dialogs -------------------------------------------------------------------------------------
texture('expansion3/ui/gameplay/dialog_arcane_address.png',
        ((60, 46, 322, 70), 'Ви знайшли Таємничу адресу.', PALA_B, 20, BLACK, dict(delta=40, grow=2, maxw=290)),
        ((66, 206, 316, 228), 'Це може стати десь у пригоді.', PALA_B, 16, BLACK, dict(delta=30, grow=2)),
        ((56, 229, 326, 251), '(Дружня порада: краще запишіть це.)', PALA, 14, (42, 32, 22), dict(delta=30, grow=2)))
texture('ui/gameplay/dialog_gain.png',
        ((40, 38, 284, 67), 'Ви отримали предмет', PALA_B, 22, BLACK, dict(delta=34, grow=2)))
texture('ui/gameplay/dialog_steal.png',
        ((36, 40, 286, 67), 'Ви вкрали предмет', PALA_B, 22, BLACK, dict(delta=34, grow=2)),
        ((138, 156, 184, 175), 'цап!', PALA, 15, BLACK, dict(delta=18, k=11, grow=2, min_area=1)))
texture('ui/gameplay/inventory_quicksell0.png',
        ((66, 14, 254, 29), 'Shift — швидкий продаж', PALA_B, 13, (26, 24, 20), dict(delta=16, k=11, grow=1, cx=159, cy=21)))
texture('ui/gameplay/inventory_quicksell1.png',
        ((94, 11, 226, 29), 'швидкий продаж!', PALA_B, 14, (52, 38, 12), dict(delta=16, k=11, grow=1)))
for rel, text in (('ui/gameplay/krong_pleased.png', 'Він задоволений вами.'), ('ui/gameplay/krong_displeased.png', 'Він розгніваний на вас.')):
    texture(rel,
            ((66, 23, 314, 51), 'Хвала великому', PALA_B, 25, (26, 20, 22), dict(delta=34, k=21, grow=2, shadow=(0, 1, (220, 212, 210, 110)))),
            ((90, 68, 284, 116), 'КРОНГУ', PALA_B, 40, None, dict(kind='both', delta=26, k=33, grow=3, radius=6, cx=187, cy=91, maxw=180,
             grad=[(246, 242, 238), (198, 188, 186)], stroke=2, stroke_fill=(38, 28, 30), shadow=(1, 2, (20, 14, 16, 130)))),
            ((78, 128, 302, 153), text, PALA_B, 19, (26, 20, 22), dict(delta=34, k=17, grow=2, maxw=212, shadow=(0, 1, (215, 206, 206, 100)))))

# ---- launcher and settings -----------------------------------------------------------------------
CREAM = (236, 222, 190)
LITE = dict(kind='light', delta=22, k=15, grow=2, shadow=DARK_SHADE)
RIGHT = dict(LITE, align='r')
for rel in ('ui/startup/startup_bg.png', 'expansion/ui/startup/startup_bg.png', 'expansion3/ui/startup/startup_bg.png'):
    old = Image.open(os.path.join(OUT, rel)).convert('RGBA').crop((0, 424, 640, 480))      # three finished buttons
    im = open_orig(rel).convert('RGBA')
    relabel(im, [
        ((74, 307, 191, 325), 'повний екран?', PALA_B, 13, CREAM, RIGHT),
        ((74, 327, 191, 346), 'плавне масштаб.?', PALA_B, 13, CREAM, RIGHT),
        ((74, 347, 191, 365), 'дальтонізм?', PALA_B, 13, CREAM, RIGHT),
        ((240, 324, 401, 353), 'роздільність екрана', PALA_B, 17, CREAM, LITE),
        ((104, 374, 232, 395), 'гучність музики', PALA_B, 17, CREAM, LITE),
        ((104, 395, 232, 416), 'гучність ефектів', PALA_B, 17, CREAM, LITE),
        ((564, 374, 609, 393), 'тихо', PALA_B, 15, CREAM, LITE),
        ((564, 395, 609, 414), 'тихо', PALA_B, 15, CREAM, LITE)])
    im.paste(old, (0, 424))
    save(rel, im, open_orig(rel).mode)
texture('ui/gameplay/settings_bg.png',
        ((34, 17, 145, 33), 'інвертувати клік', PALA_B, 13, CREAM, RIGHT),
        ((16, 37, 145, 54), 'рух як бій/дія', PALA_B, 13, CREAM, RIGHT),
        ((68, 57, 145, 73), 'автолут', PALA_B, 13, CREAM, RIGHT),
        ((236, 57, 370, 73), 'вимкнути рух кліком', PALA_B, 13, CREAM, RIGHT),
        ((88, 84, 219, 103), 'гучність музики', PALA_B, 17, CREAM, LITE),
        ((88, 115, 219, 135), 'гучність ефектів', PALA_B, 17, CREAM, LITE))
ORANGE = dict(inside=True, kind='vivid', delta=30, k=41, grow=3, radius=5, grad=[(236, 172, 74), (206, 128, 44)], shadow=(1, 2, (10, 8, 4, 200)))
texture('ui/gameplay/settings_tutorial_bg.png',
        ((228, 18, 402, 62), 'Налаштування', PALA_B, 32, None, dict(ORANGE, maxw=260)),
        ((98, 74, 226, 95), 'гучність музики', PALA_B, 17, CREAM, LITE),
        ((98, 106, 226, 126), 'гучність ефектів', PALA_B, 17, CREAM, LITE))
texture('ui/gameplay/config_keys_bg.png',
        ((48, 15, 336, 47), 'налаштування клавіш', PALA_B, 27, None, ORANGE),
        ((126, 54, 192, 75), 'дія', PALA_B, 15, CREAM, LITE),
        ((328, 54, 366, 76), 'клавіша', PALA_B, 15, CREAM, dict(LITE, maxw=86)))
texture('ui/gameplay/config_autopickup_bg.png',
        ((116, 15, 346, 47), 'налаштування автолуту', PALA_B, 25, None, dict(ORANGE, maxw=300)))
texture('expansion/ui/menus/panel_choosedifficulty_expansion.png',
        ((106, 496, 402, 526), 'Царство Богів Діґґлів', PALA_B, 27, None, dict(ORANGE, k=25, grad=[(238, 196, 120), (206, 140, 62)], maxw=290)),
        ((118, 528, 394, 547), 'копай глибше й жадібніше: 15 поверхів', PALA, 15, (226, 200, 160), dict(kind='vivid', delta=24, k=13, grow=2)))

# ---- character sheet -----------------------------------------------------------------------------
V = dict(kind='vivid', delta=20, k=11, grow=1, min_size=9)
VR = dict(V, align='r')
texture('ui/gameplay/panel_char_bg.png',
        ((50, 37, 107, 48), 'опори', TAHOMA, 11, (232, 224, 212), dict(V, delta=10, k=9, min_area=1, inside=True)),
        ((14, 230, 86, 245), 'Ближній бій', TAHOMA, 11, (232, 218, 200), V),
        ((12, 248, 86, 263), 'Дальній бій', TAHOMA, 11, (232, 218, 200), V),
        ((21, 284, 61, 300), 'Рівень', PALA, 13, (235, 228, 210), V),
        ((68, 270, 121, 286), 'Воїн', PALA, 13, (226, 92, 64), dict(VR, edge=119, dy=1)),
        ((68, 286, 121, 303), 'Чарівник', PALA, 13, (112, 172, 232), dict(VR, edge=119, maxw=50)),
        ((68, 303, 121, 320), 'Розбійник', PALA, 13, (236, 214, 100), dict(VR, edge=119, maxw=50)),
        *[((40 if i == 0 else 24, 331 + 18 * i, 98, 347 + 18 * i), label, TAHOMA, 11, col, dict(VR, edge=96, maxw=56 if i == 0 else 70))
          for i, (label, col) in enumerate([('Кремезність', (232, 76, 70)), ('Мудрість', (112, 158, 234)), ('Спритність', (236, 218, 72)),
                                            ('Зухвалість', (232, 142, 54)), ('Кмітливість', (108, 204, 86)), ('Впертість', (192, 112, 224))])],
        ((48, 446, 79, 463), 'Життя', TAHOMA, 10, (232, 110, 120), dict(VR, edge=78, maxw=31)),
        ((155, 447, 189, 462), 'Мана', TAHOMA, 10, (104, 174, 232), dict(VR, inside=True, edge=187)))

# ---- title plates: one clean plate for all -------------------------------------------------------
plate = open_orig('ui/menus/title_credits.png').convert('RGBA')
erase(plate, (130, 14, 290, 56), 'light', 14, 45, 4, 6)
for rel, text in [
    ('ui/menus/title_choosedifficulty.png', 'Оберіть складність'), ('ui/menus/title_choosename.png', "Оберіть ім'я"),
    ('ui/menus/title_chooseskills.png', 'Оберіть навички'), ('ui/menus/title_loadgame.png', 'Завантажити гру'),
    ('ui/menus/title_achievements.png', 'Сумнівні досягнення'), ('ui/menus/title_credits.png', 'Титри'),
    ('ui/menus/title_manual.png', 'Посібник'), ('ui/menus/title_tutorial.png', 'Навчання'), ('ui/menus/title_tutorials.png', 'Навчання'),
    ('expansion3/ui/menus/title_menagerie.png', 'Монструозний звіринець'), ('expansion3/ui/menus/title_trophies.png', 'Трофеї та скарби')]:
    src = open_orig(rel)
    assert src.size == plate.size, rel
    im = plate.copy()
    put(im, text, PALA_B, 35, (250, 242, 236), 204, 0, 352, shadow=(2, 2, (6, 5, 4, 225)), base=45)
    save(rel, im, src.mode)
im = open_orig('ui/menus/skillchoose_skillsremaining_bg.png').convert('RGBA')
relabel(im, [((104, 11, 237, 37), 'лишилось', PALA_B, 21, (245, 240, 230), dict(kind='light', delta=14, k=25, grow=2, cx=171, base=31)),
             ((104, 37, 237, 62), 'навичок', PALA_B, 21, (245, 240, 230), dict(kind='light', delta=14, k=25, grow=2, cx=171, base=53))])
save('ui/menus/skillchoose_skillsremaining_bg.png', im, 'RGBA')

# ---- large banners -------------------------------------------------------------------------------
GOLDEN = dict(grad=[(255, 244, 150), (248, 212, 62), (206, 138, 20)], stroke=3, stroke_fill=(58, 28, 6), shadow=(3, 4, (0, 0, 0, 170)))
im = Image.new('RGBA', open_orig('ui/gameover.png').size, (0, 0, 0, 0))
put(im, 'Вітаємо!', PALA_B, 78, None, im.width / 2, 0, im.width - 24, base=84, **GOLDEN)
put(im, 'Ви померли.', PALA_B, 78, None, im.width / 2, 0, im.width - 24, base=158, **GOLDEN)
save('ui/gameover.png', im, 'RGBA')

TUT = dict(kind='blue', delta=20, k=61, grow=4, radius=6, stroke=2, stroke_fill=(70, 44, 8), shadow=(1, 2, (40, 26, 8, 120)), maxw=272, cx=298)
ONE, TWO = [(255, 190, 20), (255, 214, 40)], [(255, 232, 90), (255, 246, 150)]
texture('ui/tutorial/tutorial_complete_bg.png',
        ((168, 98, 436, 158), 'Навчання', PALA_B, 54, None, dict(TUT, grad=ONE, base=145)),
        ((166, 158, 436, 228), 'пройдено!', PALA_B, 54, None, dict(TUT, grad=TWO, base=202)),
        ((148, 262, 452, 297), 'і ось тобі золота зірка!', PALA_B, 23, (250, 242, 200),
         dict(kind='both', delta=16, k=17, grow=2, cx=299, stroke=1, stroke_fill=(74, 62, 40), shadow=(1, 2, (50, 42, 28, 150)))))
texture('ui/tutorial/tutorial_incomplete_bg.png',
        ((168, 98, 436, 158), 'Навчання', PALA_B, 54, None, dict(TUT, grad=ONE, base=145)),
        ((166, 158, 436, 214), 'провалено', PALA_B, 54, None, dict(TUT, grad=TWO, base=202)))

im = open_orig('ui/fountain_bg_drink.png').convert('RGBA')
stone = np.array(open_orig('ui/fountain_bg_text.png').convert('RGBA'))[294:332, 52:368]      # the same slab without lettering
mask = np.zeros(stone.shape[:2], np.float32)
mask[4:-4, 4:-4] = 1
a = np.array(im).astype(float)
w = cv2.GaussianBlur(mask, (0, 0), 2)[:, :, None]
a[289:327, 52:368, :3] = a[289:327, 52:368, :3] * (1 - w) + stone[:, :, :3] * w
im = Image.fromarray(a.astype(np.uint8))
put(im, 'Випити з фонтана?', PALA_B, 29, (48, 46, 42), 208, 307, 300, shadow=(0, 1, (200, 198, 190, 130)))
save('ui/fountain_bg_drink.png', im, 'RGBA')

# ---- small buttons -------------------------------------------------------------------------------
def family(rels, pick):
    """A plate without lettering: the same button carries a different word in every file."""
    return Image.fromarray(np.sort(np.stack([np.array(open_orig(r).convert('RGBA')) for r in rels]), 0)[pick])


def family_masked(rels, box, delta=14, k=17, grow=4):
    """The same for letters with a halo: every pixel is averaged over the files where no letter is near it."""
    arrs = [np.array(open_orig(r).convert('RGBA')) for r in rels]
    x0, y0, x1, y1 = box
    total, n = np.zeros(arrs[0].shape), np.zeros(arrs[0].shape[:2])
    for a in arrs:
        m = np.zeros(a.shape[:2], np.uint8)
        m[y0:y1, x0:x1] = find_letters(a[y0:y1, x0:x1, :3].copy(), 'dark', delta, k)
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1))) == 0
        total += a * m[:, :, None]
        n += m
    out = arrs[0].copy()
    ok = n > 0
    out[ok] = (total[ok] / n[ok][:, None] + .5).astype(np.uint8)
    if not ok.all():
        out[:, :, :3] = cv2.inpaint(out[:, :, 2::-1].copy(), (~ok).astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)[:, :, ::-1]
    return Image.fromarray(out)


MAIN = [('ui/menus/main_newgame', 'Нова гра'), ('ui/menus/main_loadgame', 'Завантажити'), ('ui/menus/main_tutorial', 'Навчання'),
        ('ui/menus/main_achievements', 'Досягнення'), ('ui/menus/main_highscores', 'Рекорди'), ('ui/menus/main_credits', 'Титри'),
        ('ui/menus/main_quit', 'Вихід'), ('expansion3/menus/main_collections', 'Досягнення+')]
for st in (0, 1, 2):
    bg = family_masked([f'{p}{st}.png' for p, _ in MAIN], (6, 4, 184, 29))
    for p, text in MAIN:
        im = bg.copy()
        put(im, text, PALA_B, 25, (54, 24, 6) if st == 1 else (38, 16, 14), 95, 0, 172, base=24 + (st == 2), shadow=(1, 1, (236, 222, 196, 110)))
        save(f'{p}{st}.png', im, 'RGB')

HUD = [('menu', 'Меню'), ('character', 'Герой'), ('inventory', 'Сумка'), ('skills', 'Вміння'), ('quests', 'Квести'), ('crafting', 'Крафт')]
for folder in ('ui/gameplay', 'ui/minimal'):
    for st in range(4):
        rels = [f'{folder}/game_button_{n}{st}.png' for n, _ in HUD]
        bg = family(rels, 1)
        for rel, (_, text) in zip(rels, HUD):
            im = bg.copy()
            put(im, text, PALA_B, 13, [(242, 234, 214), (255, 232, 148), (238, 214, 152), (238, 214, 152)][st], 28, 0, 46, base=17 + (st == 2),
                shadow=(1, 1, (8, 6, 4, 220)))
            save(rel, im, 'RGBA')


def button(prefix, states, text, font, size, color, base, cx=None, margin=(5, 3), **opt):
    for st in states:
        rel = f'{prefix}{st}.png'
        src = open_orig(rel)
        im = src.convert('RGBA')
        box = (margin[0], margin[1], im.width - margin[0], im.height - margin[1])
        relabel(im, [(box, text, font, size, color, dict(dict(kind='dark', delta=12, k=13, grow=2, radius=3, inside=True, base=base + (st == 2), cx=cx or im.width / 2), **opt))])
        save(rel, im, src.mode)


GOLD_SHADE = (0, 1, (250, 232, 160, 110))
PEACH = dict(kind='light', margin=(5, 2), delta=9, shadow=(1, 1, (26, 14, 8, 200)))
button('ui/crafting/filter_ingredients', (0, 1, 2), 'є інгредієнти', PALA_B, 13, (238, 220, 200), 14, **PEACH)
button('ui/crafting/filter_secret', (0, 1, 2), 'таємні рецепти', PALA_B, 13, (238, 220, 200), 14, **dict(PEACH, margin=(5, 1)))
button('ui/crafting/filter_skill', (0, 1, 2), 'є навичка', PALA_B, 13, (238, 220, 200), 14, **PEACH)
button('ui/crafting/toggle_list-grid', (0, 1), 'список/сітка', PALA_B, 13, (238, 220, 200), 13, **PEACH)
for st in (0, 1, 2):
    bg = family_masked([f'ui/dialog_gbut_{w}{st}.png' for w in ('accept', 'decline')], (6, 5, 86, 27), 30, 15, 2)
    for word, text in (('accept', 'Прийняти'), ('decline', 'Відмова')):
        im = bg.copy()
        put(im, text, PALA_B, 18, (26, 16, 8), 46, 0, 78, base=21 + (st == 2), shadow=GOLD_SHADE)
        save(f'ui/dialog_gbut_{word}{st}.png', im, 'RGB')
    im = family_masked([f'ui/crafting/{w}_but_craft{st}.png' for w in ('tinker', 'generic', 'alchemy', 'distilling', 'grinder', 'smelt', 'smith')],
                       (6, 6, 92, 30), 30, 17, 2)
    put(im, 'МАЙСТР.', CONST_B, 18, (24, 15, 7), 49, 0, 84, base=24 + (st == 2), shadow=GOLD_SHADE)
    save(f'ui/crafting/tinker_but_craft{st}.png', im, 'RGB')
button('ui/gameplay/settings_button_refresh', (0, 1), 'оновити', PALA_B, 17, (26, 14, 10), 17, k=17)
button('ui/gameplay/settings_config_keys', (0, 1, 2), 'налаштувати клавіші', PALA_B, 16, (28, 18, 8), 16, margin=(5, 2), shadow=GOLD_SHADE)
button('ui/gameplay/settings_config_pickup', (0, 1, 2), 'налаштувати автолут', PALA_B, 16, (28, 18, 8), 16, margin=(5, 2), shadow=GOLD_SHADE)
button('ui/menus/loadgame_delete', (0, 1, 2), 'видалити', PALA_B, 15, (20, 16, 16), 16, delta=26)
button('ui/menus/random_name', (0, 1, 2), "Випадкове ім'я", PALA_B, 18, (20, 20, 22), 24, margin=(12, 9), shadow=(0, 1, (225, 228, 232, 110)))

# ---- "Monster Zoo cleared" -----------------------------------------------------------------------
fem = open_orig('ui/gameplay/monster_zoo_cleared_fem.png').convert('RGBA')
slab = fem.copy()                                                           # here nothing covers the stone slab
erase(slab, (36, 100, 327, 156), 'light', 26, 41, 5, 5, inside=True)
slab = np.array(slab)
for rel in ('ui/gameplay/monster_zoo_cleared.png', 'ui/gameplay/monster_zoo_cleared_fem.png'):
    im = open_orig(rel).convert('RGBA')
    a = np.array(im)
    same = (np.abs(a.astype(int) - np.array(fem)).max(2) < 14)
    same[:100] = same[156:] = False
    same[:, :34] = same[:, 328:] = False
    a[same] = slab[same]
    title = np.zeros(a.shape[:2], bool)
    title[:76] = True
    title[76:83, :(480 if '_fem' in rel else 352)] = True
    title[76:83, (540 if '_fem' in rel else 385):] = True
    a[title] = 0
    im = Image.fromarray(a)
    put(im, 'Монстрозоопарк', PALA_B, 66, None, 290, 0, 540, base=64, grad=[(255, 24, 8), (255, 128, 18), (255, 226, 80)], stroke=3,
        stroke_fill=(32, 8, 4), shadow=(1, 3, (0, 0, 0, 120)))
    put(im, 'ЗАЧИЩЕНО!', PALA_B, 48, None, 176, 0, 262, base=143, grad=[(255, 255, 255), (232, 230, 224)], stroke=1,
        stroke_fill=(92, 86, 68), shadow=(1, 2, (40, 36, 26, 190)))
    relabel(im, [((90, 320, 346, 354), 'Кривава нагорода', PALA_B, 26, (56, 34, 34), dict(delta=30, k=19, grow=3, cx=216, maxw=250))])
    save(rel, im, 'RGBA')

print(f'Cleaned {count} localized UI PNGs in {OUT}/')
