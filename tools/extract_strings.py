import os, json, glob
import xml.etree.ElementTree as ET

BACKUP = 'localization_ua/backup'
OUT = 'localization_ua/strings'
os.makedirs(OUT, exist_ok=True)

with open('localization_ua/glossary/exe_locked_audit.json', 'r', encoding='utf-8') as f:
    exe_audit = json.load(f)

LOCKED_ITEMS = {x['name'] for x in exe_audit['items']}
LOCKED_SPELLS = {x['name'] for x in exe_audit['spells']}
LOCKED_SKILLS = {x['name'] for x in exe_audit['skills']}
# Ability names found in exe (Master of Magic + abilities matching locked skills)
LOCKED_ABILITIES = LOCKED_SKILLS | {'Master of Magic'}

# Also find any customblocker names referenced by tutorial.xml removeblocker or rooms.xml actions
LOCKED_BLOCKERS = set()
tut_root = ET.parse(os.path.join(BACKUP, 'game/tutorial.xml')).getroot()
for el in tut_root.iter('script'):
    if el.attrib.get('action') == 'removeblocker' and el.attrib.get('value'):
        LOCKED_BLOCKERS.add(el.attrib['value'])

# Helper to save JSON
def save_json(filename, data):
    path = os.path.join(OUT, filename)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f'Wrote {path:52s} ({len(data):4d} entries)')

# ------------------------------------------------------------------
# 1. text.xml (game + expansion3)
# ------------------------------------------------------------------
text_entries = {}
def add_text_entry(key, val, ctx=''):
    if val and val.strip():
        if key not in text_entries:
            text_entries[key] = {'en': val, 'ua': '', 'ctx': ctx}

for rel in ['game/text.xml', 'expansion3/game/text.xml']:
    root = ET.parse(os.path.join(BACKUP, rel)).getroot()
    for idx, el in enumerate(root):
        tag = el.tag
        if tag == 'questionblock':
            if el.attrib.get('name'):
                add_text_entry(f'{rel}::qb_name::{idx}', el.attrib['name'], f'questionblock panel={el.attrib.get("panel")}')
            if el.attrib.get('text'):
                add_text_entry(f'{rel}::qb_text::{idx}', el.attrib['text'], f'questionblock panel={el.attrib.get("panel")} name={el.attrib.get("name","")}')
        elif tag == 'tooltip':
            panel = el.attrib.get('panel', '')
            # Only equip panel names are UI titles; damages/resistances names are internal keys!
            if panel == 'equip' and el.attrib.get('name'):
                add_text_entry(f'{rel}::tt_name::{idx}', el.attrib['name'], f'tooltip title panel={panel}')
            if el.attrib.get('text'):
                add_text_entry(f'{rel}::tt_text::{idx}', el.attrib['text'], f'tooltip panel={panel} name={el.attrib.get("name","")}')
        elif tag in ('noun', 'architecture'):
            if el.attrib.get('text'):
                add_text_entry(f'{rel}::{tag}_text::{idx}', el.attrib['text'], f'{tag} singular')
            if el.attrib.get('plural'):
                add_text_entry(f'{rel}::{tag}_plural::{idx}', el.attrib['plural'], f'{tag} plural of {el.attrib.get("text","")}')
        elif tag == 'verb':
            for attr in ('text', 'past', 'continuous'):
                if el.attrib.get(attr):
                    add_text_entry(f'{rel}::verb_{attr}::{idx}', el.attrib[attr], f'verb {attr} (base={el.attrib.get("text","")})')
        else:
            if el.attrib.get('text'):
                add_text_entry(f'{rel}::{tag}::{idx}', el.attrib['text'], f'{tag}')

# Split text.xml into 2 clean batches: UI/messages/names vs generator dictionary words
text_ui = {}
text_gen = {}
for k, v in text_entries.items():
    if any(x in k for x in ('::qb_', '::tt_', '::insult::', '::random::', '::wizardspiel::', '::wizardtag::', '::wizardtitle::', '::wizardname::', '::firstname::', '::title::')):
        text_ui[k] = v
    else:
        text_gen[k] = v

save_json('01a_text_ui.json', text_ui)
save_json('01b_text_generator.json', text_gen)

