"""Synchronize HTML guide and EA methodology manual guidance into MDG sources."""

from html import unescape
from pathlib import Path
import re
import sqlite3
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs/ea-xmi-jsonld-guide.html"

# Návod - Enterprise Architect.docx, version 1, 6 January 2025,
# sections 2.4–2.6. Keep converter-specific guidance from the HTML guide.
MANUAL_GUIDANCE = {
    "1. základ - popis": "Popis pojmu. Přípustná hodnota: volný text.",
    "1. základ - definice": "Definice pojmu. Přípustná hodnota: volný text.",
    "1. základ - zdroj": "Zdroj pojmu. Přípustná hodnota: odkaz (URL), případně volný text.",
    "2. doplnění - alternativní název": "Doplňující charakteristika: další, neoficiální název pojmu. Přípustná hodnota: volný text. Vyplňujte podle potřeby.",
    "2. doplnění - ekvivalentní pojem": "Doplňující charakteristika: ekvivalentní pojem z publikovaného slovníku. Přípustná hodnota: identifikátor pojmu IRI. Vyplňujte podle potřeby.",
    "2. doplnění - související zdroj": "Doplňující charakteristika: zdroj, který nedefinuje, nýbrž upřesňuje význam pojmu. Přípustná hodnota: odkaz URL (ELI), případně volný text. Vyplňujte podle potřeby.",
    "2. doplnění - datový typ": "Doplňující charakteristika vlastnosti: typ očekávaných hodnot vlastnosti. Přípustná hodnota: XSD identifikátor datového typu. Vyplňujte podle potřeby.",
    "popis slovníku": "Doplňující informace o slovníku. Přípustná hodnota: volný text. Vyplňuje se na balíčku slovníku.",
    "adresa lokálního katalogu dat, ve kterém bude slovník registrován": "Adresa lokálního katalogu dat, ve kterém bude slovník registrován. Podle této adresy se vytvářejí identifikátory slovníku a jednotlivých pojmů. Přípustná hodnota: odkaz (URL). Pro převod EA XMI → JSON-LD je samostatně vyžadován tag adresa LKD s absolutním https:// IRI na balíčku rozhraniPackage.",
    "3. rpp - agenda (kód)": "Agenda, do které subjekt/objekt nebo jeho údaje patří jako agendové vlastní, tj. nepřebírané. Přípustná hodnota: kód agendy z RPP.",
    "3. rpp - agendový informační systém (kód)": "Agendový informační systém (AIS), pro který jsou údaje subjektu/objektu práva agendové vlastní, tj. nepřebírané. Přípustná hodnota: kód ISVS z RPP.",
    "3. rpp - je pojem sdílen v PPDF?": "Sdílení údaje, plánované nebo již uskutečněné, v propojeném datovém fondu. Přípustné hodnoty: Ano, Ne. Ne znamená, že údaj není a nebude sdílen v PPDF, nebo je sdílen mimo PPDF.",
    "3. rpp - je pojem veřejný?": "Určení, zda je údaj přístupný veřejnosti. Přípustné hodnoty: Ano, Ne.",
    "3. rpp - ustanovení dokládající neveřejnost pojmu": "Ustanovení, ze kterého vyplývá neveřejnost údaje. Vyplňuje se právě tehdy, když Je pojem veřejný? má hodnotu Ne. Přípustná hodnota: odkaz (URL), případně volný text.",
}


def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", value)).split())


