"""Complete example relationship tags and restore native EA profile bindings."""
from pathlib import Path
import re
import uuid
import json
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / 'mdg/slovníkyPattern.xml'
VALUES = {
    '4. 360/2023 - typ obsahu údaje': 'Evidenční',
    '4. 360/2023 - způsob sdílení údaje': 'Veřejně přístupné',
    '4. 360/2023 - způsob získání údaje': 'Vlastní',
}


def main():
    text = PATH.read_bytes().decode('utf-8')
    mdg = ET.parse(ROOT / 'mdg/slovníkyMDG-datasets.xml')
    definitions = mdg.findall(".//Stereotype[@name='tykaSePojmu']/TaggedValues/Tag")
    assert {tag.get('name') for tag in definitions} == set(VALUES)
    for definition in definitions:
        assert VALUES[definition.get('name')] in definition.get('values').split(',')

    def application(match):
        node = ET.fromstring(match[0].replace('Slovníky:', ''))
        for name, value in VALUES.items():
            node.set('_' + name.replace(' ', '_').replace('/', '_'), value)
        return ET.tostring(node, encoding='unicode').replace('<tykaSePojmu', '<Slovníky:tykaSePojmu')

    text = re.sub(r'<Slovníky:tykaSePojmu\b[^>]*/>', application, text)

    def connector(match):
        block = match[0]
        if 'stereotype="tykaSePojmu"' not in block:
            return block
        # Only the connector's own tags, never its source/target role tags.
        end = re.search(r'<tags\s*/>\s*</connector>$', block)
        if end:
            tags = []
            for definition in definitions:
                name = definition.get('name')
                node = ET.Element('tag', {
                    'xmi:id': 'EAID_' + str(uuid.uuid4()).upper().replace('-', '_'),
                    'name': name,
                    'value': VALUES[name] + '#NOTES#Values: ' + definition.get('values') + '\n',
                    'modelElement': re.search(r'xmi:idref="([^"]+)"', block)[1],
                })
                tags.append('\t\t\t\t\t' + ET.tostring(node, encoding='unicode'))
            block = block[:end.start()] + '<tags>\n' + '\n'.join(tags) + '\n\t\t\t\t</tags>\n\t\t\t</connector>'
        return block

    text = re.sub(r'<connector\b[^>]*>.*?</connector>', connector, text, flags=re.S)
    bindings_path = ROOT / 'mdg-authoring/pattern-tag-bindings.json'
    if not bindings_path.is_file():
        raise RuntimeError('Missing native EA reference: pattern-tag-bindings.json')
    bindings = {
        (row['stereotype'], row['name']): row['guid'].strip('{}').replace('-', '_')[:18]
        for row in json.loads(bindings_path.read_text(encoding='utf-8-sig'))
    }

    def bind_tags(match):
        block = match[0]
        stereotype = re.search(r'<properties\b[^>]*\bstereotype="([^"]+)"', block)
        if not stereotype:
            return block
        name = stereotype[1]

        def bind(match):
            raw = match[0]
            tag_name = re.search(r'\bname="([^"]+)"', raw)[1]
            prefix = bindings.get((name, tag_name))
            if prefix is None:
                return raw
            return re.sub(r'(xmi:id="EAID_)[^_]+_[^_]+_[^_]+',
                          lambda m: m[1] + prefix, raw)

        # Role tags are empty in this template; only named tags are rewritten.
        return re.sub(r'<tag\s[^>]*/>', bind, block)

    text = re.sub(r'<(?:element|connector)\b[^>]*>.*?</(?:element|connector)>', bind_tags, text, flags=re.S)
    root = ET.fromstring(text)
    ns = {'xmi': 'http://schema.omg.org/spec/XMI/2.1'}
    stereotypes = {s.get('name'): s for s in mdg.findall('./UMLProfiles/UMLProfile/Content/Stereotypes/Stereotype')}
    count = 0
    bound_count = 0
    for item in root.findall('./xmi:Extension/elements/element', ns) + root.findall('./xmi:Extension/connectors/connector', ns):
        properties = item.find('properties')
        name = properties.get('stereotype', '') if properties is not None else ''
        if name not in (
            'datovaSada', 'distribuceSouborKeStazeni', 'distribuceDatovaSluzba',
            'tykaSePojmu', 'zpristupneniDatoveSady', 'typObjektu', 'typSubjektu', 'rozhraniPackage',
        ):
            continue
        expected = {t.get('name') for t in stereotypes[name].findall('./TaggedValues/Tag')}
        actual = {t.get('name') for t in item.findall('./tags/tag')}
        assert expected == actual, (name, expected - actual, actual - expected)
        assert 'FQName=Slovníky::' + name + ';' in item.find('xrefs').get('value')
        for tag in item.findall('./tags/tag'):
            native_prefix = bindings.get((name, tag.get('name')))
            if native_prefix is not None:
                assert tag.get('{' + ns['xmi'] + '}id').startswith('EAID_' + native_prefix + '_')
                bound_count += 1
        count += 1
    assert count == 16, count
    assert bound_count == 75, bound_count
    ids = [node.get('{' + ns['xmi'] + '}id') for node in root.iter('tag')]
    assert len(ids) == len(set(ids)), 'Duplicate XMI identifiers'
    PATH.write_bytes(text.encode('utf-8'))
    print(f'Validated profile tags and stereotype references on {count} elements and connectors.')


if __name__ == '__main__':
    main()
