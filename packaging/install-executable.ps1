param(
    [Parameter(Mandatory = $true)]
    [string]$Executable
)

$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Executable
if ($file.PSIsContainer -or $file.Name -notlike 'noteshare-plus-*-windows-*.exe') {
    throw 'Select an extracted Windows release executable.'
}
$destination = Join-Path $env:LOCALAPPDATA 'NotesSharePlus'
New-Item -ItemType Directory -Force -Path $destination | Out-Null
$installed = Join-Path $destination $file.Name
Copy-Item -LiteralPath $file.FullName -Destination $installed
Write-Output "Installed $installed"
