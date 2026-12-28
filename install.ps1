#Requires -Version 5.1
# Link skills\pit-crew into the personal Claude Code skills folder.
$ErrorActionPreference = 'Stop'

$source = Join-Path $PSScriptRoot 'skills\pit-crew'
$skills = Join-Path $HOME '.claude\skills'
$link = Join-Path $skills 'pit-crew'

New-Item -ItemType Directory -Force $skills | Out-Null
if (Test-Path $link) {
    $item = Get-Item $link -Force
    if ($item.LinkType -ne 'Junction') {
        throw "$link exists and is not a link made by this script. Move it away first."
    }
    $item.Delete()
}
New-Item -ItemType Junction -Path $link -Target $source | Out-Null
Write-Host "Installed: $link -> $source"
