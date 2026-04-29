param(
    [string]$TargetDir = "D:/新建文件夹/主从博弈的综合能源系统调度/external_repos/xiaomi_openvela",
    [switch]$UseGiteeFirst
)

$ErrorActionPreference = "Stop"

$gitCandidates = @(
    "C:/Program Files/Git/cmd/git.exe",
    "git"
)

$gitCmd = $null
foreach ($candidate in $gitCandidates) {
    try {
        if ($candidate -eq "git") {
            $null = Get-Command git -ErrorAction Stop
            $gitCmd = "git"
            break
        }
        elseif (Test-Path $candidate) {
            $gitCmd = $candidate
            break
        }
    }
    catch {
        continue
    }
}

if (-not $gitCmd) {
    throw "Git not found. Please install Git for Windows or add git to PATH."
}

$repos = @("manifests", "nuttx", "apps", "frameworks", "packages", "docs")

function Get-RepoUrl {
    param(
        [string]$Repo,
        [bool]$PreferGitee
    )

    if ($PreferGitee) {
        return @(
            "https://gitee.com/open-vela/$Repo.git",
            "https://github.com/open-vela/$Repo.git"
        )
    }

    return @(
        "https://github.com/open-vela/$Repo.git",
        "https://gitee.com/open-vela/$Repo.git"
    )
}

if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir | Out-Null
}

Write-Output "[INFO] TargetDir: $TargetDir"
Write-Output "[INFO] GitCmd: $gitCmd"

foreach ($repo in $repos) {
    $dest = Join-Path $TargetDir $repo
    $urls = Get-RepoUrl -Repo $repo -PreferGitee:$UseGiteeFirst.IsPresent

    Write-Output "\n[REPO] $repo"

    if (Test-Path (Join-Path $dest ".git")) {
        Push-Location $dest
        try {
            $remotes = & $gitCmd remote
            if (-not $remotes) {
                & $gitCmd remote add origin $urls[0]
            }

            & $gitCmd fetch --all --tags --prune

            $branchesToTry = @("trunk", "main", "dev")
            $updated = $false
            foreach ($branch in $branchesToTry) {
                & $gitCmd show-ref --verify --quiet "refs/remotes/origin/$branch"
                if ($LASTEXITCODE -eq 0) {
                    & $gitCmd checkout $branch 2>$null | Out-Null
                    & $gitCmd pull --ff-only origin $branch
                    if ($LASTEXITCODE -eq 0) {
                        Write-Output "[OK] Updated: $repo ($branch)"
                        $updated = $true
                        break
                    }
                }
            }

            if (-not $updated) {
                Write-Output "[WARN] $repo fetched, but no fast-forward update branch found."
            }
        }
        finally {
            Pop-Location
        }

        continue
    }

    if (Test-Path $dest) {
        Write-Output "[WARN] Skip non-git directory: $dest"
        Write-Output "[WARN] Manual action required to avoid destructive operations."
        continue
    }

    $cloned = $false
    foreach ($url in $urls) {
        & $gitCmd clone --depth 1 $url $dest
        if ($LASTEXITCODE -eq 0) {
            Write-Output "[OK] Cloned from: $url"
            $cloned = $true
            break
        }
        else {
            Write-Output "[RETRY] Clone failed from: $url"
        }
    }

    if (-not $cloned) {
        Write-Output "[FAIL] Unable to clone $repo from all remotes."
    }
}

Write-Output "\nDONE"
