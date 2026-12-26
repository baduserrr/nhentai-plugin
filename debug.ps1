# Build, reinstall into Calibre, then open Calibre in debug mode
& "$PSScriptRoot\build.ps1"
$zip = Get-ChildItem "$PSScriptRoot\dist\*.zip" | Sort-Object LastWriteTime | Select-Object -Last 1
calibre-customize -r 'nhentai.net'
calibre-customize -a $zip.FullName
calibre-debug -g