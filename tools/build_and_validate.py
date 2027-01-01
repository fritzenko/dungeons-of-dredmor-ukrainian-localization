import os, json, glob, shutil
from lxml import etree as ET
from collections import defaultdict

BACKUP = 'localization_ua/backup'
STRINGS_DIR = 'localization_ua/strings'
BUILD = 'localization_ua/build'

with open('localization_ua/glossary/exe_locked_audit.json', 'r', encoding='utf-8') as f:
    exe_audit = json.load(f)
with open('localization_ua/glossary/exe_synced_skills.json', 'r', encoding='utf-8') as f:
    EXE_SYNCED_SKILLS = json.load(f)

TAXA_MAP = {
    'Animal': 'Тварина',
    'Construct': 'Конструкт',
    'Demon': 'Демон',
    'Diggle Prince': 'Принц дігглів',
    'Other': 'Інше',
    'Undead': 'Нежить',
    'Vegetable': 'Овоч',
}

QUEST_STATUES = {
    'Monolith': 'Моноліт',
    'Eyeball Shrine': 'Вівтар очних яблук',
    'Mellow Shrine': 'Умиротворений вівтар',
}

def map_taxa(val):
    return TAXA_MAP.get(val, val)

LOCKED_ITEMS = set()   # All 43 exe items are synced via 09a_exe_combat_log_ui.json + .ua PE section!
LOCKED_SPELLS = set()  # All 5 exe spells are synced via 09a_exe_combat_log_ui.json + .ua PE section!
LOCKED_SKILLS = set()  # All 13 exe skills are synced via exe_synced_skills.json + .ua PE section!
LOCKED_ABILITIES = {'Master of Magic'}

