import os
from fontTools.ttLib import TTFont

SRC_FONT = r'C:\Windows\Fonts\sylfaen.ttf'
DST_FONT = 'localization_ua/fonts/Austin_ua.ttf'

tt = TTFont(SRC_FONT)
upm = tt['head'].unitsPerEm  # 2048

# Original Austin.ttf proportions:
# asc = 0.971, desc = -0.283, lineGap = 0.090 (total = 1.344)
# Sylfaen UA glyph bounds: yMax = 1788 (0.873), yMin = -528 (-0.258)
# Setting hhea/OS2 metrics to match Austin.ttf closely while guaranteeing zero clipping:
new_asc = int(round(0.955 * upm))    # 1956 (well above ymax_UA=1788)
new_desc = int(round(-0.283 * upm))  # -580 (below ymin_UA=-528)
new_gap = int(round(0.090 * upm))    # 184

tt['hhea'].ascent = new_asc
tt['hhea'].descent = new_desc
tt['hhea'].lineGap = new_gap

if 'OS/2' in tt:
    os2 = tt['OS/2']
    os2.sTypoAscender = new_asc
    os2.sTypoDescender = new_desc
    os2.sTypoLineGap = new_gap
    os2.usWinAscent = new_asc
    os2.usWinDescent = abs(new_desc)

# Keep font name clean
os.makedirs(os.path.dirname(DST_FONT), exist_ok=True)
tt.save(DST_FONT)

# Verify saved font
verify = TTFont(DST_FONT)
cmap = verify.getBestCmap()
ua = 'АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯабвгґдеєжзиіїйклмнопрстуфхцчшщьюя'
missing = [c for c in ua if ord(c) not in cmap]
print(f'Built {DST_FONT}: upm={upm}, asc={verify["hhea"].ascent}, desc={verify["hhea"].descent}, gap={verify["hhea"].lineGap}, missing_UA={len(missing)}')
