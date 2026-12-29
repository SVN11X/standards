# Releases the standard in one step: selftest, commit, version tag from base/base.yml, major tag, push,
# then publishes the skills and the templates.
# Usage: .\scripts\release.ps1 [-Message "feat: short description"] [-Force] [-KeepMajor]
# -KeepMajor publishes without any force push, so an agent can run it. The major tag then stays where it was.
param([string]$Message = "", [switch]$Force, [switch]$KeepMajor)

function Assert-Ok([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE." }
}

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $python = $null
    foreach ($candidate in @("py", "python")) {
        if (Get-Command $candidate -ErrorAction SilentlyContinue) {
            & $candidate -c "import yaml" *> $null
            if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
        }
    }
    if (-not $python) { throw "Python with PyYAML not found. Run: python -m pip install pyyaml" }

    $version = (& $python -c "import yaml; print(yaml.safe_load(open('base/base.yml', encoding='utf-8'))['version'])").Trim()
    Assert-Ok "Reading the version"
    $tag = "v$version"
    $major = "v" + $version.Split(".")[0]

    & $python scripts\standard.py selftest
    Assert-Ok "Selftest"

    git add -A
    if (git status --porcelain) {
        if (-not $Message) { $Message = "chore: release $tag" }
        git commit -q -m $Message
        Assert-Ok "git commit"
    }
    git push -q
    Assert-Ok "git push"

    $head = (git rev-parse HEAD).Trim()
    $existing = git rev-parse -q --verify "refs/tags/$tag"
    if ($existing) {
        $tagged = (git rev-parse "$tag^{commit}").Trim()
        if ($tagged -ne $head) {
            if (-not $Force) {
                throw "Tag $tag already points to $tagged, not to HEAD $head. Raise the version in base/base.yml, or run again with -Force to move the tag."
            }
            git tag -f $tag | Out-Null
        }
    } else {
        git tag $tag
    }
    if ($Force) { git push -q -f origin $tag } else { git push -q origin $tag }
    Assert-Ok "Pushing the tag $tag"
    if ($KeepMajor) {
        Write-Host "$major was not moved. Repositories that pin @$major keep the standard they had."
    } else {
        git tag -f $major | Out-Null
        git push -q -f origin $major
        Assert-Ok "Moving the tag $major"
    }

    $slug = ((git remote get-url origin) -replace '^.*github\.com[:/]', '' -replace '\.git$', '').Trim()
    gh repo edit $slug --description "Reglas para que todos mis proyectos tengan el mismo orden, y un programa que revisa si se cumplen." --enable-wiki=false --enable-projects=false --add-topic repository-standard --add-topic agents-md --add-topic github-templates --add-topic ai-agents
    Assert-Ok "gh repo edit"
    $notes = Join-Path ([System.IO.Path]::GetTempPath()) ("notes-" + [guid]::NewGuid().ToString() + ".md")
    & $python scripts\standard.py notes . $version --output $notes
    Assert-Ok "Release notes"
    gh release view $tag --repo $slug *> $null
    if ($LASTEXITCODE -ne 0) {
        gh release create $tag --repo $slug --title $tag --notes-file $notes --verify-tag
        Assert-Ok "gh release create"
    }

    & (Join-Path $PSScriptRoot "publish-skills.ps1")
    & (Join-Path $PSScriptRoot "publish-templates.ps1")
    # The owner's Claude Code keeps the plugin of the last release it fetched. Refresh it, so the hooks every new
    # session loads match what was just published. A failure only warns, because the release itself is done.
    if (Get-Command claude -ErrorAction SilentlyContinue) {
        $market = ($slug -split "/")[0].ToLower()
        claude plugin marketplace update $market
        if ($LASTEXITCODE -eq 0) {
            claude plugin update "standards@$market" --scope user
            if ($LASTEXITCODE -ne 0) { claude plugin install "standards@$market" --scope user }
            $userResult = $LASTEXITCODE
            # A repository that installed the plugin for itself keeps its own version, so it is refreshed too.
            $installed = Join-Path $env:USERPROFILE ".claude\plugins\installed_plugins.json"
            if (Test-Path $installed) {
                $entries = (Get-Content -Raw -Encoding UTF8 $installed | ConvertFrom-Json).plugins."standards@$market"
                foreach ($entry in @($entries | Where-Object { $_.scope -eq "project" -and $_.projectPath -and (Test-Path $_.projectPath) })) {
                    Push-Location $entry.projectPath
                    try { claude plugin update "standards@$market" --scope project } finally { Pop-Location }
                    if ($LASTEXITCODE -ne 0) { Write-Warning "The plugin was not updated in $($entry.projectPath)." }
                }
            }
            $global:LASTEXITCODE = $userResult
        }
        if ($LASTEXITCODE -ne 0) { Write-Warning "The standards plugin was not updated. Run: claude plugin update standards@$market --scope user" }
    }
    if (Get-Command agy -ErrorAction SilentlyContinue) {
        try {
            & (Join-Path $PSScriptRoot "install-antigravity.ps1")
        } catch {
            Write-Warning "The Antigravity plugin was not updated ($($_.Exception.Message)). Run: .\scripts\install-antigravity.ps1"
        }
    }
    # Every repository pins an exact version, so each one gets its pull request now. merge_when_green.py still asks for
    # the owner's setting and for green checks. A failure only warns, because the release itself is done.
    & $python scripts\sync_repos.py run --merge
    if ($LASTEXITCODE -ne 0) { Write-Warning "Some repositories were not updated. Run: python scripts\sync_repos.py run" }
    $global:LASTEXITCODE = 0
    Write-Host "released $tag"
} finally {
    Pop-Location
}
