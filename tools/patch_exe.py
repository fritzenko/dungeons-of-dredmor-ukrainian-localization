import os, json, re, shutil, struct

EXE_ORIG = 'localization_ua/backup/Dungeons of Dredmor.exe'
EXE_LIVE = 'Dungeons of Dredmor.exe'
EXE_BUILD = 'localization_ua/build/Dungeons of Dredmor.exe'

if not os.path.exists(EXE_ORIG):
    os.makedirs(os.path.dirname(EXE_ORIG), exist_ok=True)
    shutil.copy2(EXE_LIVE, EXE_ORIG)
    print(f'Backed up original executable -> {EXE_ORIG}')

with open('localization_ua/glossary/exe_synced_skills.json', 'r', encoding='utf-8') as f:
    SYNCED_SKILLS = json.load(f)

PATCH_STRINGS = {}
PATCH_STRINGS.update(SYNCED_SKILLS)
PATCH_STRINGS.update({
    # Monster fallback taxa (synced with monDB.xml taxa="Інше")
    "Other": "Інше",
    # Room & artifact procedural generator glue
    " of ": " — ",
    ", the ": ", ",
    " and ": " та ",
    " and is decorated with ": " і прикрашено ",
    "occasionally ": "іноді ",
    "sometimes ": "часом ",
    # Quit & Permadeath dialogs
    "Just one more game wouldn't hurt, would it?": "Ще одна партія точно не зашкодить, правда ж?",
    "Okay, you asked for it...": "Гаразд, самі напросилися...",
    "Are you 100% REALLY, REALLY sure you want to Kill This Character, Permanently, And Irrevocably?": "Ви на 100% СПРАВДІ впевнені, що хочете назавжди й безповоротно вбити цього персонажа?",
    "Are you sure you want to Just Quit? YOUR GAME WILL NOT BE SAVED AND WILL BE DELETED! (INCLUDING YOUR AUTOSAVE.) FOR REAL.": "Ви впевнені, що хочете просто вийти? ГРУ НЕ БУДЕ ЗБЕРЕЖЕНО І ЇЇ БУДЕ ВИДАЛЕНО (РАЗОМ З АВТОЗБЕРЕЖЕННЯМ)! СЕРЙОЗНО.",
    # Random Skills & Last Choice
    "Random Skills": "Випадкові навички",
    "You start the game with seven skills chosen, excitingly, at random.": "Ви починаєте гру із сімома навичками, захопливо обраними навмання.",
    "Last Choice": "Останній вибір",
    "You start the game with whatever skill picks your poor, tragic, hero started with last game. Do you think you can do better this time?": "Ви починаєте гру з тим самим набором навичок, що й ваш бідолашний герой минулого разу. Гадаєте, цього разу вийде краще?",
    # Welcome & Tutorial prompts
    "Welcome to Dungeons of Dredmor!": "Вітаємо у Підземеллях Дредмора!",
    "If you have not played the Tutorial, we strongly encourage you to work your way through it. It contains many interesting facts of information about the Dungeon that will help you on your way.": "Якщо ви ще не проходили Навчання, наполегливо радимо пройти його. Там зібрано чимало корисних відомостей про Підземелля, які стануть вам у пригоді.",
    "Welcome to the Dungeons of Dredmor! Please enjoy your stay.": "Вітаємо у Підземеллях Дредмора! Приємного перебування.",
    # Hero portrait & HUD bar tooltips
    "Our Hero": "Наш Герой",
    "Your score: %i": "Ваш рахунок: %i",
    "It's-a me, %s!": "Це ж я, %s!",
    "You've felt better.": "Бувало й краще.",
    "Oh boy, this is gonna hurt, isn't it?": "Ой лишенько, зараз буде боляче, правда ж?",
    "Experience": "Досвід",
    "You have %i out of %i of the experience needed to gain your next level.": "У вас %i з %i досвіду, потрібного для наступного рівня.",
    "Mana": "Мана",
    "You gain one point of mana every %i rounds.": "Ви відновлюєте 1 очко мани кожні %i ходів.",
    "You gain one point of mana every round.": "Ви відновлюєте 1 очко мани щоходу.",
    "Life": "Здоров'я",
    "You gain no health because you are a vampire. Go eat some people or something.": "Ви не відновлюєте здоров'я, бо ви вампір. Ідіть покусайте когось чи що.",
    "You gain one point of life every %i rounds.": "Ви відновлюєте 1 очко здоров'я кожні %i ходів.",
    "You gain one point of life every round.": "Ви відновлюєте 1 очко здоров'я щоходу.",
    "Digest Button": "Кнопка травлення",
    "Click this button to wait until you have finished digesting any food or booze that you have consumed.": "Натисніть цю кнопку, щоб зачекати, доки перетравиться вся спожита їжа чи випивка.",
    "Active Item": "Активний предмет",
    "Drop Item": "Викинути предмет",
    "Remove Skill": "Прибрати навичку",
    "Click to Add Skill": "Натисніть, щоб додати навичку",
    "Enter the Pocket Dimension.": "Увійти в Кишеньковий вимір.",
    "Leave the Pocket Dimension.": "Вийти з Кишенькового виміру.",
    # Item tooltips & actions
    "Eat To Slowly Restore Health": "З'їжте, щоб повільно відновити здоров'я",
    "Drink To Slowly Restore Spell Points": "Випийте, щоб повільно відновити ману",
    "Eat Food To Slowly Restore Health": "З'їжте їжу, щоб повільно відновити здоров'я",
    "Drink Booze To Slowly Restore Mana": "Випийте алкоголь, щоб повільно відновити ману",
    "Pick Up": "Підібрати",
    "Pick Up Trap": "Підібрати пастку",
    "Disarm Trap": "Знешкодити пастку",
    "Try to disarm the trap? You have a %i percent chance of success.": "Спробувати знешкодити пастку? Шанс успіху: %i%%.",
    "The trap is destroyed when you disarm it.": "Пастка знищується при знешкодженні.",
    "You crave the blood of innocents, not this food of mortals!": "Ви прагнете крові невинних, а не цієї їжі смертних!",
    # Armor & Weapon class labels
    "Armor": "Броня",
    "Armor (Head)": "Броня (Голова)",
    "Armor (Belt)": "Броня (Пояс)",
    "Armor (Pants)": "Броня (Штани)",
    "Armor (Gloves)": "Броня (Рукавиці)",
    "Armor (Torso)": "Броня (Тулуб)",
    "Armor (Amulet)": "Броня (Амулет)",
    "Armor (Ring)": "Броня (Перстень)",
    "Armor (Shield)": "Броня (Щит)",
    "Armor (Shoes)": "Броня (Взуття)",
    "Sword Class Weapon": "Зброя: Меч",
    "Axe Class Weapon": "Зброя: Сокира",
    "Mace Class Weapon": "Зброя: Булава",
    "Staff Class Weapon": "Зброя: Посох",
    "Crossbow Class Weapon": "Зброя: Арбалет",
    "Throwing Class Weapon": "Метальна зброя",
    "Ammunition": "Боєприпаси",
    "Dagger Class Weapon": "Зброя: Кинджал",
    "Polearm Class Weapon": "Зброя: Держакова",
    # Vendors & Dungeon Objects
    "Food Vendor": "Автомат із їжею",
    "Drink Vendor": "Автомат із напоями",
    "Bolt Dispenser": "Автомат із болтами",
    "Crafts Dispenser": "Автомат для крафту",
    "Handheld Weaponry Dispenser": "Автомат метальної зброї",
    "Purchase Goods": "Придбати товари",
    # Quest Log
    "NO QUESTS": "НЕМАЄ ЗАВДАНЬ",
    "Are you sure you wish to abandon this quest?": "Ви справді хочете відмовитися від цього завдання?",
    "There are %i members of %s remaining...": "Залишилося ще %i із %s...",
})

