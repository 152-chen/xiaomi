param(
    [string]$WorkspaceRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\\..")).Path,
    [string]$SdkDir = "",
    [switch]$WriteStatus
)

$ErrorActionPreference = "Stop"

$nodeCmdInfo = Get-Command "node.exe" -ErrorAction SilentlyContinue
if (-not $nodeCmdInfo) {
    $nodeCmdInfo = Get-Command "node" -ErrorAction SilentlyContinue
}

$npmCmdInfo = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if (-not $npmCmdInfo) {
    $npmCmdInfo = Get-Command "npm" -ErrorAction SilentlyContinue
}

$nvmCmdInfo = Get-Command "nvm.exe" -ErrorAction SilentlyContinue
if (-not $nvmCmdInfo) {
    $nvmCmdInfo = Get-Command "nvm" -ErrorAction SilentlyContinue
}

function Get-CommandVersionDetailed {
    param(
        [string]$Name,
        [string[]]$ArgumentList,
        [int]$TimeoutSeconds = 15
    )

    $stdoutFile = [System.IO.Path]::GetTempFileName()
    $stderrFile = [System.IO.Path]::GetTempFileName()

    $result = [ordered]@{
        value = $null
        stdout = $null
        stderr = $null
        exitCode = $null
        timedOut = $false
    }

    try {
        # Use Start-Process directly on the target executable/script (avoid cmd.exe wrapper)
        if ($ArgumentList -and $ArgumentList.Count -gt 0) {
            $process = Start-Process -FilePath $Name -ArgumentList $ArgumentList -RedirectStandardOutput $stdoutFile -RedirectStandardError $stderrFile -PassThru
        }
        else {
            $process = Start-Process -FilePath $Name -RedirectStandardOutput $stdoutFile -RedirectStandardError $stderrFile -PassThru
        }

        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
            try { $process.Kill() } catch {}
            $result.timedOut = $true
        }

        $result.exitCode = $process.ExitCode

        $out = Get-Content -Path $stdoutFile -Raw -ErrorAction SilentlyContinue
        $err = Get-Content -Path $stderrFile -Raw -ErrorAction SilentlyContinue

        $result.stdout = $out
        $result.stderr = $err

        # record the effective command line for debugging
        if ($ArgumentList -and $ArgumentList.Count -gt 0) { $result.cmdLine = "$Name " + ($ArgumentList -join ' ') } else { $result.cmdLine = $Name }

        if (-not [string]::IsNullOrWhiteSpace($out)) {
            $firstLine = $out -split "`r?`n" | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -First 1
            if ($firstLine) { $result.value = $firstLine.Trim() }
        }

        return $result
    }
    catch {
        $result.stderr = $_.Exception.Message
        return $result
    }
    finally {
        Remove-Item -Path $stdoutFile -Force -ErrorAction SilentlyContinue
        Remove-Item -Path $stderrFile -Force -ErrorAction SilentlyContinue
    }
}

function Resolve-SdkDir {
    param(
        [string]$Workspace,
        [string]$InputDir
    )

    if (-not [string]::IsNullOrWhiteSpace($InputDir)) {
        if (Test-Path $InputDir) {
            return (Resolve-Path $InputDir).Path
        }

        return $null
    }

    $candidate = Join-Path $Workspace "miot-plugin-sdk"
    if (Test-Path $candidate) {
        return (Resolve-Path $candidate).Path
    }

    $candidate = Join-Path $Workspace "03_外部依赖/miot-plugin-sdk"
    if (Test-Path $candidate) {
        return (Resolve-Path $candidate).Path
    }

    return $null
}

$workspaceResolved = (Resolve-Path $WorkspaceRoot).Path
$integrationCandidates = Get-ChildItem -Path $workspaceResolved -Directory |
    Where-Object { $_.Name -like "05_*" }

$integrationDir = $integrationCandidates |
    Where-Object { Test-Path (Join-Path $_.FullName "README.md") } |
    Select-Object -First 1

if (-not $integrationDir) {
    $integrationDir = $integrationCandidates | Select-Object -First 1
}

if (-not $integrationDir) {
    $integrationDir = New-Item -ItemType Directory -Path (Join-Path $workspaceResolved "05_integration") -Force
}

$runtimeRoot = Join-Path $integrationDir.FullName "xiaomi_runtime"
$logDir = Join-Path $runtimeRoot "logs"
if (-not (Test-Path $logDir)) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}

$nodeVersion = $null
$nodeCmdDebug = $null
if ($nodeCmdInfo) {
    $nodeExecutable = if ([string]::IsNullOrWhiteSpace($nodeCmdInfo.Source)) { $nodeCmdInfo.Name } else { $nodeCmdInfo.Source }
    $nodeCmdDebug = Get-CommandVersionDetailed -Name $nodeExecutable -ArgumentList @("-v")
    $nodeVersion = if ($nodeCmdDebug) { $nodeCmdDebug.value } else { $null }
}