# ------------------------------------------------------------------
# 2. tutorial.xml, speech.xml, quests.xml, scrollDB.xml
# ------------------------------------------------------------------
misc_entries = {}
# tutorial.xml
for t_idx, tut in enumerate(tut_root.findall('tutorial')):
    info = tut.find('info')
    if info is not None:
        if info.attrib.get('name'):
            misc_entries[f'game/tutorial.xml::info_name::{t_idx}'] = {'en': info.attrib['name'], 'ua': '', 'ctx': 'tutorial title'}
        if info.attrib.get('description'):
            misc_entries[f'game/tutorial.xml::info_desc::{t_idx}'] = {'en': info.attrib['description'], 'ua': '', 'ctx': 'tutorial description'}
    for s_idx, sc in enumerate(tut.findall('script')):
        if sc.attrib.get('text'):
            misc_entries[f'game/tutorial.xml::script::{t_idx}::{s_idx}'] = {'en': sc.attrib['text'], 'ua': '', 'ctx': f'tutorial {t_idx} script'}

# speech.xml
sp_root = ET.parse(os.path.join(BACKUP, 'game/speech.xml')).getroot()
for p_idx, prof in enumerate(sp_root.findall('profile')):
    for s_idx, sp in enumerate(prof.findall('speech')):
        if sp.attrib.get('text'):
            misc_entries[f'game/speech.xml::speech::{p_idx}::{s_idx}'] = {'en': sp.attrib['text'], 'ua': '', 'ctx': f'monster speech type={sp.attrib.get("type")}'}

# quests.xml
q_root = ET.parse(os.path.join(BACKUP, 'game/quests.xml')).getroot()
for idx, el in enumerate(q_root):
    if el.tag == 'item' and el.attrib.get('name'):
        misc_entries[f'game/quests.xml::item_name::{idx}'] = {'en': el.attrib['name'], 'ua': '', 'ctx': 'quest item name'}
    elif el.tag == 'blocker' and el.attrib.get('text'):
        misc_entries[f'game/quests.xml::blocker_text::{idx}'] = {'en': el.attrib['text'], 'ua': '', 'ctx': f'quest blocker ({el.attrib.get("name")}) description'}

# scrollDB.xml
sc_root = ET.parse(os.path.join(BACKUP, 'game/scrollDB.xml')).getroot()
for idx, el in enumerate(sc_root.findall('scroll')):
    if el.attrib.get('name'):
        misc_entries[f'game/scrollDB.xml::scroll_name::{idx}'] = {'en': el.attrib['name'], 'ua': '', 'ctx': 'scroll name'}
    desc = el.find('description')
    if desc is not None and desc.attrib.get('text'):
        misc_entries[f'game/scrollDB.xml::scroll_desc::{idx}'] = {'en': desc.attrib['text'], 'ua': '', 'ctx': 'scroll description'}

save_json('02_tutorial_speech_quests_scrolls.json', misc_entries)

# ------------------------------------------------------------------
# 3. rooms.xml (base + exp) & wizardRoomDB.xml (deduplicated unique strings!)
# ------------------------------------------------------------------
room_strings = {}
for rel in ['game/rooms.xml', 'expansion/game/rooms.xml', 'expansion3/game/wizardRoomDB.xml']:
    root = ET.parse(os.path.join(BACKUP, rel)).getroot()
    for el in root.iter():
        if el.tag in ('customblocker', 'custombreakable', 'customengraving'):
            n = el.attrib.get('name')
            if n and n.strip() and n not in LOCKED_BLOCKERS:
                room_strings.setdefault(f'obj_name::{n}', {'en': n, 'ua': '', 'ctx': f'{el.tag} name'})
            d = el.attrib.get('description')
            if d and d.strip():
                room_strings.setdefault(f'obj_desc::{d}', {'en': d, 'ua': '', 'ctx': f'{el.tag} description ({n or ""})'})
        elif el.tag == 'pedestal':
            n = el.attrib.get('name')
            if n and n.strip():
                room_strings.setdefault(f'ped_name::{n}', {'en': n, 'ua': '', 'ctx': 'pedestal title'})
            t = el.attrib.get('text')
            if t and t.strip():
                room_strings.setdefault(f'ped_text::{t}', {'en': t, 'ua': '', 'ctx': f'pedestal inscription ({n or ""})'})
        elif el.tag == 'action':
            t = el.attrib.get('text')
            if t and t.strip():
                room_strings.setdefault(f'act_text::{t}', {'en': t, 'ua': '', 'ctx': 'room action popup text'})

save_json('03_rooms.json', room_strings)