def main():
    html = GUIDE.read_text(encoding="utf-8")
    sections = {}
    for section, body in re.findall(r'<section id="([^"]+)">(.*?)</section>', html, re.S):
        rows = {}
        for row in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            if len(cells) < 4:
                continue
            code = re.search(r"<code>(.*?)</code>", cells[0], re.S)
            if code:
                rows[plain(code[1])] = [plain(cell) for cell in cells]
        sections[section] = rows

    mdg = ROOT / "mdg/slovníkyMDG-datasets.xml"
    profile = ROOT / "mdg-authoring/exports/uml-profile.xml"
    definitions = ET.parse(mdg).findall("./UMLProfiles/UMLProfile/Content/Stereotypes/Stereotype")
    updates = {}
    for stereotype in definitions:
        name = stereotype.get("name")
        for tag in stereotype.findall("./TaggedValues/Tag"):
            key = tag.get("name")
            kind = tag.get("type") or "String"
            values = tag.get("values", "")
            description = None
            candidates = (["datova-sada"] if name == "datovaSada" else
                          ["distribuce", "podminky", "soubor" if name == "distribuceSouborKeStazeni" else "sluzba"]
                          if name.startswith("distribuce") else ["tagy-pojmu"])
            for section in candidates:
                if key in sections[section]:
                    cells = sections[section][key]
                    description = f"{cells[2]} Příklad: {cells[3]}. Výstup JSON-LD: {cells[1]}."
                    if section in ("datova-sada", "tagy-pojmu"):
                        description += f" Stav v převodníku: {cells[4]}; povinnost cílového schématu se může lišit."
                    break
            if key == "adresa LKD":
                description = "Povinné absolutní https:// IRI; určuje jmenný prostor generovaných IRI datových sad a pojmů. Výchozí hodnota neexistuje."
            if key in MANUAL_GUIDANCE:
                description = MANUAL_GUIDANCE[key]
                if key.startswith("3. rpp -"):
                    description += " Rozšíření pro RPP je volitelné; pokud je použijete, vyplňte všechny jeho charakteristiky, s podmínkou pro ustanovení o neveřejnosti."
                description += " Zdroj: Návod - Enterprise Architect, verze 1 (6. 1. 2025), oddíly 2.4–2.6."
            if key == "identifikátor":
                description += " Návod pro popis dat: u dosud nepublikovaného pojmu IRI nevyplňujte. Pro převzetí pojmu z jiného slovníku použijte IRI katalogizovaného pojmu."
            if key == "metoda sbírání pojmů":
                description += " Podrobně: přímo asociované pojmy. Standard: navíc vlastnosti v kompozici vybraných tříd a způsobilé pojmenované asociace. Agresivně: rekurzivně orientované pojmenované asociace, generalizace a kompozice."
            if (name.startswith("distribuce") or name == "tykaSePojmu") and key in ("4. 360/2023 - způsob získání údaje", "4. 360/2023 - způsob sdílení údaje", "4. 360/2023 - typ obsahu údaje"):
                options = {"4. 360/2023 - způsob získání údaje": "Základních registrů,Jiných agend,Vlastní,Provozní", "4. 360/2023 - způsob sdílení údaje": "Veřejně přístupné,Poskytované na žádost,Zpřístupňované pro výkon agendy,Nesdílené", "4. 360/2023 - typ obsahu údaje": "Identifikační,Evidenční,Statistické"}[key]
                kind, values = "enumeration", options
                description = f"Právě jedna česká hodnota. Povolené hodnoty: {options}."
                description += (" Volitelné; nevyplněné pole se vynechá." if name.startswith("distribuce") else " Na asociaci datové sady s vybraným pojmem jsou všechny tři platné klasifikace nutné pro vytvoření sdílí_údaj; jinak se celá položka vynechá. Nejde o klasifikaci samotné distribuce.")
            if description is None:
                description = f"{key}. Průvodce EA XMI → JSON-LD tento tag samostatně nepopisuje; převodník neznámé tagy zachová, ale při generování JSON-LD je ignoruje."
                if values:
                    description += f" Hodnoty profilu: {values}."
            updates[name, key] = (kind, description, values)

    # Replace only tag attributes, preserving unrelated XML and formatting.
    for path in (mdg, profile):
        original = path.read_bytes().decode("utf-8")
        def update_stereotype(match):
            block = match[0]
            name = ET.fromstring(block).get("name")
            def update_tag(match):
                tag = ET.fromstring(match[0])
                update = updates.get((name, tag.get("name")))
                if not update:
                    return match[0]
                result = match[0]
                for attr, value in zip(("type", "description", "values"), update):
                    quoted = escape(value, {'"': '&quot;'})
                    result = re.sub(fr'{attr}="[^"]*"', lambda _: f'{attr}="{quoted}"', result)
                return result
            return re.sub(r"<Tag\s[^>]+/>", update_tag, block)
        updated = re.sub(r"<Stereotype\s[^>]*>.*?</Stereotype>", update_stereotype, original, flags=re.S)
        ET.fromstring(updated)
        path.write_bytes(updated.encode("utf-8"))

    # Keep the editable EA profile attributes aligned with the exported XML.
    project = ROOT / "mdg-authoring/Slovníky-MDG-authoring.qea"
    with sqlite3.connect(project) as connection:
        for (stereotype, tag), (kind, description, values) in updates.items():
            rows = connection.execute("SELECT a.ID FROM t_attribute a JOIN t_object o ON o.Object_ID=a.Object_ID WHERE o.Name=? AND a.Name=?", (stereotype, tag)).fetchall()
            if not rows:
                print(f"Authoring project has no attribute: {stereotype}/{tag}")
                continue
            if len(rows) != 1:
                raise ValueError(f"Expected one authoring attribute: {stereotype}/{tag}")
            if kind in ("enumeration", "DateProperty", "Date"):
                connection.execute("UPDATE t_attribute SET Notes=? WHERE ID=?", (description, rows[0][0]))
            else:
                connection.execute("UPDATE t_attribute SET Notes=?, Type=?, Classifier='0' WHERE ID=?", (description, kind, rows[0][0]))
    print(f"Updated {len(updates)} tags in the MDG, exported UML profile and EA authoring project.")


if __name__ == "__main__":
    main()
