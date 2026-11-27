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
    $parent = $repo.Models.AddNew('Pattern binding check', 'Package')
    if (-not $parent.Update()) { throw 'Cannot create import destination' }
    $file = (Get-ChildItem (Join-Path $PSScriptRoot '../mdg') -Filter '*Pattern.xml').FullName
    $repo.GetProjectInterface().ImportPackageXMI($parent.PackageGUID, $file, 0, 0) | Out-Null
    $pkg = $repo.GetPackageByGuid('{842AFC0C-7020-E3B8-952D-7A5247F840C6}')
    $profileName = ([xml](Get-Content $file -Raw -Encoding UTF8)).SelectSingleNode('//*[local-name()="Profile"]').GetAttribute('name')
    $expected = Get-Content (Join-Path $PSScriptRoot 'pattern-tag-bindings.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $count = 0
    $connectors = @{}
    function Get-PackageElements($package) {
        foreach ($element in $package.Elements) { $element }
        foreach ($child in $package.Packages) { Get-PackageElements $child }
    }
    foreach ($e in (Get-PackageElements $parent)) {
        if ($e.Stereotype -in @('datovaSada','distribuceSouborKeStazeni','distribuceDatovaSluzba')) {
            foreach ($definition in $expected | Where-Object { $_.stereotype -eq $e.Stereotype }) {
                $tag = $e.TaggedValues.GetByName($definition.name)
                $fq = ($profileName + '::') + $e.Stereotype + '::' + $definition.name
                if ($tag.FQName -ne $fq) { throw "Imported tag is unbound: $fq ($($tag.FQName))" }
                $count++
            }
        }
        foreach ($c in $e.Connectors) { $connectors[$c.ConnectorID] = $c }
    }
    foreach ($c in $connectors.Values) {
        if ($c.Stereotype -ne 'tykaSePojmu') { continue }
        foreach ($definition in $expected | Where-Object { $_.stereotype -eq 'tykaSePojmu' }) {
            $tag = $c.TaggedValues.GetByName($definition.name)
            $fq = ($profileName + '::tykaSePojmu::') + $definition.name
            if ($tag.FQName -ne $fq) { throw "Imported connector tag is unbound: $fq" }
            $count++
        }
    }
    if ($count -ne 55) { throw "Expected 55 bound tags; found $count" }
    Write-Output "EA imported and recognized all $count stereotype tags. Scratch model: $ScratchPath"
} finally {
    $repo.CloseFile()
    $repo.Exit()
}
