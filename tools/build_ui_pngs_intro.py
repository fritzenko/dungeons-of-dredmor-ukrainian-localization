import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

BACKUP = 'localization_ua/backup'
OUT = 'localization_ua/ui_ua'
FONT_SERIF_BOLD = r'C:\Windows\Fonts\palab.ttf'
FONT_SERIF_REG = r'C:\Windows\Fonts\pala.ttf'
FONT_SERIF_BI = r'C:\Windows\Fonts\palabi.ttf'

def open_orig(rel_path):
    bak = os.path.join(BACKUP, rel_path)
    return Image.open(bak if os.path.exists(bak) else rel_path)

def save_ua_png(rel_path, pil_img):
    orig = open_orig(rel_path)
    out_path = os.path.join(OUT, rel_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    pil_img.convert(orig.mode).save(out_path)

def inpaint_parchment(im, box, delta=22, radius=6):
    im = im.convert('RGBA')
    arr = np.array(im)
    x0, y0, x1, y1 = box
    sub = arr[y0:y1, x0:x1, :3].copy()
    bgr = cv2.cvtColor(sub, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bg_hi = np.percentile(gray, 82)
    mask = (gray < bg_hi - delta).astype(np.uint8) * 255
    mask = cv2.dilate(mask, np.ones((4, 4), np.uint8), iterations=1)
    inp = cv2.inpaint(bgr, mask, radius, cv2.INPAINT_TELEA)
    arr[y0:y1, x0:x1, :3] = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
    return Image.fromarray(arr)

def wrap_text(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ''
    for w in words:
        test = (cur + ' ' + w).strip()
        bb = draw.textbbox((0, 0), test, font=font)
        if bb[2] - bb[0] <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

ink = (20, 14, 8, 255)

# ==============================================================================
# 1. ui/dredmor_intro1.png (800x600)
# ==============================================================================
p1 = 'ui/dredmor_intro1.png'
im1 = open_orig(p1).convert('RGBA')
im1 = inpaint_parchment(im1, (26, 48, 286, 550), delta=22, radius=6)
draw1 = ImageDraw.Draw(im1)
f_drop = ImageFont.truetype(FONT_SERIF_BOLD, 52)
f_body = ImageFont.truetype(FONT_SERIF_REG, 20)
f_bold = ImageFont.truetype(FONT_SERIF_BOLD, 21)
f_ital = ImageFont.truetype(FONT_SERIF_BI, 22)

draw1.text((34, 52), 'У', font=f_drop, fill=ink)
draw1.text((82, 58), 'сиву давнину великі', font=f_body, fill=ink)
draw1.text((82, 83), 'герої скували темного', font=f_body, fill=ink)

y = 109
rest_text = (
    "лорда Дредмора в надрах землі, щоб його зло більше ніколи не тривожило цей край. "
    "Та підступний ліч Дредмор виявився напрочуд хитрим і терплячим: він потроху "
    "послаблює свої магічні пута, готуючись знову вирватися на волю й посіяти зло у світі світла."
)
for ln in wrap_text(draw1, rest_text, f_body, 238):
    draw1.text((34, y), ln, font=f_body, fill=ink)
    y += 24

y += 14
draw1.text((34, y), 'Його треба зупинити.', font=f_bold, fill=ink)
y += 28
draw1.text((126, y), '... Знову!', font=f_ital, fill=ink)
save_ua_png(p1, im1)
print('Localized ui/dredmor_intro1.png')

# ==============================================================================
# 2. ui/dredmor_intro2.png (male) & ui/dredmor_intro2_fem.png (female) (800x600)
# ==============================================================================
for fname, is_fem in [('ui/dredmor_intro2.png', False), ('ui/dredmor_intro2_fem.png', True)]:
    im2 = open_orig(fname).convert('RGBA')
    im2 = inpaint_parchment(im2, (20, 52, 316, 174), delta=22, radius=6)
    im2 = inpaint_parchment(im2, (112, 172, 224, 214), delta=22, radius=6)
    im2 = inpaint_parchment(im2, (50, 430, 750, 580), delta=22, radius=7)
    d2 = ImageDraw.Draw(im2)

    d2.text((28, 52), 'З', font=ImageFont.truetype(FONT_SERIF_BOLD, 54), fill=ink)
    f2_reg = ImageFont.truetype(FONT_SERIF_REG, 22)
    f2_bold = ImageFont.truetype(FONT_SERIF_BOLD, 24)
    d2.text((76, 62), 'нову настав час', font=f2_reg, fill=ink)
    d2.text((76, 88), 'пригод і слави.', font=f2_reg, fill=ink)

    hero_line = 'Настав час для Героїні.' if is_fem else 'Настав час для Героя.'
    unfort_line = 'На жаль, ця героїня —' if is_fem else 'На жаль, цей герой —'
    d2.text((38, 120), hero_line, font=f2_bold, fill=ink)
    d2.text((38, 148), unfort_line, font=f2_reg, fill=ink)
    bb = d2.textbbox((0, 0), 'Ти.', font=ImageFont.truetype(FONT_SERIF_BOLD, 28))
    d2.text((168 - (bb[2] - bb[0]) // 2, 176), 'Ти.', font=ImageFont.truetype(FONT_SERIF_BOLD, 28), fill=ink)

    d2.text((54, 428), 'К', font=ImageFont.truetype(FONT_SERIF_BOLD, 48), fill=ink)
    f_bot = ImageFont.truetype(FONT_SERIF_REG, 20)
    if is_fem:
        bot1 = "ороль покликав тебе, аби ти довела свою доблесть, урятувала край"
        bot2 = "та його люд і стала поруч із легендарними героями, здолавши"
    else:
        bot1 = "ороль покликав тебе, аби ти довів свою доблесть, урятував край"
        bot2 = "та його люд і став поруч із легендарними героями, здолавши"
    d2.text((96, 438), bot1, font=f_bot, fill=ink)
    d2.text((96, 463), bot2, font=f_bot, fill=ink)

    f_title = ImageFont.truetype(FONT_SERIF_BOLD, 56)
    title = 'Підземелля Дредмора'
    tbb = d2.textbbox((0, 0), title, font=f_title)
    tx = 400 - (tbb[2] - tbb[0]) // 2
    d2.text((tx + 2, 500), title, font=f_title, fill=(68, 48, 32, 120))
    d2.text((tx, 498), title, font=f_title, fill=(18, 12, 8, 255))
    save_ua_png(fname, im2)
    print(f'Localized {fname}')

# ==============================================================================
# 3. ui/dredmor_outro.png (800x600 RGBA)
# ==============================================================================
p3 = 'ui/dredmor_outro.png'
if os.path.exists(p3):
    im3 = open_orig(p3).convert('RGBA')
    im3 = inpaint_parchment(im3, (108, 92, 694, 508), delta=22, radius=7)
    d3 = ImageDraw.Draw(im3)
    d3.text((116, 94), 'В', font=ImageFont.truetype(FONT_SERIF_BOLD, 52), fill=ink)
    f3 = ImageFont.truetype(FONT_SERIF_REG, 20)
    d3.text((164, 102), 'ід твого останнього удару Лорд Дредмор падає на', font=f3, fill=ink)
    d3.text((164, 128), 'землю, розсипаючись на пожмакану, висохлу купу', font=f3, fill=ink)
    d3.text((118, 154), 'кісток і лахміття; його зло запечатано... наразі.', font=f3, fill=ink)

    y = 194
    for ln in wrap_text(d3, "Тріумфально ти підіймаєшся з Підземелля назустріч вдячності люду, який відтепер може жити без страху — вільно продовжуючи капостити одне одному.", f3, 550):
        d3.text((118, y), ln, font=f3, fill=ink)
        y += 26

    y += 12
    sub = 'Та жодне зло ніколи не зникає назавжди.'
    f3b = ImageFont.truetype(FONT_SERIF_BOLD, 21)
    sbb = d3.textbbox((0, 0), sub, font=f3b)
    d3.text((400 - (sbb[2] - sbb[0]) // 2, y), sub, font=f3b, fill=ink)
    y += 38

    for ln in wrap_text(d3, "Можеш спочити, герою, бо твою справу зроблено. Зло дрімає — поки що. Та незабаром, зовсім скоро, іншого точнісінько такого героя покличуть увійти в", f3, 550):
        d3.text((118, y), ln, font=f3, fill=ink)
        y += 25

    f_title = ImageFont.truetype(FONT_SERIF_BOLD, 48)
    title = 'Підземелля Дредмора'
    tbb = d3.textbbox((0, 0), title, font=f_title)
    tx = 400 - (tbb[2] - tbb[0]) // 2
    d3.text((tx + 2, 444), title, font=f_title, fill=(68, 48, 32, 120))
    d3.text((tx, 442), title, font=f_title, fill=(18, 12, 8, 255))
    save_ua_png(p3, im3)
    print(f'Localized {p3}')
