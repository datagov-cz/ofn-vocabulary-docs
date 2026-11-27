$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'Slovníky-MDG-authoring.qea'
$output = Join-Path $PSScriptRoot 'date-check'
New-Item -ItemType Directory -Force $output | Out-Null
$repo = New-Object -ComObject EA.Repository
try {
    if (-not $repo.OpenFile($project)) { throw 'Cannot open authoring project' }
    $profile = $repo.GetPackageByID(2)
    $datatype = $null
    foreach ($e in $profile.Elements) { if ($e.Name -eq 'DateProperty') { $datatype = $e } }
    if (-not $datatype) { $datatype = $profile.Elements.AddNew('DateProperty', 'DataType') }
    $datatype.Notes = 'Type=Date;'
    if (-not $datatype.Update()) { throw 'Cannot save DateProperty' }
    foreach ($e in $profile.Elements) {
        if ($e.Name -eq 'datovaSada') {
            foreach ($a in $e.Attributes) {
                if ($a.Name -like 'časové pokrytí -*') {
                    $a.Type = 'DateProperty'
                    $a.ClassifierID = $datatype.ElementID
                    if (-not $a.Update()) { throw 'Cannot assign date datatype' }
                }
            }
        }
    }
    # Include the datatype on the profile diagram so EA exports its definition.
    $diagram = $profile.Diagrams.GetAt(0)
    $present = $false
    foreach ($item in $diagram.DiagramObjects) { if ($item.ElementID -eq $datatype.ElementID) { $present = $true } }
    if (-not $present) {
        $item = $diagram.DiagramObjects.AddNew('l=1400;r=1600;t=0;b=100;', '')
        $item.ElementID = $datatype.ElementID
        if (-not $item.Update()) { throw 'Cannot add date datatype to profile diagram' }
    }
    $file = Join-Path $output 'date-profile.xml'
    if (-not $repo.SaveDiagramAsUMLProfile($diagram.DiagramGUID, $file)) { throw 'Profile export failed' }
    Write-Output "EA exported date profile: $file"
    $repo.CloseFile()
    $scratch = Join-Path $output 'date-sample.qea'
    if (-not (Test-Path $scratch)) { Copy-Item 'C:\Program Files\Sparx Systems\EA\EABase.qea' $scratch }
    if (-not $repo.OpenFile($scratch)) { throw 'Cannot open date test project' }
    # Repository.ImportTechnology is legacy-only and cannot load this modern
    # profile. Exercise the same Date definition as model-local property types.
    $model = $repo.Models.AddNew('Date test', 'Package')
    if (-not $model.Update()) { throw 'Cannot create test model' }
    $element = $model.Elements.AddNew('Date sample', 'Class')
    if (-not $element.Update()) { throw 'Cannot create sample' }
    $element.TaggedValues.Refresh()
    $values = @{'časové pokrytí - začátek'='2026-01-01'; 'časové pokrytí - konec'='2026-12-31'}
    foreach ($name in $values.Keys) {
        $definition = $null
        foreach ($candidate in $repo.PropertyTypes) { if ($candidate.Tag -eq $name) { $definition = $candidate } }
        if (-not $definition) { $definition = $repo.PropertyTypes.AddNew($name, 'Date export check') }
        $definition.Detail = 'Type=Date;'
        if (-not $definition.Update()) { throw 'Cannot define sample date type' }
        $tag = $element.TaggedValues.AddNew($name, $values[$name])
        if (-not $tag.Update()) { throw 'Cannot save sample date' }
    }
    $xmi = Join-Path $output 'date-sample.xmi'
    $result = $repo.GetProjectInterface().ExportPackageXMI($model.PackageGUID, 11, 1, 0, 0, 0, $xmi)
    if (-not (Test-Path $xmi)) { throw "XMI export failed: $result" }
    [xml]$exported = Get-Content -Raw -Encoding UTF8 $xmi
    foreach ($value in $values.Values) {
        if (-not $exported.SelectSingleNode("//*[@value='$value']")) { throw "Date missing from XMI export: $value" }
    }
    Write-Output "EA exported sample dates: $xmi"
} finally {
    try { $repo.CloseFile() } catch {}
    try { $repo.Exit() } catch {}
}
