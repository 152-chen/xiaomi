param(
    [string]$ProjectRoot = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\\..")).Path
}
else {
    $ProjectRoot = (Resolve-Path $ProjectRoot).Path
}

$integrationCandidates = Get-ChildItem -Path $ProjectRoot -Directory |
  Where-Object { $_.Name -like "05_*" }

$integrationDir = $integrationCandidates |
  Where-Object { Test-Path (Join-Path $_.FullName "README.md") } |
  Select-Object -First 1

if (-not $integrationDir) {
  $integrationDir = $integrationCandidates | Select-Object -First 1
}

if (-not $integrationDir) {
    $integrationDir = New-Item -ItemType Directory -Path (Join-Path $ProjectRoot "05_integration") -Force
}

$runtimeRoot = Join-Path $integrationDir.FullName "xiaomi_runtime"
$subDirs = @("checklists", "logs", "snapshots", "templates")

foreach ($dir in $subDirs) {
    $fullPath = Join-Path $runtimeRoot $dir
    if (-not (Test-Path $fullPath)) {
        New-Item -ItemType Directory -Path $fullPath -Force | Out-Null
    }
}

function Write-FileIfMissing {
    param(
        [string]$Path,
        [string]$Content
    )

    if (-not (Test-Path $Path)) {
        Set-Content -Path $Path -Value $Content -Encoding UTF8
    }
}

$deviceSpecTemplate = @'
{
  "urn": "urn:miot-spec-v2:device:energy-gateway:0000A0XX:vendor:1",
  "services": [
    {
      "siid": 2,
      "description": "energy_state",
      "properties": [
        {"piid": 1, "name": "soc", "type": "float", "access": ["read", "notify"]},
        {"piid": 2, "name": "power_w", "type": "int", "access": ["read", "notify"]},
        {"piid": 3, "name": "mode", "type": "string", "access": ["read", "write", "notify"]}
      ],
      "actions": [
        {"aiid": 1, "name": "set_mode", "in": [{"piid": 3}], "out": []}
      ],
      "events": [
        {"eiid": 1, "name": "fault", "arguments": [{"piid": 2}]}
      ]
    }
  ]
}
'@

$bridgeContractTemplate = @'
{
  "contract_version": "1.0.0",
  "source": "algorithm_service",
  "target": "miot_spec",
  "input": {
    "telemetry": ["soc", "power_w", "load_kw", "pv_kw", "price"],
    "constraints": ["soc_min", "soc_target", "ev_deadline"]
  },
  "output": {
    "properties_write": ["mode"],
    "actions_call": ["set_mode"],
    "decision_meta": ["reason", "cost_estimation", "fallback_used"]
  },
  "fallback": {
    "offline_mode": "safe_mode",
    "recovery_policy": "state_sync_then_resume"
  }
}
'@

$checklistTemplate = @'
[ ] Xiaomi IoT developer account is available
[ ] Enterprise group is created and members are set
[ ] Product type and access mode are selected (Wi-Fi/BLE/BLE Mesh/Linux OT)
[ ] Product Spec (properties/events/actions) is frozen
[ ] HyperOS entry path is defined (cards/scenes/voice)
[ ] openVela firmware baseline branch/tag is fixed
[ ] Node.js is pinned to 14.21.3 and npm is available
[ ] npm registry and dependency policy are confirmed (npm only, no cnpm)
[ ] Device online/offline log query path is tested
[ ] Data dashboard permissions are granted
[ ] Offline fallback behavior is verified
'@

Write-FileIfMissing -Path (Join-Path $runtimeRoot "templates/device_spec_min.json") -Content $deviceSpecTemplate
Write-FileIfMissing -Path (Join-Path $runtimeRoot "templates/algorithm_bridge_contract.json") -Content $bridgeContractTemplate
Write-FileIfMissing -Path (Join-Path $runtimeRoot "checklists/runtime_bootstrap_checklist.txt") -Content $checklistTemplate

$openvelaRoot = Join-Path $ProjectRoot "external_repos/xiaomi_openvela"
$status = [ordered]@{
    timestamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssK")
    project_root = $ProjectRoot
    integration_root = $integrationDir.FullName
    runtime_root = $runtimeRoot
    openvela = [ordered]@{
        manifests = Test-Path (Join-Path $openvelaRoot "manifests")
        nuttx = Test-Path (Join-Path $openvelaRoot "nuttx")
        apps = Test-Path (Join-Path $openvelaRoot "apps")
        frameworks = Test-Path (Join-Path $openvelaRoot "frameworks")
        packages = Test-Path (Join-Path $openvelaRoot "packages")
        docs = Test-Path (Join-Path $openvelaRoot "docs")
    }
    artifacts = [ordered]@{
        device_spec_template = (Join-Path $runtimeRoot "templates/device_spec_min.json")
        algorithm_bridge_contract = (Join-Path $runtimeRoot "templates/algorithm_bridge_contract.json")
        runtime_checklist = (Join-Path $runtimeRoot "checklists/runtime_bootstrap_checklist.txt")
    }
}

$statusPath = Join-Path $runtimeRoot "runtime_env_status.json"
$status | ConvertTo-Json -Depth 8 | Set-Content -Path $statusPath -Encoding UTF8

Write-Output "[OK] Xiaomi runtime environment initialized"
Write-Output "[OK] Status file: $statusPath"