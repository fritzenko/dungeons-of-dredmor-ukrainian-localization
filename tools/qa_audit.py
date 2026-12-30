import os, glob, json
from lxml import etree as ET

PARSER = ET.XMLParser(remove_blank_text=False, recover=False, encoding='utf-8')

def load_xml(path):
    with open(path, 'rb') as f:
        raw = f.read()
    if raw.startswith(b'\xef\xbb\xbf'):
        raw = raw[3:]
    return ET.fromstring(raw, parser=PARSER)

# 1. Deep JSON hygiene audit
total = empty = curly = ctrl = 0
for p in sorted(glob.glob('localization_ua/strings/*.json')):
    with open(p, 'r', encoding='utf-8') as f:
        d = json.load(f)
    for k, v in d.items():
        total += 1
        ua = v.get('ua', '')
        if not ua or not ua.strip():
            empty += 1
        if '\u2019' in ua or '\u2018' in ua:
            curly += 1
        if any(ord(c) < 32 and c not in ('\n', '\t', '\r') for c in ua):
            ctrl += 1
print(f'JSON Hygiene: total={total}, empty={empty}, curly_apostrophes={curly}, bad_ctrl={ctrl}')

# 2. Deep extended cross-reference check on backup vs build (including monDB drops/spells, buff triggers, option lists, tutorial triggers)
def deep_check(root_dir):
    items, spells, abilities, monsters = set(), set(), set(), set()
    for b in ['game', 'expansion/game', 'expansion3/game']:
        for db, tag, target in [('itemDB.xml', 'item', items), ('spellDB.xml', 'spell', spells), ('skillDB.xml', 'ability', abilities), ('monDB.xml', 'monster', monsters)]:
            p = os.path.join(root_dir, b, db)
            if os.path.exists(p):
                for el in load_xml(p).iter(tag):
                    if el.attrib.get('name'):
                        target.add(el.attrib['name'].lower())

    BUFF_TAGS = {'playerhiteffectbuff','targethiteffectbuff','targetkillbuff','crossbowshotbuff','thrownbuff','triggeroncast','triggerondodge','blockbuff','counterbuff','dodgebuff'}
    issues = set()
    for b in ['game', 'expansion/game', 'expansion3/game']:
        # monDB
        p = os.path.join(root_dir, b, 'monDB.xml')
        if os.path.exists(p):
            for el in load_xml(p).iter():
                if not isinstance(el.tag, str): continue
                t = el.tag.lower()
                if t == 'drop' and el.attrib.get('name') and el.attrib['name'].lower() not in items:
                    issues.add((f'{b}/monDB.xml', 'drop', el.attrib['name']))
                elif t == 'spell' and el.attrib.get('name') and el.attrib['name'].lower() not in spells:
                    issues.add((f'{b}/monDB.xml', 'spell', el.attrib['name']))
                elif t in ('onhit', 'charge') and el.attrib.get('spell') and el.attrib['spell'].lower() not in spells:
                    issues.add((f'{b}/monDB.xml', f'{t}.spell', el.attrib['spell']))
                elif t == 'dash':
                    for ak in ('hitspell', 'missspell'):
                        if el.attrib.get(ak) and el.attrib[ak].lower() not in spells:
                            issues.add((f'{b}/monDB.xml', f'dash.{ak}', el.attrib[ak]))
        # itemDB & skillDB & spellDB buff triggers & option lists
        for db in ('itemDB.xml', 'skillDB.xml', 'spellDB.xml', 'encrustDB.xml'):
            p = os.path.join(root_dir, b, db)
            if not os.path.exists(p): continue
            for el in load_xml(p).iter():
                if not isinstance(el.tag, str): continue
                t = el.tag.lower()
                if t in BUFF_TAGS and el.attrib.get('name') and el.attrib['name'].lower() not in spells:
                    issues.add((f'{b}/{db}', f'{t}.name', el.attrib['name']))
                if t == 'weapon' and el.attrib.get('hit') and el.attrib['hit'].lower() not in spells:
                    issues.add((f'{b}/{db}', 'weapon.hit', el.attrib['hit']))
                if t == 'armour' and el.attrib.get('hit') and el.attrib['hit'].lower() not in spells:
                    issues.add((f'{b}/{db}', 'armour.hit', el.attrib['hit']))
                if t == 'food' and el.attrib.get('effect') and el.attrib['effect'].lower() not in spells:
                    issues.add((f'{b}/{db}', 'food.effect', el.attrib['effect']))
                if t == 'ability':
                    for ak in ('giveItem', 'learnrecipe'):
                        if el.attrib.get(ak) and el.attrib[ak].lower() not in items:
                            issues.add((f'{b}/{db}', f'ability.{ak}', el.attrib[ak]))
                if t == 'effect':
                    et = el.attrib.get('type', '').lower()
                    for opt in el.findall('option'):
                        ov = opt.attrib.get('name', '')
                        if et == 'spawnitemfromlist' and ov and ov.lower() not in items:
                            issues.add((f'{b}/{db}', 'spawnitemfromlist.option', ov))
                        elif et == 'triggerfromlist' and ov and ov.lower() not in spells:
                            issues.add((f'{b}/{db}', 'triggerfromlist.option', ov))
    # tutorial.xml triggers
    tp = os.path.join(root_dir, 'game/tutorial.xml')
    for sc in load_xml(tp).iter('script'):
        trig = sc.attrib.get('trigger', '')
        val = sc.attrib.get('value', '')
        if trig in ('eatfood','putitemininventory','drinkpotion','pickupitem','equipitem','deequipitem') and val:
            if val.lower() not in items:
                issues.add(('game/tutorial.xml', trig, val))
        elif trig in ('equipability', 'useability') and val:
            if val.lower() not in abilities and val.lower() not in spells and val.lower() not in items:
                issues.add(('game/tutorial.xml', trig, val))
        elif trig == 'killmonster' and val:
            if val.lower() not in monsters:
                issues.add(('game/tutorial.xml', trig, val))
    return issues

base_issues = deep_check('localization_ua/backup')
build_issues = deep_check('localization_ua/build')
new_issues = sorted(build_issues - base_issues)
print(f'Deep Extended Xref Check: vanilla_issues={len(base_issues)}, build_issues={len(build_issues)}, NEW_issues={len(new_issues)}')
for x in new_issues[:30]:
    print('  [NEW ISSUE]', x)

# 3. Check if any font glyphs used in built XMLs are missing from Austin_ua.ttf!
from fontTools.ttLib import TTFont
tt = TTFont('localization_ua/fonts/Austin_ua.ttf')
cmap = tt.getBestCmap()
missing_chars = set()
for rdir, _, files in os.walk('localization_ua/build'):
    for fn in files:
        if fn.endswith('.xml'):
            with open(os.path.join(rdir, fn), 'r', encoding='utf-8') as f:
                txt = f.read()
            for ch in set(txt):
                if ord(ch) >= 32 and ord(ch) not in cmap:
                    missing_chars.add(ch)
print(f'Font Glyph Coverage Check (all 34 built XMLs vs Austin_ua.ttf): missing_glyphs={len(missing_chars)} -> {sorted(missing_chars)}')