# ------------------------------------------------------------------
# 4. monDB.xml (base + exp + exp3) -> ALL monsters via displayName + info/@text
# ------------------------------------------------------------------
monsters = {}
for rel in ['game/monDB.xml', 'expansion/game/monDB.xml', 'expansion3/game/monDB.xml']:
    root = ET.parse(os.path.join(BACKUP, rel)).getroot()
    for m in root.findall('monster'):
        mname = m.attrib.get('name', '')
        disp = m.attrib.get('displayName', mname)
        if mname:
            monsters[f'{rel}::mon_disp::{mname}'] = {'en': disp, 'ua': '', 'ctx': f'monster displayName (internal={mname})'}
        info = m.find('info')
        if info is not None and info.attrib.get('text'):
            monsters[f'{rel}::mon_info::{mname}'] = {'en': info.attrib['text'], 'ua': '', 'ctx': f'monster description ({disp})'}
        # Also check nested <monster> (variants inside monster? let's support!)
        for sub in m.findall('monster'):
            sname = sub.attrib.get('name', '')
            sdisp = sub.attrib.get('displayName', sname)
            if sname:
                monsters[f'{rel}::submon_disp::{mname}::{sname}'] = {'en': sdisp, 'ua': '', 'ctx': f'variant monster displayName (parent={mname})'}
            sinfo = sub.find('info')
            if sinfo is not None and sinfo.attrib.get('text'):
                monsters[f'{rel}::submon_info::{mname}::{sname}'] = {'en': sinfo.attrib['text'], 'ua': '', 'ctx': f'variant monster description ({sdisp})'}

save_json('04_monsters.json', monsters)

# ------------------------------------------------------------------
# 5. skillDB.xml (base + exp + exp3)
# ------------------------------------------------------------------
skills = {}
for rel in ['game/skillDB.xml', 'expansion/game/skillDB.xml', 'expansion3/game/skillDB.xml']:
    root = ET.parse(os.path.join(BACKUP, rel)).getroot()
    for sk in root.findall('skill'):
        sname = sk.attrib.get('name', '')
        sid = sk.attrib.get('id', '')
        if sname and sname not in LOCKED_SKILLS:
            skills[f'{rel}::skill_name::{sid}::{sname}'] = {'en': sname, 'ua': '', 'ctx': f'skill tree name (type={sk.attrib.get("type","")})'}
        if sk.attrib.get('description'):
            skills[f'{rel}::skill_desc::{sid}::{sname}'] = {'en': sk.attrib['description'], 'ua': '', 'ctx': f'skill tree description ({sname})'}
    for a_idx, ab in enumerate(root.findall('ability')):
        aname = ab.attrib.get('name', '')
        sk_id = ab.attrib.get('skill', '')
        lvl = ab.attrib.get('level', '')
        if aname and aname not in LOCKED_ABILITIES:
            skills[f'{rel}::ability_name::{a_idx}::{aname}'] = {'en': aname, 'ua': '', 'ctx': f'ability name (skill={sk_id} lvl={lvl})'}
        desc = ab.find('description')
        if desc is not None and desc.attrib.get('text'):
            skills[f'{rel}::ability_desc::{a_idx}::{aname}'] = {'en': desc.attrib['text'], 'ua': '', 'ctx': f'ability description ({aname})'}

save_json('05_skills.json', skills)

# ------------------------------------------------------------------
# 6. encrustDB.xml (expansion3)
# ------------------------------------------------------------------
encrusts = {}
enc_root = ET.parse(os.path.join(BACKUP, 'expansion3/game/encrustDB.xml')).getroot()
for u_idx, ue in enumerate(enc_root.findall('unstableEffect')):
    if ue.attrib.get('name'):
        encrusts[f'unstable_name::{u_idx}::{ue.attrib["name"]}'] = {'en': ue.attrib['name'], 'ua': '', 'ctx': 'encrust instability side-effect name'}
for e_idx, enc in enumerate(enc_root.findall('encrust')):
    ename = enc.attrib.get('name', '')
    if ename:
        encrusts[f'encrust_name::{e_idx}::{ename}'] = {'en': ename, 'ua': '', 'ctx': 'encrust recipe name'}
    desc = enc.find('description')
    if desc is not None and desc.attrib.get('text'):
        encrusts[f'encrust_desc::{e_idx}::{ename}'] = {'en': desc.attrib['text'], 'ua': '', 'ctx': f'encrust description ({ename})'}
    for w_idx, ew in enumerate(enc.findall('encrustwith')):
        if ew.attrib.get('name'):
            encrusts[f'encrustwith::{e_idx}::{w_idx}'] = {'en': ew.attrib['name'], 'ua': '', 'ctx': f'phrase after "Encrusted with ..." ({ename})'}

save_json('06_encrusts.json', encrusts)