# Load ALL translated combat log, synced items/spells, and achievements from 09a & 09b!
FMT_RE = re.compile(r'%[0-9.\-+#]*[sidufc]')
for batch in ['localization_ua/strings/09a_exe_combat_log_ui.json', 'localization_ua/strings/09b_exe_achievements_stats.json',
              'localization_ua/strings/09c_exe_leftovers.json']:
    if not os.path.exists(batch): continue
    with open(batch, 'r', encoding='utf-8') as f:
        bdata = json.load(f)
    for k, v in bdata.items():
        en = v.get('en', '')
        ua = v.get('ua', '')
        # Allow intentional single-space replacement for English articles 'The ' / ' the '
        if not ua:
            continue
        if en in PATCH_STRINGS:
            continue
        # Verify printf format specifiers match in exact order!
        en_fmts = FMT_RE.findall(en)
        ua_fmts = FMT_RE.findall(ua)
        if en_fmts != ua_fmts:
            print(f'  [SKIP FMT MISMATCH] {k}: en={en_fmts} ua={ua_fmts} ({en!r})')
            continue
        PATCH_STRINGS[en] = ua

# Tooltip-ONLY selective patching for internal class names (leaves serialization/engine checks untouched!)
# These names are also the class identifiers in saved games: translating every reference breaks loading.
TOOLTIP_ONLY_CLASS_NAMES = {
    "Item": "Предмет",
    "Reagent": "Реагент",
    "Potion": "Зілля",
    "Food": "Їжа",
    "Wand": "Жезл",
    "Mushroom": "Гриб",
    "Gem": "Самоцвіт",
    "Trap": "Пастка",
    "Bookshelf": "Книжкова шафа",
    "Chest": "Скриня",
    "Coffin": "Труна",
    "Door": "Двері",
    "Lever": "Важіль",
    "Stairs": "Сходи",
    "BBQ": "Мангал",
}
for name in TOOLTIP_ONLY_CLASS_NAMES:
    PATCH_STRINGS.pop(name, None)

