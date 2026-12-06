# Owner-only interactive launcher: checks Claude Code's handoff queue for the current repository
# and starts an interactive agy session on /assigned-tasks when open tasks exist.
# Never invoke this from Claude Code, orchestrate.py, or automated loops.
# Usage: .\scripts\agy-assigned.ps1 [-Model <model-id>] [-Repo <path>]
param([string]$Model = "", [string]$Repo = ".")

$python = $null
foreach ($candidate in @("python", "python3", "py")) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) {
        & $candidate --version *> $null
        if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
    }
}
if (-not $python) { throw "Python not found on PATH." }

$handoff = Join-Path $PSScriptRoot "handoff.py"
if (-not (Test-Path $handoff)) { throw "handoff.py not found at $handoff" }

$raw = & $python $handoff list --repo $Repo --state open --json
if ($LASTEXITCODE -ne 0) { throw "Failed to query handoff.py (exit code $LASTEXITCODE)." }

$parsed = ($raw -join "`n") | ConvertFrom-Json
$tasks = if ($null -eq $parsed) { @() } else { @($parsed) }
if ($tasks.Count -eq 0) {
    Write-Host "No pending assigned tasks from Claude Code for this repository."
    exit 0
}

Write-Host "Pending assigned tasks from Claude Code ($($tasks.Count)):"
foreach ($task in $tasks) {
    Write-Host "  - [$($task.id)] ($($task.state)) $($task.title)"
}

if (-not (Get-Command agy -ErrorAction SilentlyContinue)) {
    throw "agy CLI not found on PATH. Install Antigravity CLI and run again."
}

$agyArgs = @()
if ($Model) { $agyArgs += @("--model", $Model) }
$agyArgs += @("-i", "/assigned-tasks")

Push-Location $Repo
try {
    & agy @agyArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
