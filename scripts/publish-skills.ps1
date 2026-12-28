# Builds the public skills repository from this standard and publishes it, with a release that holds the ZIP files.
# The skills repository is generated output: each run commits the new files on top of the published ones.
# Usage: .\scripts\publish-skills.ps1 [-Owner SVN11X]
param([string]$Owner = "SVN11X")

function Assert-Ok([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE." }
}

$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path ([System.IO.Path]::GetTempPath()) ("skills-" + [guid]::NewGuid().ToString())

# The python command on Windows can be a Microsoft Store shortcut, so prefer the py launcher.
$python = $null
foreach ($candidate in @("py", "python")) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) {
        & $candidate -c "import yaml" *> $null
        if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
    }
}
if (-not $python) { throw "Python with PyYAML not found. Install Python, then run: python -m pip install pyyaml" }

& $python (Join-Path $root "scripts\standard.py") skills-repo $out
Assert-Ok "Building the skills repository"
$version = (Get-Content (Join-Path $out "VERSION") -Raw).Trim()

Push-Location (Join-Path $out "repo")
try {
    git init -q -b main
    Assert-Ok "git init"
    gh repo view "$Owner/skills" *> $null
    $exists = $LASTEXITCODE -eq 0
    if ($exists) {
        # Start from the published commit, so the new one adds to its history and needs no force push.
        git remote add origin "https://github.com/$Owner/skills.git"
        git fetch -q --depth 1 origin main
        Assert-Ok "git fetch"
        git update-ref refs/heads/main FETCH_HEAD
        Assert-Ok "git update-ref"
    }
    git add -A
    Assert-Ok "git add"
    if (git status --porcelain) {
        git commit -q -m "chore: publish skills $version from standards"
        Assert-Ok "git commit"
    }
    if ($exists) {
        git push -q origin main
        Assert-Ok "git push"
    } else {
        gh repo create "$Owner/skills" --public --source=. --push --description "Skills para agentes de IA de $Owner/standards"
        Assert-Ok "gh repo create"
    }
} finally {
    Pop-Location
}

gh repo edit "$Owner/skills" --description "Skills para agentes de IA de $Owner/standards: repo-improve, repo-setup, code-review, web-improve, motion-create, docs-review y tool-radar. Funcionan en Claude Code, Antigravity, Gemini CLI, Cursor y OpenCode." --enable-wiki=false --enable-projects=false --add-topic agent-skills --add-topic claude-skills --add-topic claude-plugin --add-topic antigravity-skills --add-topic gemini-cli --add-topic cursor-skills --add-topic opencode
Assert-Ok "gh repo edit"

$zips = @(Get-ChildItem (Join-Path $out "release") -Filter "*.zip" | ForEach-Object { $_.FullName })
gh release view "v$version" --repo "$Owner/skills" *> $null
if ($LASTEXITCODE -eq 0) {
    gh release upload "v$version" $zips --repo "$Owner/skills" --clobber
} else {
    gh release create "v$version" $zips --repo "$Owner/skills" --title "v$version" --notes "Skills generated from $Owner/standards $version."
}
Assert-Ok "gh release"
Write-Host "published $Owner/skills v$version"
