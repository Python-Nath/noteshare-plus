param(
    [Parameter(Mandatory = $true)]
    [string]$Executable
)

$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Executable
if ($file.PSIsContainer -or $file.Name -notlike 'revision-notes-*-windows-*.exe') {
    throw 'Select an extracted Windows release executable.'
}
$destination = Join-Path $env:LOCALAPPDATA 'RevisionNotes'
New-Item -ItemType Directory -Force -Path $destination | Out-Null
$installed = Join-Path $destination $file.Name
Copy-Item -LiteralPath $file.FullName -Destination $installed
Write-Output "Installed $installed"