# ------------------------------------------------------------------
# 7. spellDB.xml (base + exp + exp3)
#    Which spells are user-visible? Any spell with <description>, <buff>,
#    or referenced by skillDB <spell>, itemDB <wand>/<potion>/<casts>/<power>, scrollDB <casts>,
#    OR buff triggers! Let's collect ALL visible spell names + ALL spell/buff descriptions!
# ------------------------------------------------------------------
visible_spells = set()
for b in ['game', 'expansion/game', 'expansion3/game']:
    p = os.path.join(BACKUP, b, 'skillDB.xml')
    if os.path.exists(p):
        r = ET.parse(p).getroot()
        for el in r.iter('spell'):
            if el.attrib.get('name'): visible_spells.add(el.attrib['name'])
    p = os.path.join(BACKUP, b, 'itemDB.xml')
    if os.path.exists(p):
        r = ET.parse(p).getroot()
        for tag, attr in [('wand', 'spell'), ('potion', 'spell'), ('casts', 'spell'), ('power', 'spell')]:
            for el in r.iter(tag):
                if el.attrib.get(attr): visible_spells.add(el.attrib[attr])
p = os.path.join(BACKUP, 'game/scrollDB.xml')
for el in ET.parse(p).getroot().iter('casts'):
    if el.attrib.get('spell'): visible_spells.add(el.attrib['spell'])

spells_all = {}
for rel in ['game/spellDB.xml', 'expansion/game/spellDB.xml', 'expansion3/game/spellDB.xml']:
    root = ET.parse(os.path.join(BACKUP, rel)).getroot()
    for sp in root.findall('spell'):
        sname = sp.attrib.get('name', '')
        desc = sp.find('description')
        buff = sp.find('buff')
        is_vis = (sname in visible_spells) or (desc is not None) or (buff is not None)
        if sname and is_vis and sname not in LOCKED_SPELLS:
            spells_all[f'{rel}::spell_name::{sname}'] = {'en': sname, 'ua': '', 'ctx': f'spell/buff name (has_buff={buff is not None})'}
        if desc is not None and desc.attrib.get('text'):
            spells_all[f'{rel}::spell_desc::{sname}'] = {'en': desc.attrib['text'], 'ua': '', 'ctx': f'spell description ({sname})'}
        if buff is not None:
            bdesc = buff.find('description')
            if bdesc is not None and bdesc.attrib.get('text'):
                spells_all[f'{rel}::buff_desc::{sname}'] = {'en': bdesc.attrib['text'], 'ua': '', 'ctx': f'buff tooltip ({sname})'}

# Split spells into 2 roughly equal batches
sp_keys = list(spells_all.keys())
mid = len(sp_keys) // 2
save_json('07a_spells_part1.json', {k: spells_all[k] for k in sp_keys[:mid]})
save_json('07b_spells_part2.json', {k: spells_all[k] for k in sp_keys[mid:]})

# ------------------------------------------------------------------
# 8. itemDB.xml (base + exp + exp3)
# ------------------------------------------------------------------
items_all = {}
ovr_seen = set()
for rel in ['game/itemDB.xml', 'expansion/game/itemDB.xml', 'expansion3/game/itemDB.xml']:
    root = ET.parse(os.path.join(BACKUP, rel)).getroot()
    for it in root.findall('item'):
        iname = it.attrib.get('name', '')
        if iname and iname not in LOCKED_ITEMS:
            items_all[f'{rel}::item_name::{iname}'] = {'en': iname, 'ua': '', 'ctx': f'item name (lvl={it.attrib.get("level","")})'}
        ovr = it.attrib.get('overrideClassName')
        if ovr and ovr not in ovr_seen:
            ovr_seen.add(ovr)
            items_all[f'overrideClassName::{ovr}'] = {'en': ovr, 'ua': '', 'ctx': 'item class display label'}
        desc = it.find('description')
        if desc is not None and desc.attrib.get('text'):
            items_all[f'{rel}::item_desc::{iname}'] = {'en': desc.attrib['text'], 'ua': '', 'ctx': f'item description ({iname})'}
    for pw in root.findall('power'):
        pname = pw.attrib.get('name', '')
        pdesc = pw.attrib.get('description', '')
        if pdesc:
            items_all[f'{rel}::power_desc::{pname}'] = {'en': pdesc, 'ua': '', 'ctx': f'artifact power phrase after "This item..." ({pname})'}

# Split items into 3 balanced batches
it_keys = list(items_all.keys())
c1, c2 = len(it_keys) // 3, (2 * len(it_keys)) // 3
save_json('08a_items_part1.json', {k: items_all[k] for k in it_keys[:c1]})
save_json('08b_items_part2.json', {k: items_all[k] for k in it_keys[c1:c2]})
save_json('08c_items_part3.json', {k: items_all[k] for k in it_keys[c2:]})

print(f'\nLocked stats: items={len(LOCKED_ITEMS)}, spells={len(LOCKED_SPELLS)}, skills={len(LOCKED_SKILLS)}, abilities={len(LOCKED_ABILITIES)}, blockers={len(LOCKED_BLOCKERS)}')
