import os, sys, shutil

BACKUP = 'localization_ua/backup'
BUILD = 'localization_ua/build'
UA_FONT = 'localization_ua/fonts/Austin_ua.ttf'
UI_UA = 'localization_ua/ui_ua'

def apply_loc():
    # 1. Apply font
    if os.path.exists(UA_FONT):
        shutil.copy2(UA_FONT, 'fonts/Austin.ttf')
        print('Applied fonts/Austin.ttf (Ukrainian Sylfaen calibrated)')
    # 2. Apply built XMLs
    xml_count = 0
    for root_dir, _, files in os.walk(BUILD):
        for fn in files:
            if fn.endswith('.xml'):
                src = os.path.join(root_dir, fn)
                rel = os.path.relpath(src, BUILD)
                shutil.copy2(src, rel)
                xml_count += 1
    print(f'Applied {xml_count} localized XML files')
    # 3. Apply localized UI PNGs (if any)
    png_count = 0
    if os.path.exists(UI_UA):
        for root_dir, _, files in os.walk(UI_UA):
            for fn in files:
                if fn.endswith('.png') and not fn.startswith('_'):
                    src = os.path.join(root_dir, fn)
                    rel = os.path.relpath(src, UI_UA)
                    # Ensure backup of original PNG exists before overwriting!
                    bak = os.path.join(BACKUP, rel)
                    if not os.path.exists(bak) and os.path.exists(rel):
                        os.makedirs(os.path.dirname(bak), exist_ok=True)
                        shutil.copy2(rel, bak)
                    shutil.copy2(src, rel)
                    png_count += 1
    print(f'Applied {png_count} localized UI PNG files')
    # 4. Apply patched executable (if built; backup original first!)
    exe_src = os.path.join(BUILD, 'Dungeons of Dredmor.exe')
    if os.path.exists(exe_src):
        exe_bak = os.path.join(BACKUP, 'Dungeons of Dredmor.exe')
        if not os.path.exists(exe_bak) and os.path.exists('Dungeons of Dredmor.exe'):
            shutil.copy2('Dungeons of Dredmor.exe', exe_bak)
        shutil.copy2(exe_src, 'Dungeons of Dredmor.exe')
        print('Applied patched Dungeons of Dredmor.exe (13 skills + Quit/Random/Last dialogs)')

def restore_orig():
    restored = 0
    for root_dir, _, files in os.walk(BACKUP):
        for fn in files:
            src = os.path.join(root_dir, fn)
            rel = os.path.relpath(src, BACKUP)
            os.makedirs(os.path.dirname(rel) or '.', exist_ok=True)
            shutil.copy2(src, rel)
            restored += 1
    print(f'Restored {restored} original English files from {BACKUP}/')

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'apply'
    if cmd == 'apply':
        apply_loc()
    elif cmd == 'restore':
        restore_orig()
    else:
        print('Usage: python localization_ua/scripts/apply_and_restore.py [apply|restore]')
