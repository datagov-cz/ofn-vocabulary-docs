param([string]$ScratchPath)
$ErrorActionPreference = 'Stop'
if (-not $ScratchPath) {
    $ScratchPath = Join-Path $env:TEMP ('ofn-import-binding-' + [guid]::NewGuid() + '.qea')
    Copy-Item 'C:\Program Files\Sparx Systems\EA\EABase.qea' $ScratchPath
}
$repo = New-Object -ComObject EA.Repository
try {
    if (-not $repo.OpenFile($ScratchPath)) { throw 'Cannot open scratch model' }
    $repo.SuppressEADialogs = $true
    $mdg = (Get-ChildItem (Join-Path $PSScriptRoot '../mdg') -Filter '*datasets.xml').FullName
    if (-not $repo.ImportTechnology([System.IO.File]::ReadAllText($mdg))) {
        throw 'Cannot load the reference MDG into the scratch model'
    }
    $parent = $repo.Models.AddNew('Pattern binding check', 'Package')
    if (-not $parent.Update()) { throw 'Cannot create import destination' }
    $template = ([xml][System.IO.File]::ReadAllText($mdg)).SelectSingleNode('/MDG.Technology/ModelTemplates/Model[@default="yes"]')
    $file = Join-Path (Split-Path $mdg) $template.GetAttribute('location')
    $repo.GetProjectInterface().ImportPackageXMI($parent.PackageGUID, $file, 0, 0) | Out-Null
    $profileName = ([xml](Get-Content $file -Raw -Encoding UTF8)).SelectSingleNode('//*[local-name()="Profile"]').GetAttribute('name')
    $expected = Get-Content (Join-Path $PSScriptRoot 'pattern-tag-bindings.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $count = 0
    $connectors = @{}
    function Get-PackageElements($package) {
        foreach ($element in $package.Elements) { $element }
        foreach ($child in $package.Packages) {
            $child.Element
            Get-PackageElements $child
        }
    }
    function Test-ProfileTags($item) {
        foreach ($definition in $expected | Where-Object { $_.stereotype -eq $item.Stereotype }) {
            $tag = $item.TaggedValues.GetByName($definition.name)
            $fq = "$profileName`::$($item.Stereotype)::$($definition.name)"
            if ($tag.FQName -ne $fq) { throw "Imported tag is unbound: $fq ($($tag.FQName))" }
            1
        }
    }
    foreach ($e in (Get-PackageElements $parent)) {
        $count += (Test-ProfileTags $e | Measure-Object).Count
        foreach ($c in $e.Connectors) { $connectors[$c.ConnectorID] = $c }
    }
    foreach ($c in $connectors.Values) {
        if ($c.Stereotype -in @('tykaSePojmu', 'zpristupneniDatoveSady') -and $c.Name) {
            throw "Unexpected association name: $($c.Name)"
        }
        $count += (Test-ProfileTags $c | Measure-Object).Count
    }
    if ($count -ne 75) { throw "Expected 75 bound tags; found $count" }
    Write-Output "EA imported and recognized all $count stereotype tags. Scratch model: $ScratchPath"
} finally {
    $repo.CloseFile()
    $repo.Exit()
}