# Compared with a name that stays English in the XML data (shrine rooms, <effect type="spawn" itemname="Lockpick">)
PATCH_STRINGS.pop('Diggle Devil', None)
KEEP_ENGLISH_AT = {0x522D73}

# A lone '%' followed by '.' or a letter is a broken printf format and can crash the game
for en, ua in PATCH_STRINGS.items():
    if FMT_RE.search(en):
        assert '%' not in FMT_RE.sub('', ua).replace('%%', ''), ua

with open(EXE_ORIG, 'rb') as f:
    exe = bytearray(f.read())

pe_off = struct.unpack_from('<I', exe, 0x3c)[0]
assert exe[pe_off:pe_off+4] == b'PE\x00\x00'
num_sec = struct.unpack_from('<H', exe, pe_off + 6)[0]
opt_sz = struct.unpack_from('<H', exe, pe_off + 20)[0]
img_base = struct.unpack_from('<I', exe, pe_off + 24 + 28)[0]
sec_align, file_align = struct.unpack_from('<II', exe, pe_off + 24 + 32)
sec_off = pe_off + 24 + opt_sz

rdata_va = rdata_vsize = rdata_roff = rdata_rsize = 0
last_sec_va = last_sec_vsize = last_sec_roff = last_sec_rsize = 0
for i in range(num_sec):
    off = sec_off + i * 40
    name = bytes(exe[off:off+8]).rstrip(b'\x00').decode('ascii', 'ignore')
    vs, va, rs, ro = struct.unpack_from('<IIII', exe, off + 8)
    if name == '.rdata':
        rdata_vsize, rdata_va, rdata_rsize, rdata_roff = vs, va, rs, ro
    last_sec_va, last_sec_vsize, last_sec_roff, last_sec_rsize = va, vs, ro, rs

def align_up(val, a):
    return (val + a - 1) & ~(a - 1)

ua_sec_va = align_up(last_sec_va + last_sec_vsize, sec_align)
ua_sec_roff = align_up(last_sec_roff + last_sec_rsize, file_align)
ua_sec_size = 0x20000  # 128 KB clean PE section: strings, then the code hooks
new_sec_hdr_off = sec_off + num_sec * 40
assert all(b == 0 for b in exe[new_sec_hdr_off:new_sec_hdr_off+40])

if len(exe) < ua_sec_roff:
    exe.extend(b'\x00' * (ua_sec_roff - len(exe)))
exe.extend(b'\x00' * ua_sec_size)

