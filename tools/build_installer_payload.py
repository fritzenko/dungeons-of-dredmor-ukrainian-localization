import os
import io
import gzip
import struct
import hashlib
import json
from PIL import Image, ImageDraw, ImageFont

BACKUP = 'localization_ua/backup'
BUILD = 'localization_ua/build'
UI_UA = 'localization_ua/ui_ua'
FONT_UA = 'localization_ua/fonts/Austin_ua.ttf'
STRINGS_DIR = 'localization_ua/strings'
INST_DIR = 'localization_ua/installer'
VERSION = '1.0.0'


def compute_exe_hunks(orig: bytes, patched: bytes):
    """Compute minimal contiguous diff hunks between orig and patched EXE.
    Buffer is zero-initialized to len(patched), so trailing zeros after orig_size are skipped."""
    hunks = []
    n_orig = len(orig)
    n_pat = len(patched)
    i = 0
    while i < n_pat:
        o_byte = orig[i] if i < n_orig else 0
        if patched[i] != o_byte:
            start = i
            # Merge hunks separated by <= 8 unchanged bytes to keep header overhead tiny
            j = i + 1
            while j < n_pat:
                ob = orig[j] if j < n_orig else 0
                if patched[j] != ob:
                    j += 1
                else:
                    # Peek ahead up to 8 bytes
                    found = False
                    for k in range(1, 9):
                        if j + k < n_pat:
                            obk = orig[j + k] if (j + k) < n_orig else 0
                            if patched[j + k] != obk:
                                j = j + k + 1
                                found = True
                                break
                    if not found:
                        break
            hunks.append((start, patched[start:j]))
            i = j
        else:
            i += 1
    return hunks


def apply_exe_hunks(orig: bytes, patched_size: int, hunks) -> bytes:
    buf = bytearray(patched_size)
    buf[:len(orig)] = orig
    for off, data in hunks:
        buf[off:off + len(data)] = data
    return bytes(buf)


def build_icon(out_ico: str):
    """Build a crisp multi-size Ukrainian Dungeons of Dredmor shield/dungeon icon."""
    size = 256
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Dark rounded heraldic badge with gold border
    d.rounded_rectangle([10, 10, 246, 246], radius=40, fill=(24, 20, 28, 255), outline=(222, 180, 82, 255), width=10)
    d.rounded_rectangle([22, 22, 234, 234], radius=30, fill=(32, 26, 38, 255), outline=(120, 92, 38, 255), width=3)

    # Ukrainian heraldic blue/yellow ribbon across top inner arc
    d.rectangle([34, 34, 128, 52], fill=(0, 91, 187, 255))
    d.rectangle([128, 34, 222, 52], fill=(255, 213, 0, 255))

    # Iconic stylized Dredmor crimson/gold "Д" monogram + pixel eyebrows motif
    font_b = ImageFont.truetype(r'C:\Windows\Fonts\palab.ttf', 132)
    bb = d.textbbox((0, 0), 'Д', font=font_b)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    cx = (size - tw) / 2 - bb[0]
    cy = 58 + (156 - th) / 2 - bb[1]
    # Shadow + gold letter
    d.text((cx + 5, cy + 6), 'Д', font=font_b, fill=(10, 6, 6, 220))
    d.text((cx, cy), 'Д', font=font_b, fill=(246, 206, 92, 255), stroke_width=4, stroke_fill=(96, 24, 16, 255))

    # Small crisp "UA" badge at bottom-right
    font_ua = ImageFont.truetype(r'C:\Windows\Fonts\tahomabd.ttf', 34)
    d.rounded_rectangle([150, 178, 228, 226], radius=10, fill=(18, 22, 32, 245), outline=(232, 192, 88, 255), width=3)
    d.text((163, 182), 'UA', font=font_ua, fill=(255, 218, 56, 255))

    im.save(out_ico, format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f'Wrote icon: {out_ico} ({os.path.getsize(out_ico):,} bytes)')


