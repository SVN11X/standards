# Builds, validates and installs the native Antigravity plugin for Desktop App and agy CLI.
# Usage: .\scripts\install-antigravity.ps1 [-OutDir PATH] [-BuildOnly]
param([string]$OutDir = "", [switch]$BuildOnly)

function Assert-Ok([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE." }
}

$root = Split-Path -Parent $PSScriptRoot
$python = $null
foreach ($candidate in @("py", "python")) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) {
        & $candidate -c "import yaml" *> $null
        if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
    }
}
if (-not $python) { throw "Python with PyYAML not found. Run: python -m pip install pyyaml" }

$cleanup = $false
if (-not $OutDir) {
    $OutDir = Join-Path ([System.IO.Path]::GetTempPath()) ("antigravity-standards-" + [guid]::NewGuid().ToString())
    $cleanup = $true
}

try {
    & $python (Join-Path $root "scripts\standard.py") antigravity-plugin $OutDir
    Assert-Ok "Building the Antigravity plugin"

    if (-not (Get-Command agy -ErrorAction SilentlyContinue)) {
        if ($BuildOnly) {
            Write-Host "Built Antigravity plugin in $OutDir (agy not found on PATH; skipped validate and install)."
            return
        }
        throw "agy CLI not found on PATH. Install Antigravity CLI, or run with -BuildOnly -OutDir <path>."
    }

    agy plugin validate --strict $OutDir
    Assert-Ok "Validating the Antigravity plugin"

    if (-not $BuildOnly) {
        agy plugin install $OutDir
        if ($LASTEXITCODE -ne 0) {
            $dest = Join-Path $HOME ".gemini\config\plugins\standards"
            Write-Warning "agy plugin install failed (a Windows rename lock can happen while Antigravity Desktop App is open). Installing the validated bundle directly to $dest."
            if (Test-Path $dest) {
                Get-ChildItem -Force $dest | Remove-Item -Recurse -Force
            } else {
                New-Item -ItemType Directory -Path $dest -Force | Out-Null
            }
            Copy-Item -Path (Join-Path $OutDir "*") -Destination $dest -Recurse -Force -ErrorAction Stop
            agy plugin validate --strict $dest
            Assert-Ok "Validating the installed Antigravity plugin"
        }
        Write-Host "Installed SVN11X/standards plugin into Antigravity."
    } else {
        Write-Host "Built and validated Antigravity plugin in $OutDir"
    }
} finally {
    if ($cleanup -and (Test-Path $OutDir)) {
        Remove-Item -Recurse -Force $OutDir
    }
}
