[CmdletBinding()]
param()

$ErrorActionPreference = "Continue"
$env:ELAN_HOME = Join-Path $env:USERPROFILE ".elan"
$workspaceDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$projectDir = (Resolve-Path (Join-Path $workspaceDir "lean_review")).Path
$expectedToolchain = "leanprover/lean4:v4.32.2"
$mathlibOlean = Join-Path $projectDir ".lake\packages\mathlib\.lake\build\lib\lean\Mathlib.olean"

function Invoke-RequiredCommand {
    param(
        [Parameter(Mandatory = $true)][string]$Label,
        [Parameter(Mandatory = $true)][scriptblock]$Command
    )

    Write-Host "== $Label =="
    $temporaryOutput = [System.IO.Path]::GetTempFileName()
    try {
        & $Command *> $temporaryOutput
        $exitCode = $LASTEXITCODE
        $output = Get-Content -LiteralPath $temporaryOutput -Raw
    }
    finally {
        Remove-Item -LiteralPath $temporaryOutput -Force -ErrorAction SilentlyContinue
    }
    if ($output) {
        Write-Host $output.TrimEnd()
    }
    if ($exitCode -ne 0) {
        Write-Error "$Label failed with exit code $exitCode"
        exit $exitCode
    }
    return $output
}

$declaredToolchain = (Get-Content -LiteralPath (Join-Path $projectDir "lean-toolchain") -Raw).Trim()
if ($declaredToolchain -ne $expectedToolchain) {
    Write-Error "lean-toolchain declares '$declaredToolchain'; expected '$expectedToolchain'"
    exit 1
}

$registered = Invoke-RequiredCommand "elan toolchain list" { elan toolchain list }
if ($registered -notmatch "(?m)^leanprover/lean4:v4\.32\.2(?:\s|$)") {
    Write-Error "elan has not registered $expectedToolchain"
    exit 1
}

Push-Location $projectDir
try {
    $leanVersion = Invoke-RequiredCommand "lake env lean --version" { lake env lean --version }
    if ($leanVersion -notmatch "Lean \(version 4\.32\.2,") {
        Write-Error "Lake selected a toolchain other than Lean 4.32.2"
        exit 1
    }

    if (-not (Test-Path -LiteralPath $mathlibOlean -PathType Leaf)) {
        Write-Error "Mathlib cache is missing: $mathlibOlean"
        exit 1
    }

    Invoke-RequiredCommand "lake build" { lake build } | Out-Null

    Invoke-RequiredCommand "minimal real Lean theorem" {
        lake env lean LeanReview\Basic.lean
    } | Out-Null

    $previousRequirement = $env:REQUIRE_REAL_LEAN_INTEGRATION
    $env:REQUIRE_REAL_LEAN_INTEGRATION = "1"
    try {
        Push-Location $workspaceDir
        try {
            Invoke-RequiredCommand "real Lean integration test" {
                python -m pytest tests/integration/test_formalization_regressions.py::test_real_lean_integration_compiles_actual_rational_identity
            } | Out-Null
        }
        finally {
            Pop-Location
        }
    }
    finally {
        $env:REQUIRE_REAL_LEAN_INTEGRATION = $previousRequirement
    }
}
finally {
    Pop-Location
}

Write-Host "Lean environment check passed."
