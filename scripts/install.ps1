param([string]$Mode = '')

& {
    param([string]$Mode)

    $ErrorActionPreference = 'Stop'
    $useColor = -not $env:NO_COLOR -and -not [Console]::IsOutputRedirected
    $gui = $env:NOTESHARE_PLUS_GUI -eq 'yes'
    $interactive = -not $gui -and -not [Console]::IsInputRedirected
    if ($gui) {
        $ownerCredentials = [Console]::In.ReadLine()
        if (-not $ownerCredentials) { throw 'Missing first-owner input.' }
    }
    $banner = @"

  +------------------------+
  |       NotesShare+      |
  +------------------------+

"@
    if ($useColor) { Write-Host $banner -ForegroundColor Cyan } else { Write-Host $banner }

    function Read-InstallChoice([string]$Prompt, [string]$Heading, [int]$Selected, [array]$Choices) {
        $arrows = -not [Console]::IsOutputRedirected -and $Host.Name -eq 'ConsoleHost' -and [Console]::WindowWidth -ge 76 -and [Console]::WindowHeight -ge 8
        Write-Host ('  {0,-4} {1,-18} {2}' -f 'Key', $Heading, 'Description')
        while ($true) {
            for ($i = 0; $i -lt $Choices.Count; $i++) {
                $key, $label, $description = $Choices[$i]
                $marker = if ($i -eq $Selected) { '>' } else { ' ' }
                $row = '{0} [{1}]  {2,-18} {3}' -f $marker, $key, $label, $description
                if ($i -eq $Selected -and $useColor) { Write-Host $row -ForegroundColor Green }
                else { Write-Host $row }
            }
            if ($arrows) {
                Write-Host "  $Prompt (Up/Down or shortcut, then Enter): " -NoNewline
                $key = [Console]::ReadKey($true)
                if ($key.Key -in @('UpArrow', 'DownArrow')) {
                    $offset = if ($key.Key -eq 'UpArrow') { -1 } else { 1 }
                    $Selected = ($Selected + $offset + $Choices.Count) % $Choices.Count
                    [Console]::SetCursorPosition(0, [Math]::Max(0, [Console]::CursorTop - $Choices.Count))
                    continue
                }
                if ($key.Key -eq 'Enter') {
                    Write-Host ''
                    return ($Choices[$Selected][0])
                }
                $value = [string]$key.KeyChar
            } else {
                $value = ([string](Read-Host "  $Prompt")).Trim()
                if (-not $value) { return $Choices[$Selected][0] }
            }
            for ($i = 0; $i -lt $Choices.Count; $i++) {
                if ($Choices[$i][0] -eq $value) {
                    if (-not $arrows) { return ($Choices[$i][0]) }
                    $Selected = $i
                    break
                }
            }
            if ($arrows) { [Console]::SetCursorPosition(0, [Math]::Max(0, [Console]::CursorTop - $Choices.Count)) }
            else { Write-Host '  Choose one of the shortcuts shown above.' }
        }
    }

    if (-not $Mode) {
        $Mode = $env:NOTESHARE_PLUS_MODE
    }
    if (-not $Mode -and $interactive) {
        $options = @(
            @('1', 'Python', 'Source and virtual environment (default)'),
            @('2', 'Docker', 'Server in the background'),
            @('3', 'PyInstaller', 'Standalone executable'),
            @('4', 'Nuitka', 'Compiled standalone executable'),
            @('Q', 'Exit', 'Quit the installer')
        )
        $choice = Read-InstallChoice 'Choose an installation method' 'Installation' 0 $options
        if ($choice -eq 'Q') { Write-Host 'Installation cancelled.'; return }
        $Mode = @{'1' = 'python'; '2' = 'docker'; '3' = 'pyinstaller'; '4' = 'nuitka'}[$choice]
    }
    if (-not $Mode) { $Mode = 'python' }
    if ($Mode -notin @('python', 'docker', 'pyinstaller', 'nuitka')) {
        throw 'Set NOTESHARE_PLUS_MODE to python, docker, pyinstaller or nuitka.'
    }
    $Mode = $Mode.ToLowerInvariant()
    Write-Host "  Installation / $Mode"

    function Write-Step([string]$Message) {
        if ($useColor) { Write-Host "> $Message" -ForegroundColor Green }
        else { Write-Host "> $Message" }
    }

    function Install-Package([string]$Id) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw "Install $Id and run this installer again. Windows Package Manager (winget) can install it."
        }
        Write-Step "Installing $Id"
        & winget install --id $Id --exact --silent --accept-source-agreements --accept-package-agreements
        if ($LASTEXITCODE -ne 0) { throw "Could not install $Id with winget." }
        $env:Path += ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine') +
            ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    }

    function Assert-Docker {
        if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
            Install-Package 'Docker.DockerDesktop'
            throw 'Start Docker Desktop, finish its first-run setup or restart if requested, then rerun the installer.'
        }
        & docker compose version
        if ($LASTEXITCODE -ne 0) { throw 'Update Docker Desktop to a version with Docker Compose.' }
        & docker info --format '{{.ServerVersion}}'
        if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop in Linux container mode and rerun the installer.' }
    }

    function Invoke-HttpsCompose {
        & docker compose --project-directory $root -f deploy/https/compose.yaml @args
        if ($LASTEXITCODE -ne 0) { throw "HTTPS setup failed. Inspect the Compose output and check DNS, firewall and inbound TCP ports 80 and 443." }
    }

    function Get-EnvValue([string]$Name) {
        if (Test-Path -LiteralPath '.env' -PathType Leaf) {
            $pattern = '(?m)^[ \t]*(?:export[ \t]+)?' + $Name + '[ \t]*=[ \t]*[''""]?([0-9]+)[''""]?[ \t]*(?:#[^\r\n]*)?\r?$'
            $matchesFound = [regex]::Matches([IO.File]::ReadAllText((Join-Path $root '.env')), $pattern)
            if ($matchesFound.Count -gt 0) { return $matchesFound[$matchesFound.Count - 1].Groups[1].Value }
        }
    }

    function Initialize-SessionKey {
        if ($env:JWT_SECRET_KEY) { return }
        $file = Join-Path $root '.env'
        if (Test-Path -LiteralPath $file -PathType Leaf) {
            $content = [IO.File]::ReadAllText($file)
            $existing = [regex]::Matches($content, '(?m)^[ \t]*JWT_SECRET_KEY=([0-9a-f]{128})[ \t]*\r?$')
            if ($existing.Count) {
                $env:JWT_SECRET_KEY = $existing[$existing.Count - 1].Groups[1].Value
                return
            }
            if ($content -match '(?m)^[ \t]*(?:export[ \t]+)?JWT_SECRET_KEY[ \t]*=') {
                if ($Mode -ne 'docker') { throw 'Export JWT_SECRET_KEY explicitly to use your custom .env signing key.' }
                return
            }
        }

        if ($Mode -eq 'docker') {
            $config = & docker compose config --format json
            if ($LASTEXITCODE -ne 0) { throw 'Could not read the Docker Compose configuration.' }
            $project = ($config | Out-String | ConvertFrom-Json).name
            if (-not $project) { return }
            $existingVolume = & docker volume ls -q --filter "label=com.docker.compose.project=$project" --filter "label=com.docker.compose.volume=instance"
            if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the Docker data volume.' }
            if ($existingVolume) { return }
        } else {
            $dataDirectory = if ($env:SITE_DATA_DIR) { $env:SITE_DATA_DIR } else { Join-Path $root 'instance' }
            if ($env:DATABASE_URI -or (Test-Path (Join-Path $dataDirectory 'jwt_secret')) -or (Test-Path (Join-Path $dataDirectory 'users.db'))) { return }
        }

        $bytes = [byte[]]::new(64)
        $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            $generator.GetBytes($bytes)
            $env:JWT_SECRET_KEY = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
            return $env:JWT_SECRET_KEY
        } finally {
            $generator.Dispose()
        }
    }

    function Save-Environment {
        $file = Join-Path $root '.env'
        $content = if (Test-Path -LiteralPath $file) { [IO.File]::ReadAllText($file) } else { '' }
        $pattern = '(?m)^[ \t]*(?:export[ \t]+)?(?:SITE_PORT|JWT_COOKIE_SECURE)[ \t]*=[^\r\n]*(?:\r?\n|$)'
        $content = [regex]::Replace($content, $pattern, '').TrimEnd()
        if ($content) { $content += "`n" }
        $content += "SITE_PORT=$env:SITE_PORT`nJWT_COOKIE_SECURE=$env:JWT_COOKIE_SECURE`n"
        if ($newSessionKey -and $content -notmatch '(?m)^JWT_SECRET_KEY=') {
            $content += "JWT_SECRET_KEY=$newSessionKey`n"
            if (-not (Test-Path -LiteralPath $file)) { New-Item -ItemType File -Path $file | Out-Null }
            $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
            $acl = Get-Acl -LiteralPath $file
            $acl.SetAccessRuleProtection($true, $false)
            foreach ($rule in @($acl.Access)) { $acl.RemoveAccessRuleSpecific($rule) }
            $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($identity.User, 'FullControl', 'Allow'))
            Set-Acl -LiteralPath $file -AclObject $acl
        }
        [IO.File]::WriteAllText($file, $content, [Text.UTF8Encoding]::new($false))
    }

    function Import-NotesShareCa([string]$Certificate) {
        $pem = [IO.File]::ReadAllText($Certificate)
        $match = [regex]::Match($pem, '\A-----BEGIN CERTIFICATE-----\r?\n([A-Za-z0-9+/=\r\n]+)\r?\n-----END CERTIFICATE-----\r?\n?\z')
        if (-not $match.Success) { throw 'Expected one PEM-encoded CA certificate.' }

        $bytes = [Convert]::FromBase64String($match.Groups[1].Value)
        $root = [Security.Cryptography.X509Certificates.X509Certificate2]::new($bytes)
        try {
            $constraints = $root.Extensions['2.5.29.19']
            if (-not $constraints.CertificateAuthority -or $root.HasPrivateKey) {
                throw 'The exported file must contain only a public CA certificate.'
            }

            $sha256 = [Security.Cryptography.SHA256]::Create()
            try {
                $fingerprint = [BitConverter]::ToString($sha256.ComputeHash($root.RawData)).Replace('-', ':')
                Write-Host "  Root certificate SHA-256: $fingerprint"
            } finally {
                $sha256.Dispose()
            }

            $store = [Security.Cryptography.X509Certificates.X509Store]::new('Root', 'CurrentUser')
            try {
                $store.Open('ReadWrite')
                if (-not $store.Certificates.Find('FindByThumbprint', $root.Thumbprint, $false).Count) {
                    $store.Add($root)
                }
                if (-not $store.Certificates.Find('FindByThumbprint', $root.Thumbprint, $false).Count) {
                    throw 'Windows did not add the certificate to the current user root store.'
                }
            } finally {
                $store.Dispose()
            }
        } finally {
            $root.Dispose()
        }
    }

    function Add-LocalCaTrust {
        if (-not $caCertificate) { return }
        $choice = $env:NOTESHARE_PLUS_TRUST_CA
        if (-not $choice -and $interactive) {
            try {
                $choice = Read-Host 'Trust the NotesShare+ local CA for the current Windows user? [y/N]'
            } catch {
                Write-Warning 'The trust prompt could not be displayed. Keeping the certificate for manual import.'
                return
            }
        }
        if ($choice -in @('y', 'yes')) {
            try {
                Import-NotesShareCa -Certificate $caCertificate
                Write-Step 'NotesShare+ local CA is trusted for the current Windows user'
            } catch {
                Write-Warning "Could not import the local CA. HTTPS is active and the certificate is available for manual import. $($_.Exception.Message)"
            }
        } elseif ($choice -and $choice -notin @('n', 'no')) {
            Write-Warning 'Use yes or no for NOTESHARE_PLUS_TRUST_CA. Keeping the exported certificate for manual import.'
        }
    }

    function Start-PublicHttps {
        if (-not $publicAddress) { return }
        Invoke-HttpsCompose up --detach --wait renew
        Invoke-HttpsCompose run --rm -T certbot enable
        Write-Step 'Waiting for the HTTPS listener on port 443'
        $trustOptions = @()
        if ($caCertificate) { $trustOptions = @('--cacert', $caCertificate, '--ssl-no-revoke') }
        for ($attempt = 0; $attempt -lt 15; $attempt++) {
            $probe = & curl.exe -fs --noproxy '*' --max-time 3 @trustOptions --connect-to "${publicAddress}:443:127.0.0.1:443" "https://$publicAddress/.well-known/noteshare-tls"
            if ($LASTEXITCODE -eq 0 -and $probe -eq 'NotesShare+ TLS') {
                Add-LocalCaTrust
                return
            }
            Start-Sleep -Seconds 1
        }
        throw 'The HTTPS listener could not be reached. Check port 443 and the proxy logs.'
    }

    function Test-FreeSitePort([int]$Port) {
        $client = [Net.Sockets.TcpClient]::new()
        try {
            $client.Connect('127.0.0.1', $Port)
            return $false
        } catch {
            $errorCause = $_.Exception.GetBaseException()
            if ($errorCause -is [Net.Sockets.SocketException] -and $errorCause.SocketErrorCode -eq 'ConnectionRefused') {
                return $true
            }
            throw
        } finally {
            $client.Dispose()
        }
    }

    function Select-SitePort {
        $requested = [int]$env:SITE_PORT
        if (Test-FreeSitePort $requested) { return }
        if ($Mode -eq 'docker' -and (Get-Command docker -ErrorAction SilentlyContinue)) {
            try {
                $binding = & docker compose port site 8000 2>$null
                if ($LASTEXITCODE -eq 0 -and $binding -eq "127.0.0.1:${requested}") { return }
            } catch {
                # An unavailable Docker daemon cannot own a Compose binding.
            }
        }
        if ($explicitPort -or $env:JWT_COOKIE_SECURE -eq '1') {
            throw "Port $requested is in use. Stop the service using it or set SITE_PORT to a free port, then rerun."
        }
        $candidate = $requested
        for ($count = 0; $count -lt 20; $count++) {
            $candidate++
            if ($candidate -gt 65535) { $candidate = 8000 }
            if (Test-FreeSitePort $candidate) {
                $env:SITE_PORT = [string]$candidate
                Write-Step "Port $requested is in use. Using port $candidate."
                return
            }
        }
        throw "No free port found near $requested. Set SITE_PORT to a free port and rerun."
    }

    function Get-SiteAddress {
        if ($publicAddress) { return "https://$publicAddress/accueil" }
        if ($env:JWT_COOKIE_SECURE -ne '1') { return "http://127.0.0.1:$env:SITE_PORT/accueil" }
    }

    function Show-Address {
        $siteUrl = Get-SiteAddress
        if ($siteUrl) {
            Write-Step "Open $siteUrl"
            if ($caCertificate) { Write-Host "Local CA certificate for manual import or other devices: $caCertificate" }
        } else {
            Write-Step "Open your existing HTTPS address. The backend is listening on port $env:SITE_PORT."
        }
        if ($gui) { Write-Output "NOTESHARE_PLUS_READY $env:SITE_PORT $siteUrl" }
        Write-Host 'Sign in with the owner account to finish setup.'
    }

    function Test-SiteReady([Diagnostics.Process]$Server) {
        Start-Sleep -Seconds 2
        for ($count = 0; $count -lt 50; $count++) {
            if ($Server.HasExited) { return $false }
            try {
                $page = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$env:SITE_PORT/accueil" -TimeoutSec 2
                if ($page.Content.Contains('NotesShare+')) { return $true }
            } catch { }
            Start-Sleep -Milliseconds 400
        }
        return $false
    }

    function Open-SiteBrowser {
        $siteUrl = Get-SiteAddress
        if (-not $gui -and $siteUrl -and $env:NOTESHARE_PLUS_OPEN_BROWSER -ne 'no') {
            try { Start-Process $siteUrl }
            catch { Write-Warning "Open $siteUrl in your browser." }
        }
    }

    function Start-LocalSite([string]$Executable) {
        $requested = $env:SITE_PORT
        Select-SitePort
        if ($env:SITE_PORT -ne $requested) { Save-Environment }
        Start-PublicHttps
        $dataDirectory = Join-Path $root 'instance'
        New-Item -ItemType Directory -Force -Path $dataDirectory | Out-Null
        $log = Join-Path $dataDirectory ("server-" + [guid]::NewGuid().ToString('N'))
        $server = Start-Process -FilePath $Executable -ArgumentList (@($args) + @('--port', $env:SITE_PORT)) `
            -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$log.out" `
            -RedirectStandardError "$log.err" -PassThru
        if (-not (Test-SiteReady $server)) {
            Get-Content "$log.err" -Tail 15
            throw "NotesShare+ did not respond on port $env:SITE_PORT. Server logs: $log.out and $log.err"
        }
        Show-Address
        Open-SiteBrowser
        Write-Step "Server running in the background (PID $($server.Id))"
        Write-Host "Server logs: $log.out and $log.err"
    }

    function Invoke-ReleaseDownload([string]$Url, [string]$Destination) {
        for ($attempt = 1; $attempt -le 3; $attempt++) {
            try {
                $stamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
                Invoke-WebRequest -UseBasicParsing -Uri "${Url}?download=$stamp" -OutFile $Destination -TimeoutSec 180
                return
            } catch {
                if ($attempt -eq 3) { throw "Release download unavailable: $([IO.Path]::GetFileName($Destination)). Try again or choose Python." }
                Start-Sleep -Seconds 2
            }
        }
    }

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Install-Package 'Git.Git'
        if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Open a new PowerShell window and rerun the installer.' }
    }
    if ($Mode -eq 'python') {
        $hasPython = $false
        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3.13 --version
            $hasPython = $LASTEXITCODE -eq 0
        }
        if (-not $hasPython) {
            Install-Package 'Python.Python.3.13'
            if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Open a new PowerShell window and rerun the installer.' }
            & py -3.13 --version
            if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 with the Windows Python launcher is required.' }
        }
    } elseif ($Mode -ne 'docker' -and $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
        throw 'Windows standalone archives target x86-64. Choose the Python installation on other architectures.'
    }

    Write-Step 'Downloading the project from GitHub'
    $repositoryApi = 'https://api.github.com/repositories/1364426687'
    $project = Invoke-RestMethod -Uri $repositoryApi
    if ($project.full_name -notmatch '^Python-Nath/[A-Za-z0-9._-]+$') {
        throw 'Unable to resolve the GitHub project.'
    }
    $root = if ($env:NOTESHARE_PLUS_HOME) { $env:NOTESHARE_PLUS_HOME } else { Join-Path $HOME 'noteshare-plus' }
    $root = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($root)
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

    $originalSessionKey = $env:JWT_SECRET_KEY
    Push-Location -LiteralPath $root
    try {
        $explicitPort = [bool]$env:SITE_PORT
        if (-not $env:SITE_PORT) { $env:SITE_PORT = Get-EnvValue 'SITE_PORT' }
        if (-not $env:SITE_PORT) { $env:SITE_PORT = '8000' }
        if ($env:SITE_PORT -notmatch '^[0-9]{1,5}$' -or [int]$env:SITE_PORT -lt 1 -or [int]$env:SITE_PORT -gt 65535) {
            throw 'SITE_PORT must be between 1 and 65535.'
        }
        if (-not $env:JWT_COOKIE_SECURE) { $env:JWT_COOKIE_SECURE = Get-EnvValue 'JWT_COOKIE_SECURE' }
        if (-not $env:JWT_COOKIE_SECURE) { $env:JWT_COOKIE_SECURE = '0' }
        if ($env:JWT_COOKIE_SECURE -notin @('0', '1')) { throw 'JWT_COOKIE_SECURE must be 0 or 1.' }

        if ($Mode -eq 'docker') { Assert-Docker }
        Select-SitePort

        $publicAddress = $null
        $caCertificate = $null
        $choice = $env:NOTESHARE_PLUS_HTTPS
        if (-not $choice -and $interactive) {
            Write-Host 'HTTPS uses Docker Desktop 4.34+ with Linux containers and Enable host networking turned on.'
            $options = @(
                @('L', "Let's Encrypt", 'Public domain or IP (inbound ports 80 and 443)'),
                @('S', 'Self-signed', 'Localhost, internal name or private IP'),
                @('N', 'Local HTTP', 'This computer only (default)'),
                @('Q', 'Exit', 'Quit the installer')
            )
            $choice = Read-InstallChoice 'Choose HTTPS mode' 'Connection' 2 $options
            if ($choice -eq 'Q') { Write-Host 'Installation cancelled.'; return }
        }
        $selfSigned = $choice -in @('s', 'self-signed')
        if ($selfSigned -or $choice -in @('l', 'y', 'yes', 'letsencrypt')) {
            $siteAddress = $env:NOTESHARE_PLUS_HOST
            $email = $env:NOTESHARE_PLUS_EMAIL
            if ($selfSigned) {
                if (-not $siteAddress -and $interactive) { $siteAddress = Read-Host 'Hostname or IP [localhost]' }
                if (-not $siteAddress) { $siteAddress = 'localhost' }
                $prepare = 'prepare-local'
            } else {
                if (-not $siteAddress -and $interactive) { $siteAddress = Read-Host 'Public domain or public IP' }
                if (-not $email -and $interactive) {
                    Write-Host "Continuing requests a certificate under the Let's Encrypt subscriber agreement."
                    $email = Read-Host 'Contact email'
                }
                if (-not $siteAddress -or -not $email) { throw "Provide NOTESHARE_PLUS_HOST and NOTESHARE_PLUS_EMAIL for Let's Encrypt." }
                $prepare = 'prepare'
            }
            if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) { throw 'Install curl.exe to verify the HTTPS endpoint.' }
            if ([int]$env:SITE_PORT -in @(80, 443)) { throw 'Choose a backend SITE_PORT other than 80 or 443 for HTTPS.' }
            Assert-Docker
            Write-Step 'Preparing the HTTPS proxy on port 80'
            Invoke-HttpsCompose run --rm -T certbot $prepare -- $siteAddress
            Invoke-HttpsCompose up --detach --wait proxy
            $probe = & curl.exe -fsS --noproxy '*' --max-time 5 http://127.0.0.1/.well-known/acme-challenge/noteshare-ready
            if ($LASTEXITCODE -ne 0 -or $probe -ne 'NotesShare+ ACME') { throw 'The local proxy is unavailable. Check port 80 and Docker Desktop host networking.' }
            if ($selfSigned) {
                Write-Step 'Creating the local HTTPS certificate'
                Invoke-HttpsCompose run --rm -T certbot issue-local
                $caData = @(Invoke-HttpsCompose run --rm -T certbot export-ca)
                if ($caData -notcontains '-----BEGIN CERTIFICATE-----') { throw 'Could not export the local certificate authority.' }
                $caCertificate = Join-Path $root 'noteshare-local-ca.crt'
                [IO.File]::WriteAllLines($caCertificate, [string[]]$caData, [Text.UTF8Encoding]::new($false))
            } else {
                Write-Step "Requesting the Let's Encrypt certificate"
                Invoke-HttpsCompose run --rm -T certbot issue -- $email
            }
            $publicAddress = Invoke-HttpsCompose run --rm -T certbot address
            $env:JWT_COOKIE_SECURE = '1'
        } elseif ($choice -and $choice -notin @('n', 'no')) {
            throw 'Use letsencrypt, self-signed or no for NOTESHARE_PLUS_HTTPS.'
        }
        $newSessionKey = Initialize-SessionKey
        Save-Environment

        if ($Mode -eq 'python') {
            Write-Step 'Installing Python dependencies and initializing the owner'
            if ($gui) {
                $ownerCredentials | & py -3.13 scripts/install-python.py --owner-stdin
                $ownerCredentials = $null
            } else {
                & py -3.13 scripts/install-python.py --init-owner
            }
            if ($LASTEXITCODE -ne 0) { throw 'Python installation or owner setup failed.' }
            $previousPythonPath = $env:PYTHONPATH
            try {
                $env:PYTHONPATH = $root
                Start-LocalSite (Join-Path $root '.venv/Scripts/python.exe') -u packaging/launcher.py
            } finally {
                $env:PYTHONPATH = $previousPythonPath
            }
            return
        }
        if ($Mode -eq 'docker') {
            Write-Step 'Building and starting the Docker deployment'
            & docker build --tag noteshare-plus-local:initial .
            if ($LASTEXITCODE -ne 0) { throw 'The Docker build failed.' }
            & docker compose up --detach --wait --pull never site
            if ($LASTEXITCODE -ne 0) { throw 'The Docker deployment could not start.' }
            if ($gui) {
                $ownerCredentials | & docker compose exec -T site flask --app app ensure-owner --credentials-stdin
                $ownerCredentials = $null
            } else {
                & docker compose exec site flask --app app ensure-owner
            }
            if ($LASTEXITCODE -ne 0) { throw 'Owner setup failed.' }
            Start-PublicHttps
            Show-Address
            Open-SiteBrowser
            return
        }

        Write-Step 'Downloading and verifying the standalone release'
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
            Invoke-ReleaseDownload $package.browser_download_url $zip
            Invoke-ReleaseDownload $manifest.browser_download_url $sums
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

        if ($gui) {
            $ownerCredentials | & $binary --data-dir ./instance ensure-owner --credentials-stdin
            $ownerCredentials = $null
        } else {
            & $binary --data-dir ./instance ensure-owner
        }
        if ($LASTEXITCODE -ne 0) { throw 'Owner setup failed.' }
        Start-LocalSite $binary --data-dir ./instance
    } finally {
        $env:JWT_SECRET_KEY = $originalSessionKey
        Pop-Location
    }
} $Mode
