#!/usr/bin/env pwsh
Param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Args
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")

if (-not (Get-Command poetry -ErrorAction SilentlyContinue)) {
    Write-Error "[dev-up] poetry is required but not found in PATH."
    exit 1
}

poetry run python (Join-Path $ProjectRoot "scripts/dev_up.py") @Args