hdr = struct.pack('<8sIIIIIIHHI',
    b'.ua\x00\x00\x00\x00\x00',
    ua_sec_size, ua_sec_va, ua_sec_size, ua_sec_roff,
    0, 0, 0, 0, 0x60000060   # code + data, readable + executable, never writable
)
exe[new_sec_hdr_off:new_sec_hdr_off+40] = hdr
struct.pack_into('<H', exe, pe_off + 6, num_sec + 1)
struct.pack_into('<I', exe, pe_off + 24 + 56, ua_sec_va + ua_sec_size)

# Code hooks (exe_hooks/hooks.c): text fitting, UTF-8 text input, monster lookup
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exe_hooks', 'hooks.json'), 'r', encoding='utf-8') as f:
    HOOKS = json.load(f)
HOOKS_CODE = bytes.fromhex(HOOKS['code'])
HOOKS_OFF = HOOKS['va'] - img_base - ua_sec_va
assert 0 < HOOKS_OFF and HOOKS_OFF + len(HOOKS_CODE) <= ua_sec_size
exe[ua_sec_roff + HOOKS_OFF:ua_sec_roff + HOOKS_OFF + len(HOOKS_CODE)] = HOOKS_CODE


def rel32(at, target):
    return struct.pack('<i', target - (at + 5))


def call_hook(at, name):
    return b'\xe8' + rel32(at, HOOKS['entries'][name])


def patch_code(va, old_hex, new):
    """Replace the code at va; old_hex is the start of the expected original code, the rest is padded with nops."""
    size, old = old_hex[0], bytes.fromhex(old_hex[1])
    off = va - img_base
    assert bytes(exe[off:off + len(old)]) == old, f'unexpected code at {va:08X}'
    assert len(new) <= size, f'patch at {va:08X} is too long'
    exe[off:off + size] = new.ljust(size, b'\x90')


def redirect_call(va, old_target, name):
    patch_code(va, (5, (b'\xe8' + rel32(va, old_target)).hex()), call_hook(va, name))


DRAW_LINE, DRAW_BOX, DRAW_BOX_MID, MEASURE_BOX, BOX_HEIGHT = 0x54A150, 0x54B360, 0x54BD40, 0x54B8A0, 0x54C2C0
for call_va, target, hook in [
    (0x45931B, 0x433790, 'god_statue'),        # 'Statue of the ' + name of a Diggle God
    (0x45942C, 0x433790, 'god_pray'),          # 'Pray to the ' + name
    (0x5154FD, DRAW_LINE,    'fit_skill_name'),      # skill selection: name
    (0x5155C7, DRAW_BOX,     'fit_skill_text'),      # skill selection: description
    (0x45371A, DRAW_BOX,     'fit_box'),             # "Level Up!" window: text on the scroll
    (0x452969, DRAW_BOX,     'fit_box'),             # quest offer
    (0x450A7B, BOX_HEIGHT,   'fit_reward_height'),   # quest completed: reward text
    (0x450ACA, DRAW_BOX_MID, 'fit_reward_draw'),
    (0x4ED902, DRAW_BOX,     'fit_quest_entry'),     # quest log
    (0x4EDCC2, MEASURE_BOX,  'fit_quest_measure'),
    (0x4505FF, DRAW_BOX_MID, 'fit_box_mid'),         # event windows with a caption
    (0x4508E2, DRAW_BOX_MID, 'fit_box_mid'),
    (0x454206, DRAW_BOX,     'fit_box'),             # yes/no dialogs
    (0x4551BA, DRAW_BOX,     'fit_box'),             # item dialogs
]:
    redirect_call(call_va, target, hook)

# Monster lookup: the game searches by display name, which is translated. Search by the internal name first
# (hardcoded names, spells, rooms), then by the display name (saved games store it).
FIND_MONSTER = 0x4B5590
found = [va for va in range(img_base + 0x1000, img_base + 0x1A8000)
         if exe[va - img_base] == 0xE8 and va + 5 + struct.unpack_from('<i', exe, va - img_base + 1)[0] == FIND_MONSTER]
assert len(found) == 24, len(found)
for call_va in found:
    redirect_call(call_va, FIND_MONSTER, 'find_monster')

# Regiment numbers ("Lord Dredmor's 42nd platoon"): the "nd" branch takes its length from a register,
# so it is switched off and the number falls through to the "th" suffix
patch_code(0x547102, (2, '7508'), b'\xeb\x08')

