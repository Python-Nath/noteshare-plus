param(
    [ValidateSet('python', 'pyinstaller', 'nuitka')]
    [string]$Mode = 'python'
)

$ErrorActionPreference = 'Stop'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Install Git for Windows, then run this installer again.'
}
if ($Mode -eq 'python') {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw 'Install Python 3.13 with the Windows Python launcher, then run the installer again.'
    }
    & py -3.13 --version
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 is required.' }
} elseif ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'Windows standalone archives target x86-64. Choose the Python installation on other architectures.'
}

$repositoryApi = 'https://api.github.com/repositories/1364426687'
$project = Invoke-RestMethod -Uri $repositoryApi
if ($project.full_name -notmatch '^Python-Nath/[A-Za-z0-9._-]+$') {
    throw 'Unable to resolve the GitHub project.'
}
$root = if ($env:NOTESHARE_PLUS_HOME) { $env:NOTESHARE_PLUS_HOME } else { Join-Path $HOME 'noteshare-plus' }
if (Test-Path -LiteralPath $root) {
    if (-not (Test-Path -LiteralPath (Join-Path $root '.git') -PathType Container)) {
        throw "The installation directory is already in use: $root"
    }
    $origin = & git -C $root remote get-url origin
    $origins = @($project.clone_url, $project.html_url, $project.ssh_url,
        'https://github.com/Python-Nath/sharing-revisions-notes-site.git',
        'git@github.com:Python-Nath/sharing-revisions-notes-site.git')
    if ($LASTEXITCODE -ne 0 -or $origin -notin $origins) {
        throw "The installation directory belongs to another repository: $root"
    }
    $branch = & git -C $root branch --show-current
    if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') {
        throw 'Switch the existing NotesShare+ checkout to main first.'
    }
    $changes = & git -C $root status --porcelain --untracked-files=no
    if ($LASTEXITCODE -ne 0 -or $changes) {
        throw 'The existing checkout has local changes.'
    }
    & git -C $root pull --ff-only origin main
} else {
    & git clone --single-branch --branch main $project.clone_url $root
}
if ($LASTEXITCODE -ne 0) { throw 'Could not download NotesShare+.' }

Push-Location -LiteralPath $root
try {
    if ($Mode -eq 'python') {
        & py -3.13 scripts/install-python.py --init-owner --start
        if ($LASTEXITCODE -ne 0) { throw 'Python installation or startup failed.' }
        return
    }

    $name = "noteshare-plus-$Mode-windows-x86_64"
    $archive = "$name.zip"
    $release = Invoke-RestMethod -Uri "$repositoryApi/releases/latest"
    $package = $release.assets | Where-Object name -eq $archive
    $manifest = $release.assets | Where-Object name -eq 'SHA256SUMS'
    if (-not $package -or -not $manifest) { throw "No verified release asset is available for $name." }

    $scratch = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString())
    New-Item -ItemType Directory -Path $scratch | Out-Null
    try {
        $zip = Join-Path $scratch $archive
        $sums = Join-Path $scratch 'SHA256SUMS'
        Invoke-WebRequest -UseBasicParsing -Uri $package.browser_download_url -OutFile $zip
        Invoke-WebRequest -UseBasicParsing -Uri $manifest.browser_download_url -OutFile $sums
        $pattern = '^([a-fA-F0-9]{64})\s+\*?(?:\./)?' + [regex]::Escape($archive) + '$'
        $expected = Get-Content -LiteralPath $sums | Select-String -Pattern $pattern
        $actual = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
        if (-not $expected -or $expected.Matches[0].Groups[1].Value -ne $actual) {
            throw "SHA-256 verification failed for $archive."
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $scratch
        $destination = Join-Path (Get-Location).Path 'bin'
        New-Item -ItemType Directory -Force -Path $destination | Out-Null
        $binary = Join-Path $destination "$name.exe"
        Copy-Item -LiteralPath (Join-Path $scratch "$name.exe") -Destination $binary -Force
    } finally {
        Remove-Item -LiteralPath $scratch -Recurse -Force
    }

    & $binary --data-dir ./instance ensure-owner
    if ($LASTEXITCODE -ne 0) { throw 'Owner setup failed.' }
    Write-Output 'Open http://127.0.0.1:8000/accueil'
    & $binary --data-dir ./instance
    if ($LASTEXITCODE -ne 0) { throw 'NotesShare+ could not start.' }
} finally {
    Pop-Location
}
