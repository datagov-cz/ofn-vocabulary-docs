"""Apply the approved tag types and canonical names to the MDG sources."""
from pathlib import Path
import re
import sqlite3
import xml.etree.ElementTree as ET
import io
import zipfile
import uuid

ROOT = Path(__file__).resolve().parent.parent
RENAMES = {
    'sdileniUdaju': 'tykaSePojmu',
    'vazbaDatoveSadyDistribuce': 'zpristupneniDatoveSady',
    'způsob získání sdílených údajů': '4. 360/2023 - způsob získání údaje',
    'způsob sdílení údajů': '4. 360/2023 - způsob sdílení údaje',
    'typ obsahu sdílených údajů': '4. 360/2023 - typ obsahu údaje',
}
UNTOUCHED = {'2. doplnění - datová sada v NKOD', '2. doplnění - instance definované číselníkem'}

def rename(text):
    for old, new in RENAMES.items():
        text = text.replace(old, new)
    return text

def main():
    # Preserve formatting and unrelated content, including existing guidance.
    paths = list((ROOT / 'mdg').glob('*.xml'))
    paths += list((ROOT / 'mdg-authoring/exports').glob('*.xml'))
    paths += [ROOT / 'mdg-authoring/QuickLink.txt']
    paths += list((ROOT / 'docs').glob('*.html'))
    updates = {}
    for path in paths:
        original = path.read_bytes().decode('utf-8')
        text = rename(original)
        if path.name in ('slovníkyMDG-datasets.xml', 'uml-profile.xml'):
            def stereotype(match):
                block = match[0]
                name = ET.fromstring(block).get('name')
                if name.startswith('Slovníky'):
                    return block
                def tag(match):
                    raw = match[0]
                    node = ET.fromstring(raw)
                    key = node.get('name')
                    if key in UNTOUCHED:
                        return raw
                    kind = node.get('type', '')
                    values = node.get('values', '')
                    if key.startswith('4. 360/2023 -'):
                        if name in ('typVlastnosti', 'typVztahu'):
                            return raw
                    elif key.startswith('časové pokrytí -'):
                        kind = 'DateProperty'
                    elif kind != 'enumeration':
                        kind = 'String'
                    if key:
                        updates[name, key] = kind
                    raw = re.sub(r'type="[^"]*"', lambda _: f'type="{kind}"', raw)
                    return re.sub(r'values="[^"]*"', lambda _: f'values="{values}"', raw)
                return re.sub(r'<Tag\s[^>]+/>', tag, block)
            text = re.sub(r'<Stereotype\s[^>]*>.*?</Stereotype>', stereotype, text, flags=re.S)
            text = text.replace('<TaggedValueTypes/>', '<TaggedValueTypes><TaggedValueType property="DateProperty" description="" notes="Type=Date;"/></TaggedValueTypes>', 1)
        if path.suffix == '.xml':
            ET.fromstring(text)
        if text != original:
            path.write_bytes(text.encode('utf-8'))

    project = next((ROOT / 'mdg-authoring').glob('*.qea'))
    with sqlite3.connect(project) as c:
        # References occur in toolbox attributes, quick links and profile metadata.
        for (table,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            columns = c.execute(f'PRAGMA table_info("{table}")').fetchall()
            for _, column, datatype, *_ in columns:
                if datatype.upper() != 'TEXT':
                    continue
                for old, new in RENAMES.items():
                    c.execute(f'UPDATE "{table}" SET "{column}"=replace("{column}",?,?) WHERE instr("{column}",?)>0', (old, new, old))
        # The reference MDG already has the three relationship classifications;
        # carry them into the authoring model and export where they were absent.
        relationship = c.execute("SELECT Object_ID FROM t_object WHERE Name='typVztahu'").fetchone()[0]
        columns = [r[1] for r in c.execute('PRAGMA table_info(t_attribute)')]
        for key in list(RENAMES.values())[2:]:
            if c.execute('SELECT 1 FROM t_attribute WHERE Object_ID=? AND Name=?', (relationship, key)).fetchone():
                continue
            template = c.execute('SELECT a.* FROM t_attribute a JOIN t_object o ON o.Object_ID=a.Object_ID WHERE o.Name=\'typVlastnosti\' AND a.Name=?', (key,)).fetchone()
            row = dict(zip(columns, template))
            row.update(Object_ID=relationship, ID=c.execute('SELECT max(ID)+1 FROM t_attribute').fetchone()[0], ea_guid='{'+str(uuid.uuid4()).upper()+'}')
            c.execute('INSERT INTO t_attribute ('+','.join('"'+col+'"' for col in columns)+') VALUES ('+','.join('?' for _ in columns)+')', [row[col] for col in columns])
        for (name, key), kind in updates.items():
            if kind == 'enumeration':
                continue
            if kind == 'DateProperty':
                datatype = c.execute("SELECT Object_ID FROM t_object WHERE Name='DateProperty' AND Object_Type='DataType'").fetchone()
                if not datatype:
                    raise RuntimeError('Run check-dates.ps1 first to create the EA DateProperty datatype')
                c.execute('UPDATE t_attribute SET Type=?, Classifier=? WHERE Name=? AND Object_ID IN (SELECT Object_ID FROM t_object WHERE Name=?)', (kind, str(datatype[0]), key, name))
                continue
            c.execute('UPDATE t_attribute SET Type=?, Classifier=\'0\' WHERE Name=? AND Object_ID IN (SELECT Object_ID FROM t_object WHERE Name=? AND Stereotype=\'stereotype\')', (kind, key, name))
        # EA stores linked QuickLink documents as ZIP-compressed RTF.
        for docid, data in c.execute('SELECT DocID,BinContent FROM t_document WHERE BinContent IS NOT NULL').fetchall():
            if not isinstance(data, bytes) or not zipfile.is_zipfile(io.BytesIO(data)):
                continue
            output = io.BytesIO()
            changed = False
            with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(output, 'w') as target:
                for info in source.infolist():
                    payload = source.read(info.filename)
                    updated = payload
                    for old, new in list(RENAMES.items())[:2]:
                        updated = updated.replace(old.encode(), new.encode())
                    changed |= updated != payload
                    target.writestr(info, updated)
            if changed:
                c.execute('UPDATE t_document SET BinContent=? WHERE DocID=?', (output.getvalue(), docid))
        assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    mdg = ET.parse(ROOT / 'mdg/slovníkyMDG-datasets.xml')
    tags = mdg.findall("./UMLProfiles/UMLProfile/Content/Stereotypes/Stereotype[@name='typVztahu']/TaggedValues/Tag")
    profile = ROOT / 'mdg-authoring/exports/uml-profile.xml'
    text = profile.read_bytes().decode('utf-8')
    def complete_relationship(match):
        block = match[0]
        existing = {t.get('name') for t in ET.fromstring(block).findall('./TaggedValues/Tag')}
        for tag in tags:
            if tag.get('name') not in existing:
                tag.tail = None
                block = block.replace('</TaggedValues>', ET.tostring(tag, encoding='unicode')+'\n\t\t\t\t</TaggedValues>')
        return block
    text = re.sub(r'<Stereotype name="typVztahu"[^>]*>.*?</Stereotype>', complete_relationship, text, flags=re.S)
    ET.fromstring(text)
    profile.write_bytes(re.sub(r'(?m)^[\t ]+$', '', text).encode('utf-8'))
    print(f'Applied types for {len(updates)} stereotype/tag pairs; XML and SQLite validated.')

if __name__ == '__main__':
    main()