# Hero name: the forbidden character filter looked at the low byte only, so "м", "о", "п"... were rejected
patch_code(0x4B3426, (26, '32d2b03cb90ca65b00'), bytes.fromhex(
    '32d2'            #     xor   dl, dl
    'b90ca65b00'      #     mov   ecx, offset "<>:..."
    '0fb601'          # L:  movzx eax, byte ptr [ecx]
    '41'              #     inc   ecx
    '663bd8'          #     cmp   bx, ax
    '7502'            #     jne   $+4
    'b201'            #     mov   dl, 1
    '84c0'            #     test  al, al
    '75f1'))          #     jne   L
# Hero name: append the character as UTF-8
patch_code(0x4B345B, (53, '8d50018bff8a08'), (
    bytes.fromhex('0fb7c3' '50' 'ffb42480000000' '56')          # movzx eax,bx; push eax; push [len]; push esi
    + call_hook(0x4B345B + 12, 'input_name_append')
    + bytes.fromhex('83c40c' '85c0')                            # add esp,12; test eax,eax
    + b'\x0f\x84' + struct.pack('<i', 0x4B35D3 - (0x4B345B + 28))   # je  next event
    + b'\xeb' + bytes([0x4B3490 - (0x4B345B + 30)])))            # jmp redraw
# Hero name: Backspace removes a whole character
patch_code(0x4B32D4, (25, '8b4c247c8b0185c0'),
    bytes.fromhex('8b4c247c' '8b74242c' '51' '56')              # mov ecx,[len]; mov esi,[buf]; push ecx; push esi
    + call_hook(0x4B32D4 + 10, 'input_name_backspace') + bytes.fromhex('83c408'))
# Main menu text field: the same two fixes
patch_code(0x4B08B0, (58, '8b94248c00000032c9'),
    bytes.fromhex('0fb784248c000000' '50') + call_hook(0x4B08B0 + 9, 'input_menu_append') + bytes.fromhex('83c404')
    + b'\xe9' + rel32(0x4B08B0 + 17, 0x4B0627))
patch_code(0x4B05CF, (9, '8b15d8c35f0083c2ff'), call_hook(0x4B05CF, 'input_menu_backspace') + bytes.fromhex('8bd0'))

ua_cursor = 0
def alloc_ua_str(ua_text):
    global ua_cursor
    raw = ua_text.encode('utf-8')
    data = raw + b'\x00'
    assert ua_cursor + len(data) <= HOOKS_OFF, 'Out of .ua string space!'
    off = ua_sec_roff + ua_cursor
    va = img_base + ua_sec_va + ua_cursor
    exe[off:off+len(data)] = data
    ua_cursor = (ua_cursor + len(data) + 3) & ~3
    return va, len(raw)

# std::string assign / append / compare and the class name hash: all take (text, length)
LENGTH_FUNCS = {0x402820, 0x40B3B0, 0x4014E0, 0x466F50}


def takes_length(hit_off):
    """Does the next call after `push offset text` receive the text together with its length?"""
    start = hit_off + 4
    if exe[start] == 0xEB:      # the pushes of several branches share one call
        start += 2 + struct.unpack_from('<b', exe, start + 1)[0]
    elif exe[start] == 0xE9:
        start += 5 + struct.unpack_from('<i', exe, start + 1)[0]
    for p in range(start, start + 32):
        if exe[p] == 0xE8:
            target = img_base + p + 5 + struct.unpack_from('<i', exe, p + 1)[0]
            if img_base + 0x1000 <= target < img_base + 0x1A9000:
                return target in LENGTH_FUNCS
    return False


def find_len_immediate(hit_off, en_len):
    ins_off = hit_off - 1
    if en_len > 127:
        pat32 = b'\x68' + struct.pack('<I', en_len)
        idx32 = exe.rfind(pat32, max(0x1000, ins_off - 16), ins_off)
        if idx32 != -1:
            return ('imm32', idx32 + 1)
        return None
    # the usual distances first, then any other distance if the called function needs a length
    for back in (2, 3, 4, 8, 12) + (tuple(range(5, 32)) if takes_length(hit_off) else ()):
        cand = ins_off - back
        if cand >= 0x1000 and exe[cand] == 0x6a and exe[cand + 1] == en_len:
            return ('imm8', cand + 1)
    return None

