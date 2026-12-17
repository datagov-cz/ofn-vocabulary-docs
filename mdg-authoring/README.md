# OFN Popis dat a rozhraní MDG authoring project

Open `Slovníky-MDG-authoring.qea` in Enterprise Architect. This is the **source model for the MDG**, not a model that uses the MDG. Its three profile packages contain:

- **UML Profile:** the eleven stereotypes, their tagged value attributes and enumerations, metaclass extensions, and a `QuickLink` Document Artifact with the 14 endpoint rules.
- **Toolbox Profile:** the original **Slovníky** page and the separate **Datové sady** page.
- **Diagram Profile:** the **Slovníky** and **Rozhraní** diagram types, both with the OFN toolbox.

The UML and toolbox profile diagrams are named `Slovníky`. Toolbox item references use the `Slovníky::` UML profile namespace. The diagram profile diagram is named `ofnVoc` to match the technology ID used in the model templates.

## Edit and generate

1. Edit the profile elements and connectors in the `.qea` project. To change a tagged value, edit an attribute on its stereotype. Enumeration options are attributes on the `Enum_*` elements. To change Quick Linker rules, edit the linked document on the `QuickLink` artifact; `QuickLink.txt` is a text copy for reference.
2. Save the project. Run `export-profiles.ps1` in Windows PowerShell, or save the diagram in each profile package as a UML Profile in EA. This writes `exports/uml-profile.xml`, `exports/toolbox-profile.xml`, and `exports/diagram-profile.xml`.
3. In EA, choose **Specialize → Technologies → Publish Technology → Publish Technology**, create a new MTS file, and select the exported files on their respective wizard pages. Use the name **OFN Popis dat a rozhraní**, technology ID `ofnVoc`, and the description from the reference MDG's top-level `Documentation` element.
4. Run `py mdg-authoring/finalize-mdg.py path\to\generated-mdg.xml` from the repository root. This replaces any wizard sample named `Template Name` with the registered models and copies each pattern XML and its matching RTF description beside the generated MDG. Replace the previous **OFN Slovníky** technology registration with the generated MDG and its adjacent pattern files, then restart EA before using the Model Builder.

If you regenerate from an MTS file, also replace its sample `<ModelTemplates>` entry with the following block inside `<MDG.Selections>` before running the EA wizard again:

```xml
<ModelTemplates>
  <Model name="Příkladový slovník z metodiky popisu dat"
         description="Ukázkový slovník pojmů a vztahů"
         location="slovníkyPattern.xml" default="yes"
         icon="34" isFramework="false"/>
  <Model name="Prázdný diagram Slovníky" description="Prázdný diagram s panelem nástrojů Slovníky" location="slovníkyEmptyPattern.xml" default="no" icon="34" isFramework="false"/>
  <Model name="Prázdný model slovníku a rozhraní" description="Balíčky Slovník a Rozhraní s prázdnými diagramy" location="slovníkyStructurePattern.xml" default="no" icon="34" isFramework="false"/>
</ModelTemplates>
```

The existing `../mdg/slovníkyMDG-datasets.xml` is the reference output. **Prázdný diagram Slovníky** imports one package with an empty Slovníky diagram and its MDG toolbox. **Prázdný model slovníku a rozhraní** imports a root package containing a `slovnikyPackage` and a `rozhraniPackage`, with an empty Slovníky and Rozhraní diagram respectively. The populated example is the default wizard entry. The project was checked by exporting all three profiles from EA. The MDG references `../mdg/slovníkyPattern.xml` as a model template. It has one plain container package for EA import, containing the vocabulary package with its example diagram and a sibling `Rozhraní` package stereotyped `rozhraniPackage`. That package owns the dataset, CSV file distribution, API service distribution, their associations, and the Rozhraní example diagram; vocabulary terms remain in the sibling vocabulary package. The dataset uses `standard` term collection and is linked to the existing `Řidič` and `Řidičský průkaz` terms through the stereotyped `týká se pojmu` association. Both example associations have the three classification values needed for `sdílí_údaj`. The example associations use their stereotypes as labels. The `rozhraniPackage` package owns the profile-bound `adresa LKD` tag. Its description spells out the abbreviation for the local data catalog and the canonical tag name is used by the XMI converter. The vocabulary example includes both catalog and code-list tags on every subject and object type. Replace the template address with the absolute HTTPS IRI for your namespace before converting. The `example.org` distribution URLs, ISVS code `1234`, and CC BY terms of use are illustrative values; replace them with values appropriate to the real dataset before publication.

`build-project.ps1` reconstructs a fresh authoring project from the reference MDG using the installed EA automation interface. It refuses to overwrite a project that already contains profile packages, so edits made in EA remain safe.

The canonical association stereotypes are `tykaSePojmu` and `zpristupneniDatoveSady`. Classification tags on distributions and dataset–term associations use the same `4. 360/2023 - ` names as vocabulary terms. Each classification accepts one enumeration value on distributions and dataset–term associations.

EA identifies profile-owned tags through the first half of their GUID, as well as the element's stereotype. Arbitrary tag GUIDs import as ordinary tags: they appear on the Tags tab but leave the stereotype section on the Element tab empty. `pattern-tag-bindings.json` records native tag GUIDs generated by EA for these stereotypes; only their profile-specific prefixes are used. Run `py mdg-authoring/complete-pattern-tags.py` to restore those prefixes while preserving each template tag's unique suffix and to complete the example dataset–term classifications. If profile or tag names change, capture new native GUIDs before updating this reference. `check-pattern-binding.ps1` imports the template into a temporary EA project and loads the reference MDG and checks 75 tags through their `FQName`. Existing imported models are not changed by repairing the template; create a fresh example from the updated template to obtain its corrected bindings.

The dataset's temporal coverage attributes use the profile-local `DateProperty` datatype (`Type=Date;`). `check-dates.ps1` exports that definition through EA and checks date storage in an isolated model using equivalent model-local Date definitions, exporting XMI 2.1. It does not exercise the interactive calendar picker. `apply-tag-types.py` synchronizes the approved names and types across the XML, model template, guides, and editable authoring project.