def main():
    os.makedirs(INST_DIR, exist_ok=True)
    build_icon(os.path.join(INST_DIR, 'dredmor_uk.ico'))

    # Count total translated strings across JSON tables
    total_strings = 0
    for fn in sorted(os.listdir(STRINGS_DIR)):
        if fn.endswith('.json'):
            with open(os.path.join(STRINGS_DIR, fn), encoding='utf-8') as f:
                total_strings += len(json.load(f))

    # 1. Font
    with open(FONT_UA, 'rb') as f:
        font_bytes = f.read()

    # 2. All 34 built XML files
    xml_files = []
    for root, _, files in os.walk(BUILD):
        for fn in sorted(files):
            if fn.endswith('.xml'):
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, BUILD).replace('\\', '/')
                with open(full, 'rb') as f:
                    xml_files.append((rel, f.read()))
    xml_files.sort()

    # 3. All localized UI PNG files (lossless re-compress level 9 preserving exact image mode!)
    png_files = []
    raw_png_before = 0
    raw_png_after = 0
    for root, _, files in os.walk(UI_UA):
        for fn in sorted(files):
            if fn.endswith('.png') and not fn.startswith('_'):
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, UI_UA).replace('\\', '/')
                raw_orig = open(full, 'rb').read()
                raw_png_before += len(raw_orig)
                # Try lossless optimize=True, keep smaller of original vs re-encoded
                buf = io.BytesIO()
                im = Image.open(io.BytesIO(raw_orig))
                im.save(buf, format='PNG', optimize=True, compress_level=9)
                opt_bytes = buf.getvalue()
                chosen = opt_bytes if len(opt_bytes) < len(raw_orig) else raw_orig
                raw_png_after += len(chosen)
                png_files.append((rel, chosen))
    png_files.sort()

    # 4. Binary EXE delta patch
    orig_exe = open(os.path.join(BACKUP, 'Dungeons of Dredmor.exe'), 'rb').read()
    patched_exe = open(os.path.join(BUILD, 'Dungeons of Dredmor.exe'), 'rb').read()
    orig_sha = hashlib.sha256(orig_exe).digest()
    patched_sha = hashlib.sha256(patched_exe).digest()
    hunks = compute_exe_hunks(orig_exe, patched_exe)

    # Self-verify delta produces bit-exact patched EXE!
    rebuilt = apply_exe_hunks(orig_exe, len(patched_exe), hunks)
    assert hashlib.sha256(rebuilt).digest() == patched_sha, 'EXE delta verification FAILED!'
    hunk_payload_bytes = sum(len(d) for _, d in hunks)

    # Serialize payload
    bio = io.BytesIO()
    bio.write(b'DREDMR01')
    vb = VERSION.encode('utf-8')
    bio.write(struct.pack('<H', len(vb)))
    bio.write(vb)
    bio.write(struct.pack('<I', total_strings))

    # Section 1: Font
    bio.write(struct.pack('<I', len(font_bytes)))
    bio.write(font_bytes)

    # Section 2: XML files
    bio.write(struct.pack('<I', len(xml_files)))
    for rel, data in xml_files:
        rb = rel.encode('utf-8')
        bio.write(struct.pack('<H', len(rb)))
        bio.write(rb)
        bio.write(struct.pack('<I', len(data)))
        bio.write(data)

    # Section 3: UI PNG files
    bio.write(struct.pack('<I', len(png_files)))
    for rel, data in png_files:
        rb = rel.encode('utf-8')
        bio.write(struct.pack('<H', len(rb)))
        bio.write(rb)
        bio.write(struct.pack('<I', len(data)))
        bio.write(data)

    # Section 4: EXE delta patch
    bio.write(orig_sha)
    bio.write(patched_sha)
    bio.write(struct.pack('<II', len(orig_exe), len(patched_exe)))
    bio.write(struct.pack('<I', len(hunks)))
    for off, data in hunks:
        bio.write(struct.pack('<II', off, len(data)))
        bio.write(data)

    raw_payload = bio.getvalue()
    out_dat = os.path.join(INST_DIR, 'uk_patch_payload.dat')
    with gzip.open(out_dat, 'wb', compresslevel=9) as gz:
        gz.write(raw_payload)

    gz_size = os.path.getsize(out_dat)
    print(f'Payload summary (v{VERSION}):')
    print(f'  Total strings: {total_strings:,}')
    print(f'  Font:          {len(font_bytes)/1024:.1f} KB')
    print(f'  XMLs:          {len(xml_files)} files ({sum(len(d) for _, d in xml_files)/1024:.1f} KB raw)')
    print(f'  UI PNGs:       {len(png_files)} files ({raw_png_before/1024:.1f} KB -> {raw_png_after/1024:.1f} KB lossless)')
    print(f'  EXE delta:     {len(hunks)} hunks ({hunk_payload_bytes/1024:.1f} KB raw, SHA-256 verified OK)')
    print(f'  Output file:   {out_dat} ({gz_size/1024/1024:.2f} MB gzipped / {len(raw_payload)/1024/1024:.2f} MB raw)')


if __name__ == '__main__':
    main()