# Load all translation JSONs
def load_translations():
    all_tr = {}
    for p in sorted(glob.glob(os.path.join(STRINGS_DIR, '*.json'))):
        with open(p, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for k, v in data.items():
            all_tr[k] = v
    return all_tr

def get_ua(tr, key, default):
    entry = tr.get(key)
    if entry and entry.get('ua') and entry['ua'].strip():
        return entry['ua']
    return default

# Parse XML cleanly preserving comments and formatting
PARSER = ET.XMLParser(remove_blank_text=False, recover=False, encoding='utf-8')

def parse_backup(rel):
    path = os.path.join(BACKUP, rel)
    with open(path, 'rb') as f:
        raw = f.read()
    # Strip UTF-8 BOM if present (e.g. scrollDB.xml)
    if raw.startswith(b'\xef\xbb\xbf'):
        raw = raw[3:]
    return ET.fromstring(raw, parser=PARSER)

def write_build(rel, root):
    out_path = os.path.join(BUILD, rel)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # Write UTF-8 without BOM (libexpat natively defaults to UTF-8!)
    xml_bytes = ET.tostring(root, encoding='utf-8', xml_declaration=False, pretty_print=False)
    with open(out_path, 'wb') as f:
        f.write(xml_bytes)

def build_all():
    tr = load_translations()
    if os.path.exists(BUILD):
        shutil.rmtree(BUILD)
    os.makedirs(BUILD, exist_ok=True)

    # Copy untouched XMLs first (branchDB, manTemplateDB, manual, soundfx, tweakDB, magicBoxRooms)
    for base in ['game', 'expansion/game', 'expansion3/game']:
        src_dir = os.path.join(BACKUP, base)
        if not os.path.exists(src_dir): continue
        for fn in os.listdir(src_dir):
            if fn.endswith('.xml'):
                rel = f'{base}/{fn}'
                dst = os.path.join(BUILD, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(os.path.join(BACKUP, rel), dst)

    # Build canonical name translation maps (EN -> UA) with strict exe-lock enforcement!
    item_map = {}       # EN item name -> UA item name
    item_map_ci = {}    # lower -> UA
    spell_map = {}      # EN spell name -> UA spell name
    spell_map_ci = {}
    skill_map = dict(EXE_SYNCED_SKILLS)      # EN skill name -> UA skill name (incl. 13 exe-synced skills!)
    ability_map = dict(EXE_SYNCED_SKILLS)    # EN ability name -> UA ability name
    ability_map_ci = {k.lower(): v for k, v in EXE_SYNCED_SKILLS.items()}
    ovr_map = {}        # overrideClassName EN -> UA

    for k, v in tr.items():
        ua = (v.get('ua') or '').strip()
        en = v.get('en', '')
        if not ua or ua == en:
            continue
        if 'itemDB.xml::item_name::' in k or k.startswith('exe_item::'):
            if en not in LOCKED_ITEMS:
                item_map[en] = ua
                item_map_ci[en.lower()] = ua
        elif '::spell_name::' in k or k.startswith('exe_spell::'):
            if en not in LOCKED_SPELLS:
                spell_map[en] = ua
                spell_map_ci[en.lower()] = ua
        elif '::skill_name::' in k:
            if en not in LOCKED_SKILLS:
                skill_map[en] = ua
        elif '::ability_name::' in k:
            if en not in LOCKED_ABILITIES:
                ability_map[en] = ua
                ability_map_ci[en.lower()] = ua
        elif k.startswith('overrideClassName::'):
            ovr_map[en] = ua

    def map_item(val):
        if not val: return val
        if val in item_map: return item_map[val]
        return item_map_ci.get(val.lower(), val)

    def map_spell(val):
        if not val: return val
        if val in spell_map: return spell_map[val]
        return spell_map_ci.get(val.lower(), val)

    def map_ability(val):
        if not val: return val
        if val in ability_map: return ability_map[val]
        return ability_map_ci.get(val.lower(), val)

    # Known original item & spell sets for disambiguating polymorphic tags like <option name>
    orig_items = set()
    orig_spells = set()
    for b in ['game', 'expansion/game', 'expansion3/game']:
        p = os.path.join(BACKUP, b, 'itemDB.xml')
        if os.path.exists(p):
            for el in parse_backup(f'{b}/itemDB.xml').findall('item'):
                if el.attrib.get('name'): orig_items.add(el.attrib['name'].lower())
        p = os.path.join(BACKUP, b, 'spellDB.xml')
        if os.path.exists(p):
            for el in parse_backup(f'{b}/spellDB.xml').findall('spell'):
                if el.attrib.get('name'): orig_spells.add(el.attrib['name'].lower())

    SPELL_BUFF_TAGS = {
        'playerhiteffectbuff', 'targethiteffectbuff', 'targetkillbuff',
        'crossbowshotbuff', 'thrownbuff', 'triggeroncast', 'triggerondodge',
        'blockbuff', 'counterbuff', 'dodgebuff', 'fountain', 'consume'
    }

    # ------------------------------------------------------------------
    # 1. text.xml (game + expansion3)
    # ------------------------------------------------------------------
    for rel in ['game/text.xml', 'expansion3/game/text.xml']:
        root = parse_backup(rel)
        for idx, el in enumerate(e for e in root if isinstance(e.tag, str)):
            tag = el.tag
            if tag == 'questionblock':
                if 'name' in el.attrib:
                    el.attrib['name'] = get_ua(tr, f'{rel}::qb_name::{idx}', el.attrib['name'])
                if 'text' in el.attrib:
                    el.attrib['text'] = get_ua(tr, f'{rel}::qb_text::{idx}', el.attrib['text'])
            elif tag == 'tooltip':
                if el.attrib.get('panel') == 'equip' and 'name' in el.attrib:
                    el.attrib['name'] = get_ua(tr, f'{rel}::tt_name::{idx}', el.attrib['name'])
                if 'text' in el.attrib:
                    el.attrib['text'] = get_ua(tr, f'{rel}::tt_text::{idx}', el.attrib['text'])
            elif tag in ('noun', 'architecture'):
                if 'text' in el.attrib:
                    el.attrib['text'] = get_ua(tr, f'{rel}::{tag}_text::{idx}', el.attrib['text'])
                if 'plural' in el.attrib:
                    el.attrib['plural'] = get_ua(tr, f'{rel}::{tag}_plural::{idx}', el.attrib['plural'])
            elif tag == 'verb':
                for attr in ('text', 'past', 'continuous'):
                    if attr in el.attrib:
                        el.attrib[attr] = get_ua(tr, f'{rel}::verb_{attr}::{idx}', el.attrib[attr])
            else:
                if 'text' in el.attrib:
                    el.attrib['text'] = get_ua(tr, f'{rel}::{tag}::{idx}', el.attrib['text'])
        write_build(rel, root)

    # ------------------------------------------------------------------
    # 2. speech.xml, quests.xml, scrollDB.xml, tutorial.xml
    # ------------------------------------------------------------------
    # speech.xml
    sp_root = parse_backup('game/speech.xml')
    for p_idx, prof in enumerate(sp_root.findall('profile')):
        for s_idx, sp in enumerate(prof.findall('speech')):
            if 'text' in sp.attrib:
                sp.attrib['text'] = get_ua(tr, f'game/speech.xml::speech::{p_idx}::{s_idx}', sp.attrib['text'])
    write_build('game/speech.xml', sp_root)

    # quests.xml
    q_root = parse_backup('game/quests.xml')
    for idx, el in enumerate(e for e in q_root if isinstance(e.tag, str)):
        if el.tag == 'item' and 'name' in el.attrib:
            el.attrib['name'] = get_ua(tr, f'game/quests.xml::item_name::{idx}', el.attrib['name'])
        elif el.tag == 'blocker' and 'text' in el.attrib:
            el.attrib['text'] = get_ua(tr, f'game/quests.xml::blocker_text::{idx}', el.attrib['text'])
            # 'Monolith' and 'Mellow Shrine' are compared in the exe: keep in sync with 09a / 09c
            el.attrib['name'] = QUEST_STATUES.get(el.attrib['name'], el.attrib['name'])
    write_build('game/quests.xml', q_root)

    # scrollDB.xml
    sc_root = parse_backup('game/scrollDB.xml')
    for idx, el in enumerate(sc_root.findall('scroll')):
        if 'name' in el.attrib:
            el.attrib['name'] = get_ua(tr, f'game/scrollDB.xml::scroll_name::{idx}', el.attrib['name'])
        casts = el.find('casts')
        if casts is not None and 'spell' in casts.attrib:
            casts.attrib['spell'] = map_spell(casts.attrib['spell'])
        desc = el.find('description')
        if desc is not None and 'text' in desc.attrib:
            desc.attrib['text'] = get_ua(tr, f'game/scrollDB.xml::scroll_desc::{idx}', desc.attrib['text'])
    write_build('game/scrollDB.xml', sc_root)

    # tutorial.xml
    tut_root = parse_backup('game/tutorial.xml')
    ITEM_TRIGGERS = {'eatfood', 'putitemininventory', 'drinkpotion', 'pickupitem', 'equipitem', 'deequipitem'}
    ABILITY_TRIGGERS = {'equipability', 'useability'}
    for t_idx, tut in enumerate(tut_root.findall('tutorial')):
        info = tut.find('info')
        if info is not None:
            if 'name' in info.attrib:
                info.attrib['name'] = get_ua(tr, f'game/tutorial.xml::info_name::{t_idx}', info.attrib['name'])
            if 'description' in info.attrib:
                info.attrib['description'] = get_ua(tr, f'game/tutorial.xml::info_desc::{t_idx}', info.attrib['description'])
        for eq in tut.findall('equip'):
            if 'name' in eq.attrib:
                eq.attrib['name'] = map_item(eq.attrib['name'])
        for ab in tut.findall('ability'):
            if 'name' in ab.attrib:
                ab.attrib['name'] = map_ability(ab.attrib['name'])
        for s_idx, sc in enumerate(tut.findall('script')):
            if 'text' in sc.attrib:
                sc.attrib['text'] = get_ua(tr, f'game/tutorial.xml::script::{t_idx}::{s_idx}', sc.attrib['text'])
            trig = sc.attrib.get('trigger', '')
            val = sc.attrib.get('value', '')
            if trig in ITEM_TRIGGERS and val:
                mapped = map_item(val)
                if mapped == val and val.endswith('s'):
                    mapped = map_item(val[:-1])
                sc.attrib['value'] = mapped
            elif trig in ABILITY_TRIGGERS and val:
                # Could be an ability, spell, or item (e.g. Makeshift Bomb / Wooden Bolt)
                if val in ability_map or val.lower() in ability_map_ci:
                    sc.attrib['value'] = map_ability(val)
                elif val in spell_map or val.lower() in spell_map_ci:
                    sc.attrib['value'] = map_spell(val)
                elif val in item_map or val.lower() in item_map_ci:
                    sc.attrib['value'] = map_item(val)
    write_build('game/tutorial.xml', tut_root)

    # ------------------------------------------------------------------
    # 3. itemDB.xml (base + exp + exp3)
    # ------------------------------------------------------------------
    for rel in ['game/itemDB.xml', 'expansion/game/itemDB.xml', 'expansion3/game/itemDB.xml']:
        root = parse_backup(rel)
        for it in root.findall('item'):
            orig_name = it.attrib.get('name', '')
            if orig_name:
                it.attrib['name'] = map_item(orig_name)
            if 'overrideClassName' in it.attrib:
                ovr = it.attrib['overrideClassName']
                it.attrib['overrideClassName'] = ovr_map.get(ovr, ovr)
            desc = it.find('description')
            if desc is not None and 'text' in desc.attrib:
                desc.attrib['text'] = get_ua(tr, f'{rel}::item_desc::{orig_name}', desc.attrib['text'])
            # Sync spell references inside item
            for sub in it.iter():
                if not isinstance(sub.tag, str): continue
                t = sub.tag.lower()
                if t in ('casts', 'potion', 'wand') and 'spell' in sub.attrib:
                    sub.attrib['spell'] = map_spell(sub.attrib['spell'])
                elif t == 'trap' and 'casts' in sub.attrib:
                    sub.attrib['casts'] = map_spell(sub.attrib['casts'])
                elif t in ('weapon', 'armour') and 'hit' in sub.attrib:
                    sub.attrib['hit'] = map_spell(sub.attrib['hit'])
                elif t == 'food' and 'effect' in sub.attrib:
                    sub.attrib['effect'] = map_spell(sub.attrib['effect'])
                elif t in SPELL_BUFF_TAGS and 'name' in sub.attrib:
                    sub.attrib['name'] = map_spell(sub.attrib['name'])
                if 'taxa' in sub.attrib:
                    sub.attrib['taxa'] = map_taxa(sub.attrib['taxa'])
        for pw in root.findall('power'):
            pname = pw.attrib.get('name', '')
            if 'description' in pw.attrib:
                pw.attrib['description'] = get_ua(tr, f'{rel}::power_desc::{pname}', pw.attrib['description'])
            if 'spell' in pw.attrib:
                pw.attrib['spell'] = map_spell(pw.attrib['spell'])
        write_build(rel, root)

    # ------------------------------------------------------------------
    # 4. craftDB.xml (base + exp + exp3) — pure cross-ref sync!
    # ------------------------------------------------------------------
    for rel in ['game/craftDB.xml', 'expansion/game/craftDB.xml', 'expansion3/game/craftDB.xml']:
        root = parse_backup(rel)
        for el in root.iter():
            if not isinstance(el.tag, str): continue
            if el.tag in ('input', 'output') and 'name' in el.attrib:
                el.attrib['name'] = map_item(el.attrib['name'])
        write_build(rel, root)

    # ------------------------------------------------------------------
    # 5. encrustDB.xml (expansion3)
    # ------------------------------------------------------------------
    enc_root = parse_backup('expansion3/game/encrustDB.xml')
    for u_idx, ue in enumerate(enc_root.findall('unstableEffect')):
        orig_u = ue.attrib.get('name', '')
        if orig_u:
            ue.attrib['name'] = get_ua(tr, f'unstable_name::{u_idx}::{orig_u}', orig_u)
        if 'spell' in ue.attrib:
            ue.attrib['spell'] = map_spell(ue.attrib['spell'])
    for e_idx, enc in enumerate(enc_root.findall('encrust')):
        orig_e = enc.attrib.get('name', '')
        if orig_e:
            enc.attrib['name'] = get_ua(tr, f'encrust_name::{e_idx}::{orig_e}', orig_e)
        desc = enc.find('description')
        if desc is not None and 'text' in desc.attrib:
            desc.attrib['text'] = get_ua(tr, f'encrust_desc::{e_idx}::{orig_e}', desc.attrib['text'])
        for w_idx, ew in enumerate(enc.findall('encrustwith')):
            if 'name' in ew.attrib:
                ew.attrib['name'] = get_ua(tr, f'encrustwith::{e_idx}::{w_idx}', ew.attrib['name'])
        for inp in enc.findall('input'):
            if 'name' in inp.attrib:
                inp.attrib['name'] = map_item(inp.attrib['name'])
        for sub in enc.iter():
            if not isinstance(sub.tag, str): continue
            t = sub.tag.lower()
            if t in SPELL_BUFF_TAGS and 'name' in sub.attrib:
                sub.attrib['name'] = map_spell(sub.attrib['name'])
            elif t == 'power' and 'spell' in sub.attrib:
                sub.attrib['spell'] = map_spell(sub.attrib['spell'])
    write_build('expansion3/game/encrustDB.xml', enc_root)

    # ------------------------------------------------------------------
    # 6. skillDB.xml (base + exp + exp3)
    # ------------------------------------------------------------------
    for rel in ['game/skillDB.xml', 'expansion/game/skillDB.xml', 'expansion3/game/skillDB.xml']:
        root = parse_backup(rel)
        for sk in root.findall('skill'):
            orig_s = sk.attrib.get('name', '')
            sid = sk.attrib.get('id', '')
            if orig_s and orig_s not in LOCKED_SKILLS:
                if orig_s in EXE_SYNCED_SKILLS:
                    sk.attrib['name'] = EXE_SYNCED_SKILLS[orig_s]
                else:
                    sk.attrib['name'] = get_ua(tr, f'{rel}::skill_name::{sid}::{orig_s}', orig_s)
            if 'description' in sk.attrib:
                sk.attrib['description'] = get_ua(tr, f'{rel}::skill_desc::{sid}::{orig_s}', sk.attrib['description'])
            for lo in sk.findall('loadout'):
                if 'subtype' in lo.attrib:
                    lo.attrib['subtype'] = map_item(lo.attrib['subtype'])
        for a_idx, ab in enumerate(root.findall('ability')):
            orig_a = ab.attrib.get('name', '')
            if orig_a and orig_a not in LOCKED_ABILITIES:
                if orig_a in EXE_SYNCED_SKILLS:
                    ab.attrib['name'] = EXE_SYNCED_SKILLS[orig_a]
                else:
                    ab.attrib['name'] = get_ua(tr, f'{rel}::ability_name::{a_idx}::{orig_a}', orig_a)
            if 'giveItem' in ab.attrib:
                ab.attrib['giveItem'] = map_item(ab.attrib['giveItem'])
            if 'learnrecipe' in ab.attrib:
                ab.attrib['learnrecipe'] = map_item(ab.attrib['learnrecipe'])
            desc = ab.find('description')
            if desc is not None and 'text' in desc.attrib:
                desc.attrib['text'] = get_ua(tr, f'{rel}::ability_desc::{a_idx}::{orig_a}', desc.attrib['text'])
            for sub in ab.iter():
                if not isinstance(sub.tag, str): continue
                t = sub.tag.lower()
                if t == 'spell' and 'name' in sub.attrib:
                    sub.attrib['name'] = map_spell(sub.attrib['name'])
                elif t in SPELL_BUFF_TAGS and 'name' in sub.attrib:
                    sub.attrib['name'] = map_spell(sub.attrib['name'])
                if 'taxa' in sub.attrib:
                    sub.attrib['taxa'] = map_taxa(sub.attrib['taxa'])
        write_build(rel, root)

    # ------------------------------------------------------------------
    # 7. spellDB.xml (base + exp + exp3)
    # ------------------------------------------------------------------
    for rel in ['game/spellDB.xml', 'expansion/game/spellDB.xml', 'expansion3/game/spellDB.xml']:
        root = parse_backup(rel)
        for sp in root.findall('spell'):
            orig_sp = sp.attrib.get('name', '')
            if orig_sp:
                sp.attrib['name'] = map_spell(orig_sp)
            desc = sp.find('description')
            if desc is not None and 'text' in desc.attrib:
                desc.attrib['text'] = get_ua(tr, f'{rel}::spell_desc::{orig_sp}', desc.attrib['text'])
            buff = sp.find('buff')
            if buff is not None:
                bdesc = buff.find('description')
                if bdesc is not None and 'text' in bdesc.attrib:
                    bdesc.attrib['text'] = get_ua(tr, f'{rel}::buff_desc::{orig_sp}', bdesc.attrib['text'])
                if 'insufficientFunds' in buff.attrib:
                    buff.attrib['insufficientFunds'] = map_spell(buff.attrib['insufficientFunds'])
            for sub in sp.iter():
                if not isinstance(sub.tag, str): continue
                t = sub.tag.lower()
                if t == 'effect':
                    etype = sub.attrib.get('type', '').lower()
                    for k in list(sub.attrib.keys()):
                        kl = k.lower()
                        if kl in ('spell', 'requirebuffontriggername', 'requirebuffonnottriggername'):
                            sub.attrib[k] = map_spell(sub.attrib[k])
                        elif kl == 'name' and etype in ('removebuffbyname', 'trigger', 'triggerfromlist'):
                            sub.attrib[k] = map_spell(sub.attrib[k])
                        elif kl == 'itemname':
                            sub.attrib[k] = map_item(sub.attrib[k])
                        elif kl == 'taxa':
                            sub.attrib[k] = map_taxa(sub.attrib[k])
                    # Handle <option name="..."> children of <effect>
                    for opt in sub.findall('option'):
                        if 'name' in opt.attrib:
                            if etype == 'spawnitemfromlist':
                                opt.attrib['name'] = map_item(opt.attrib['name'])
                            elif etype == 'triggerfromlist':
                                opt.attrib['name'] = map_spell(opt.attrib['name'])
                elif t == 'digglegod':
                    if 'spell' in sub.attrib:
                        sub.attrib['spell'] = map_spell(sub.attrib['spell'])
                    if 'description' in sub.attrib:
                        d_orig = sub.attrib['description']
                        sub.attrib['description'] = get_ua(tr, f'digglegod_desc::{d_orig}', d_orig)
                elif t == 'fountain':
                    if 'name' in sub.attrib:
                        sub.attrib['name'] = map_spell(sub.attrib['name'])
                    if 'text' in sub.attrib:
                        t_orig = sub.attrib['text']
                        sub.attrib['text'] = get_ua(tr, f'fountain_text::{t_orig}', t_orig)
                elif t in SPELL_BUFF_TAGS and 'name' in sub.attrib:
                    sub.attrib['name'] = map_spell(sub.attrib['name'])
        # Also handle top-level <digglegod> and <fountain> elements outside <spell>!
        for el in root.iter():
            if not isinstance(el.tag, str): continue
            t = el.tag.lower()
            if t == 'digglegod':
                if 'spell' in el.attrib:
                    el.attrib['spell'] = map_spell(el.attrib['spell'])
                if 'description' in el.attrib:
                    d_orig = el.attrib['description']
                    el.attrib['description'] = get_ua(tr, f'digglegod_desc::{d_orig}', d_orig)
            elif t == 'fountain':
                if 'name' in el.attrib:
                    el.attrib['name'] = map_spell(el.attrib['name'])
                if 'text' in el.attrib:
                    t_orig = el.attrib['text']
                    el.attrib['text'] = get_ua(tr, f'fountain_text::{t_orig}', t_orig)
        write_build(rel, root)

    # Also translate <blocker description="..."> in branchDB.xml!
    for rel in ['game/branchDB.xml', 'expansion/game/branchDB.xml', 'expansion3/game/branchDB.xml']:
        if not os.path.exists(os.path.join(BACKUP, rel)): continue
        broot = parse_backup(rel)
        for el in broot.iter('blocker'):
            if 'description' in el.attrib:
                d_orig = el.attrib['description']
                el.attrib['description'] = get_ua(tr, f'branch_blocker::{d_orig}', d_orig)
        write_build(rel, broot)

    # ------------------------------------------------------------------
    # 8. monDB.xml (base + exp + exp3) — keep internal @name, set @displayName!
    # ------------------------------------------------------------------
    for rel in ['game/monDB.xml', 'expansion/game/monDB.xml', 'expansion3/game/monDB.xml']:
        root = parse_backup(rel)
        def process_monster(m, key_prefix):
            mname = m.attrib.get('name', '')
            orig_disp = m.attrib.get('displayName', mname)
            ua_disp = get_ua(tr, f'{rel}::{key_prefix}_disp::{mname}', orig_disp)
            if ua_disp != orig_disp or 'displayName' in m.attrib:
                m.attrib['displayName'] = ua_disp
            if 'taxa' in m.attrib:
                m.attrib['taxa'] = map_taxa(m.attrib['taxa'])
            info = m.find('info')
            if info is not None and 'text' in info.attrib:
                info.attrib['text'] = get_ua(tr, f'{rel}::{key_prefix}_info::{mname}', info.attrib['text'])
            for sub in list(m):
                if not isinstance(sub.tag, str): continue
                t = sub.tag.lower()
                if t == 'monster':
                    sname = sub.attrib.get('name', '')
                    sdisp = sub.attrib.get('displayName', sname)
                    ua_sdisp = get_ua(tr, f'{rel}::submon_disp::{mname}::{sname}', sdisp)
                    if ua_sdisp != sdisp or 'displayName' in sub.attrib:
                        sub.attrib['displayName'] = ua_sdisp
                    if 'taxa' in sub.attrib:
                        sub.attrib['taxa'] = map_taxa(sub.attrib['taxa'])
                    sinfo = sub.find('info')
                    if sinfo is not None and 'text' in sinfo.attrib:
                        sinfo.attrib['text'] = get_ua(tr, f'{rel}::submon_info::{mname}::{sname}', sinfo.attrib['text'])
                    # also sync spells/drops inside variant
                    for ssub in sub.iter():
                        if not isinstance(ssub.tag, str): continue
                        st = ssub.tag.lower()
                        if st == 'drop' and 'name' in ssub.attrib:
                            ssub.attrib['name'] = map_item(ssub.attrib['name'])
                        elif st == 'spell' and 'name' in ssub.attrib:
                            ssub.attrib['name'] = map_spell(ssub.attrib['name'])
                        elif st in ('onhit', 'charge') and 'spell' in ssub.attrib:
                            ssub.attrib['spell'] = map_spell(ssub.attrib['spell'])
                        elif st == 'dash':
                            if 'hitspell' in ssub.attrib: ssub.attrib['hitspell'] = map_spell(ssub.attrib['hitspell'])
                            if 'missspell' in ssub.attrib: ssub.attrib['missspell'] = map_spell(ssub.attrib['missspell'])
                elif t == 'drop' and 'name' in sub.attrib:
                    sub.attrib['name'] = map_item(sub.attrib['name'])
                elif t == 'spell' and 'name' in sub.attrib:
                    sub.attrib['name'] = map_spell(sub.attrib['name'])
                elif t in ('onhit', 'charge') and 'spell' in sub.attrib:
                    sub.attrib['spell'] = map_spell(sub.attrib['spell'])
                elif t == 'dash':
                    if 'hitspell' in sub.attrib: sub.attrib['hitspell'] = map_spell(sub.attrib['hitspell'])
                    if 'missspell' in sub.attrib: sub.attrib['missspell'] = map_spell(sub.attrib['missspell'])
        for m in root.findall('monster'):
            process_monster(m, 'mon')
        write_build(rel, root)

    # ------------------------------------------------------------------
    # 9. rooms.xml (base + exp) & wizardRoomDB.xml
    # ------------------------------------------------------------------
    LOCKED_BLOCKERS = set()
    for el in parse_backup('game/tutorial.xml').iter('script'):
        if el.attrib.get('action') == 'removeblocker' and el.attrib.get('value'):
            LOCKED_BLOCKERS.add(el.attrib['value'])

    for rel in ['game/rooms.xml', 'expansion/game/rooms.xml', 'expansion3/game/wizardRoomDB.xml']:
        root = parse_backup(rel)
        for el in root.iter():
            if not isinstance(el.tag, str): continue
            t = el.tag
            if t in ('customblocker', 'custombreakable', 'customengraving'):
                n = el.attrib.get('name')
                if n and n not in LOCKED_BLOCKERS:
                    el.attrib['name'] = get_ua(tr, f'obj_name::{n}', n)
                d = el.attrib.get('description')
                if d:
                    el.attrib['description'] = get_ua(tr, f'obj_desc::{d}', d)
            elif t == 'pedestal':
                n = el.attrib.get('name')
                if n: el.attrib['name'] = get_ua(tr, f'ped_name::{n}', n)
                tx = el.attrib.get('text')
                if tx: el.attrib['text'] = get_ua(tr, f'ped_text::{tx}', tx)
            elif t == 'action':
                tx = el.attrib.get('text')
                if tx: el.attrib['text'] = get_ua(tr, f'act_text::{tx}', tx)
                if 'casts' in el.attrib:
                    el.attrib['casts'] = map_spell(el.attrib['casts'])
            elif t == 'loot' and 'subtype' in el.attrib:
                el.attrib['subtype'] = map_item(el.attrib['subtype'])
            elif t == 'trap' and 'name' in el.attrib:
                el.attrib['name'] = map_item(el.attrib['name'])
            elif t == 'element' and 'contents' in el.attrib:
                el.attrib['contents'] = map_item(el.attrib['contents'])
        write_build(rel, root)

    print(f'Build complete -> {BUILD}/')
    print(f'  Mapped names: items={len(item_map)}, spells={len(spell_map)}, skills={len(skill_map)}, abilities={len(ability_map)}')
    return tr

def validate_tree_dir(base_dir):
    """Collect all defined items/spells/skills/abilities/monsters and verify all cross-references!"""
    items, spells, skills, abilities, monsters, blockers = set(), set(), set(), set(), set(), set()
    dup_items, dup_spells, dup_skills = [], [], []

    def load(rel):
        p = os.path.join(base_dir, rel)
        if not os.path.exists(p): return None
        with open(p, 'rb') as f: raw = f.read()
        if raw.startswith(b'\xef\xbb\xbf'): raw = raw[3:]
        return ET.fromstring(raw, parser=PARSER)

    for b in ['game', 'expansion/game', 'expansion3/game']:
        r = load(f'{b}/itemDB.xml')
        if r is not None:
            for el in r.findall('item'):
                n = el.attrib.get('name', '').lower()
                if n in items: dup_items.append(el.attrib.get('name'))
                items.add(n)
        r = load(f'{b}/spellDB.xml')
        if r is not None:
            for el in r.findall('spell'):
                n = el.attrib.get('name', '').lower()
                if n in spells: dup_spells.append(el.attrib.get('name'))
                spells.add(n)
        r = load(f'{b}/skillDB.xml')
        if r is not None:
            for el in r.findall('skill'):
                n = el.attrib.get('name', '').lower()
                if n in skills: dup_skills.append(el.attrib.get('name'))
                skills.add(n)
            for el in r.findall('ability'):
                abilities.add(el.attrib.get('name', '').lower())
        r = load(f'{b}/monDB.xml')
        if r is not None:
            for el in r.iter('monster'):
                monsters.add(el.attrib.get('name', '').lower())

    for rel in ['game/rooms.xml', 'expansion/game/rooms.xml', 'expansion3/game/wizardRoomDB.xml']:
        r = load(rel)
        if r is not None:
            for el in r.iter('customblocker'):
                if el.attrib.get('name'): blockers.add(el.attrib['name'].lower())

    broken = []
    # Verify craftDB
    for b in ['game', 'expansion/game', 'expansion3/game']:
        r = load(f'{b}/craftDB.xml')
        if r is not None:
            for el in r.iter():
                if not isinstance(el.tag, str): continue
                if el.tag in ('input', 'output'):
                    v = el.attrib.get('name', '')
                    if v and v.lower() not in items:
                        broken.append((f'{b}/craftDB.xml', el.tag, v))
    # Verify encrustDB
    r = load('expansion3/game/encrustDB.xml')
    if r is not None:
        for inp in r.iter('input'):
            v = inp.attrib.get('name', '')
            if v and v.lower() not in items:
                broken.append(('expansion3/game/encrustDB.xml', 'input', v))
        for ue in r.iter('unstableEffect'):
            v = ue.attrib.get('spell', '')
            if v and v.lower() not in spells:
                broken.append(('expansion3/game/encrustDB.xml', 'unstableEffect.spell', v))
    # Verify itemDB spell refs
    for b in ['game', 'expansion/game', 'expansion3/game']:
        r = load(f'{b}/itemDB.xml')
        if r is not None:
            for el in r.iter():
                if not isinstance(el.tag, str): continue
                t = el.tag.lower()
                if t in ('casts', 'potion', 'wand') and el.attrib.get('spell'):
                    v = el.attrib['spell']
                    if v.lower() not in spells: broken.append((f'{b}/itemDB.xml', f'{t}.spell', v))
                elif t == 'trap' and el.attrib.get('casts'):
                    v = el.attrib['casts']
                    if v.lower() not in spells: broken.append((f'{b}/itemDB.xml', 'trap.casts', v))
    # Verify skillDB spell/item refs
    for b in ['game', 'expansion/game', 'expansion3/game']:
        r = load(f'{b}/skillDB.xml')
        if r is not None:
            for lo in r.iter('loadout'):
                v = lo.attrib.get('subtype', '')
                if v and v.lower() not in items: broken.append((f'{b}/skillDB.xml', 'loadout.subtype', v))
            for sp in r.iter('spell'):
                v = sp.attrib.get('name', '')
                if v and v.lower() not in spells: broken.append((f'{b}/skillDB.xml', 'spell.name', v))
    # Verify spellDB refs
    for b in ['game', 'expansion/game', 'expansion3/game']:
        r = load(f'{b}/spellDB.xml')
        if r is not None:
            for ef in r.iter('effect'):
                for k in ('spell', 'requirebuffontriggername', 'requirebuffonnottriggername'):
                    for ak, av in ef.attrib.items():
                        if ak.lower() == k and av and av.lower() not in spells:
                            broken.append((f'{b}/spellDB.xml', f'effect.{ak}', av))
                for ak, av in ef.attrib.items():
                    if ak.lower() == 'itemname' and av and av.lower() not in items:
                        broken.append((f'{b}/spellDB.xml', f'effect.{ak}', av))
    # Verify scrollDB
    r = load('game/scrollDB.xml')
    if r is not None:
        for c in r.iter('casts'):
            v = c.attrib.get('spell', '')
            if v and v.lower() not in spells: broken.append(('game/scrollDB.xml', 'casts.spell', v))
    # Verify tutorial.xml
    r = load('game/tutorial.xml')
    if r is not None:
        for eq in r.iter('equip'):
            v = eq.attrib.get('name', '')
            if v and v.lower() not in items: broken.append(('game/tutorial.xml', 'equip', v))
        for ab in r.iter('ability'):
            v = ab.attrib.get('name', '')
            if v and v.lower() not in abilities: broken.append(('game/tutorial.xml', 'ability', v))
        for sc in r.iter('script'):
            if sc.attrib.get('action') == 'removeblocker':
                v = sc.attrib.get('value', '')
                if v and v.lower() not in blockers: broken.append(('game/tutorial.xml', 'removeblocker', v))
    # Verify rooms.xml loot/trap/action
    for rel in ['game/rooms.xml', 'expansion/game/rooms.xml', 'expansion3/game/wizardRoomDB.xml']:
        r = load(rel)
        if r is not None:
            for el in r.iter('loot'):
                v = el.attrib.get('subtype', '')
                if v and v.lower() not in items: broken.append((rel, 'loot.subtype', v))
            for el in r.iter('trap'):
                v = el.attrib.get('name', '')
                if v and v.lower() not in items: broken.append((rel, 'trap.name', v))
            for el in r.iter('action'):
                v = el.attrib.get('casts', '')
                if v and v.lower() not in spells: broken.append((rel, 'action.casts', v))

    return {
        'dup_items': dup_items,
        'dup_spells': dup_spells,
        'dup_skills': dup_skills,
        'broken': set(broken),
        'items': items,
        'spells': spells,
        'skills': skills,
        'monsters': monsters,
    }

def validate_all(tr):
    print('\n=== Running Validation ===')
    base_res = validate_tree_dir(BACKUP)
    build_res = validate_tree_dir(BUILD)

    # Check XML parseability of EVERY built file
    xml_count = 0
    for root_dir, _, files in os.walk(BUILD):
        for fn in files:
            if fn.endswith('.xml'):
                p = os.path.join(root_dir, fn)
                with open(p, 'rb') as f: raw = f.read()
                if raw.startswith(b'\xef\xbb\xbf'): raw = raw[3:]
                ET.fromstring(raw, parser=PARSER)
                xml_count += 1
    print(f'  [OK] All {xml_count} built XML files are valid UTF-8 and well-formed XML.')

    # Check exe-locked names still exist verbatim & exe-synced skills match UA!
    missing_locked_items = [x for x in LOCKED_ITEMS if x.lower() not in build_res['items']]
    missing_locked_spells = [x for x in LOCKED_SPELLS if x.lower() not in build_res['spells']]
    missing_synced_skills = [ua for ua in EXE_SYNCED_SKILLS.values() if ua.lower() not in build_res['skills']]
    print(f'  Exe-locked items intact:  {len(LOCKED_ITEMS)-len(missing_locked_items)}/{len(LOCKED_ITEMS)}' + (f' MISSING: {missing_locked_items}' if missing_locked_items else ' [OK]'))
    print(f'  Exe-locked spells intact: {len(LOCKED_SPELLS)-len(missing_locked_spells)}/{len(LOCKED_SPELLS)}' + (f' MISSING: {missing_locked_spells}' if missing_locked_spells else ' [OK]'))
    print(f'  Exe-synced UA skills:     {len(EXE_SYNCED_SKILLS)-len(missing_synced_skills)}/{len(EXE_SYNCED_SKILLS)}' + (f' MISSING: {missing_synced_skills}' if missing_synced_skills else ' [OK]'))

    # Check duplicates (accounting for renamed vanilla duplicates like 'Monster Toss')
    print(f'  Duplicate item names:  {build_res["dup_items"]}')
    print(f'  Duplicate skill names: {build_res["dup_skills"]}')
    renamed_base_dups = set(base_res['dup_spells'])
    for k, v in tr.items():
        if '::spell_name::' in k and v.get('en') in base_res['dup_spells'] and (v.get('ua') or '').strip():
            renamed_base_dups.add(v['ua'].strip())
    new_dup_spells = [x for x in build_res['dup_spells'] if x not in renamed_base_dups]
    print(f'  NEW duplicate spell names: {new_dup_spells}')

    # Check broken cross-references (compare against vanilla bugs!)
    new_broken = sorted(build_res['broken'] - base_res['broken'])
    print(f'  Vanilla broken refs: {len(base_res["broken"])} | Build broken refs: {len(build_res["broken"])} | NEW broken refs: {len(new_broken)}')
    for b in new_broken[:30]:
        print('    [BROKEN!]', b)

    # Check translation coverage
    done = sum(1 for v in tr.values() if (v.get('ua') or '').strip())
    total = len(tr)
    print(f'  Translation progress: {done}/{total} ({100.0*done/total:.1f}%)')

    ok = (not missing_locked_items and not missing_locked_spells and not missing_synced_skills
          and not build_res['dup_items'] and not build_res['dup_skills'] and not new_dup_spells
          and not new_broken)
    print('  OVERALL VALIDATION:', 'PASS' if ok else 'FAIL')
    return ok

if __name__ == '__main__':
    tr = build_all()
    ok = validate_all(tr)
    if not ok:
        raise SystemExit(1)