VALID_OPCODES = {0x68, 0x25, 0xb8, 0xb9, 0xba, 0xbb, 0xbd, 0xbe, 0xbf}
patched_strings = 0
total_xrefs = 0
total_lens = 0
skipped_imm8 = []

for en, ua in PATCH_STRINGS.items():
    en_b = en.encode('ascii')
    en_len = len(en_b)
    needle = b'\x00' + en_b + b'\x00'
    pos = exe.find(needle, rdata_roff, rdata_roff + rdata_vsize)
    if pos == -1:
        continue
    old_va = img_base + pos + 1
    old_va_b = struct.pack('<I', old_va)
    ua_len = len(ua.encode('utf-8'))

    # Collect all xrefs first and validate every opcode + imm8 limit before mutating!
    hits = []
    p = 0x1000
    safe = True
    while True:
        hit = exe.find(old_va_b, p, 0x1a9000)
        if hit == -1: break
        if img_base + hit in KEEP_ENGLISH_AT:
            p = hit + 4
            continue
        op = exe[hit - 1]
        is_c7 = (hit >= 3 and exe[hit-3] == 0xc7) or (hit >= 4 and exe[hit-4] == 0xc7) or (hit >= 7 and exe[hit-7] == 0xc7)
        if op in VALID_OPCODES or is_c7:
            len_fix = find_len_immediate(hit, en_len) if op == 0x68 else None
            if len_fix and len_fix[0] == 'imm8' and ua_len > 127:
                skipped_imm8.append((en, ua_len))
                safe = False
                break
            # length in a register: only a text of exactly the same size is safe
            assert op != 0x68 or len_fix or ua_len == en_len or not takes_length(hit), (hex(img_base + hit), en, ua_len)
            hits.append((hit, len_fix))
        else:
            safe = False
            break
        p = hit + 4

    if not safe or not hits:
        continue

    new_va, _ = alloc_ua_str(ua)
    new_va_b = struct.pack('<I', new_va)
    for hit, len_fix in hits:
        exe[hit:hit+4] = new_va_b
        total_xrefs += 1
        if len_fix:
            kind, loff = len_fix
            if kind == 'imm8':
                exe[loff] = ua_len
            else:
                struct.pack_into('<I', exe, loff, ua_len)
            total_lens += 1
    patched_strings += 1

# Tooltip-only class labels (`Item`, `Reagent`, `Potion`, `Wand`, `Mushroom`, `Gem`, `Trap`)
tooltip_patched = 0
for en, ua in TOOLTIP_ONLY_CLASS_NAMES.items():
    en_b = en.encode('ascii')
    en_len = len(en_b)
    pos = exe.find(b'\x00' + en_b + b'\x00', rdata_roff, rdata_roff + rdata_vsize)
    if pos == -1: continue
    old_va = img_base + pos + 1
    sig = bytes([0x6a, en_len, 0xc7, 0x46, 0x18, 0x0f, 0x00, 0x00, 0x00, 0x89, 0x46, 0x14, 0x68]) + struct.pack('<I', old_va)
    hit = exe.find(sig, 0x1000, 0x1a9000)
    if hit != -1:
        new_va, ua_len = alloc_ua_str(ua)
        assert ua_len <= 127
        exe[hit + 1] = ua_len
        exe[hit + 13:hit + 17] = struct.pack('<I', new_va)
        tooltip_patched += 1
        print(f'  [TOOLTIP-ONLY] {en:10s} -> {ua:12s} @ {hex(0x400000+hit)}')

os.makedirs(os.path.dirname(EXE_BUILD), exist_ok=True)
with open(EXE_BUILD, 'wb') as f:
    f.write(exe)

print(f'\nBuilt {EXE_BUILD}: {patched_strings} UI/Log/Achievement/Item/Spell strings ({total_xrefs} xrefs, {total_lens} std::string lens), {tooltip_patched} tooltip-only classes, used {ua_cursor}/{HOOKS_OFF}B of .ua strings, {len(HOOKS_CODE)}B of hooks.')
if skipped_imm8:
    print(f'  [WARN] Skipped {len(skipped_imm8)} imm8 > 127B strings:', skipped_imm8[:10])