$npmVersion = $null
$npmRegistry = $null
$npmCmdDebug = $null
$npmRegistryDebug = $null
if ($npmCmdInfo) {
    $npmExecutable = if ([string]::IsNullOrWhiteSpace($npmCmdInfo.Source)) { $npmCmdInfo.Name } else { $npmCmdInfo.Source }
    $npmCmdDebug = Get-CommandVersionDetailed -Name $npmExecutable -ArgumentList @("-v")
    $npmVersion = if ($npmCmdDebug) { $npmCmdDebug.value } else { $null }
    $npmRegistryDebug = Get-CommandVersionDetailed -Name $npmExecutable -ArgumentList @("config", "get", "registry")
    $npmRegistry = if ($npmRegistryDebug) { $npmRegistryDebug.value } else { $null }
}

$nvmVersion = $null
$nvmCmdDebug = $null
if ($nvmCmdInfo) {
    $nvmExecutable = if ([string]::IsNullOrWhiteSpace($nvmCmdInfo.Source)) { $nvmCmdInfo.Name } else { $nvmCmdInfo.Source }
    $nvmCmdDebug = Get-CommandVersionDetailed -Name $nvmExecutable -ArgumentList @("version")
    $nvmVersion = if ($nvmCmdDebug) { $nvmCmdDebug.value } else { $null }
}

$recommendedNode = "v14.21.3"
$nodeMajorOk = $false
if ($nodeVersion) {
    $nodeMajorOk = $nodeVersion.StartsWith("v14.")
}

$nvmHome = $env:NVM_HOME
$nvmPathHasCjk = $false
if (-not [string]::IsNullOrWhiteSpace($nvmHome)) {
    $nvmPathHasCjk = [bool]($nvmHome -match "[^\u0000-\u007F]")
}

$sdkDirResolved = Resolve-SdkDir -Workspace $workspaceResolved -InputDir $SdkDir
$sdkPackageJson = $null
$sdkNodeModules = $false
if ($sdkDirResolved) {
    $sdkPackageJson = Join-Path $sdkDirResolved "package.json"
    $sdkNodeModules = Test-Path (Join-Path $sdkDirResolved "node_modules")
}

$status = [ordered]@{
    checked_at = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    workspace_root = $workspaceResolved
    integration_root = $integrationDir.FullName
    sdk_dir = $sdkDirResolved
    node_version = $nodeVersion
    node_command_stdout = $($nodeCmdDebug.stdout)
    node_command_stderr = $($nodeCmdDebug.stderr)
    node_command_exit_code = $($nodeCmdDebug.exitCode)
    node_command_timed_out = $($nodeCmdDebug.timedOut)
    node_command_cmdline = $($nodeCmdDebug.cmdLine)

    npm_version = $npmVersion
    npm_command_stdout = $($npmCmdDebug.stdout)
    npm_command_stderr = $($npmCmdDebug.stderr)
    npm_command_exit_code = $($npmCmdDebug.exitCode)
    npm_command_timed_out = $($npmCmdDebug.timedOut)
    npm_command_cmdline = $($npmCmdDebug.cmdLine)
    npm_registry = $npmRegistry
    npm_registry_stdout = $($npmRegistryDebug.stdout)
    npm_registry_stderr = $($npmRegistryDebug.stderr)

    nvm_version = $nvmVersion
    nvm_command_stdout = $($nvmCmdDebug.stdout)
    nvm_command_stderr = $($nvmCmdDebug.stderr)
    nvm_command_exit_code = $($nvmCmdDebug.exitCode)
    nvm_command_timed_out = $($nvmCmdDebug.timedOut)
    nvm_command_cmdline = $($nvmCmdDebug.cmdLine)
    expected_node_version = $recommendedNode
    node_major_ok = $nodeMajorOk
    nvm_home = $nvmHome
    nvm_home_has_non_ascii = $nvmPathHasCjk
    sdk_package_json_exists = $(if ($sdkPackageJson) { Test-Path $sdkPackageJson } else { $false })
    sdk_node_modules_exists = $sdkNodeModules
    can_run_plugin_sdk = ($nodeMajorOk -and $sdkDirResolved -and (Test-Path $sdkPackageJson))
    notes = @(
        "Official guide recommends Node.js 14.21.3.",
        "Avoid installing nvm and Node.js in non-ASCII path.",
        "Do not use cnpm for miot-plugin-sdk dependencies.",
        "If install fails on OpenSSL, use NODE_OPTIONS=--openssl-legacy-provider with --legacy-peer-deps."
    )
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $logDir "miot_plugin_env_check_$timestamp.json"
$status | ConvertTo-Json -Depth 5 | Set-Content -Path $outFile -Encoding UTF8

if ($WriteStatus) {
    $statusFile = Join-Path $runtimeRoot "runtime_env_status.json"
    $status | ConvertTo-Json -Depth 5 | Set-Content -Path $statusFile -Encoding UTF8
}

Write-Host "=== Miot Plugin Env Check ==="
Write-Host "Workspace: $workspaceResolved"
Write-Host "Node: $nodeVersion"
Write-Host "Npm: $npmVersion"
Write-Host "Nvm: $nvmVersion"
Write-Host "SdkDir: $sdkDirResolved"
Write-Host "CanRunPluginSdk: $($status.can_run_plugin_sdk)"
Write-Host "Status file: $outFile"