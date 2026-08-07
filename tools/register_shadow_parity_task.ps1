[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$TaskName = "TradingDeskSignalParityAlerter",

    [ValidateSet("Daily", "Minutes")]
    [string]$Cadence = "Daily",

    [string]$At = "21:45",

    [ValidateRange(5, 1440)]
    [int]$EveryMinutes = 60
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$runAt = [datetime]::MinValue
$validTime = [datetime]::TryParseExact(
    $At,
    "HH:mm",
    [Globalization.CultureInfo]::InvariantCulture,
    [Globalization.DateTimeStyles]::None,
    [ref]$runAt
)
if (-not $validTime) {
    throw "-At must use 24-hour HH:mm format (for example, 21:45)."
}

$runner = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "run_shadow_parity.bat"))
if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) {
    throw "Runner not found: $runner"
}

$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$userId = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$arguments = '/d /c ""{0}""' -f $runner

if ($Cadence -eq "Daily") {
    $scheduleDescription = "daily at $At"
}
else {
    $firstRun = (Get-Date).AddMinutes(1)
    $scheduleDescription = "every $EveryMinutes minute(s), starting $($firstRun.ToString('s'))"
}

$operation = "Register Scheduled Task ($scheduleDescription)"
if (-not $PSCmdlet.ShouldProcess($TaskName, $operation)) {
    Write-Host "Would register '$TaskName' for $scheduleDescription as '$userId' (interactive, limited)."
    return
}

$action = New-ScheduledTaskAction `
    -Execute $env:ComSpec `
    -Argument $arguments `
    -WorkingDirectory $repoRoot

if ($Cadence -eq "Daily") {
    $trigger = New-ScheduledTaskTrigger -Daily -At $runAt
}
else {
    $trigger = New-ScheduledTaskTrigger `
        -Once `
        -At $firstRun `
        -RepetitionInterval (New-TimeSpan -Minutes $EveryMinutes)
}

$principal = New-ScheduledTaskPrincipal `
    -UserId $userId `
    -LogonType Interactive `
    -RunLevel Limited

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15)

$task = New-ScheduledTask `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Read-only DEMO signal-vs-live parity alerter. It never starts or controls the trading engine."

Register-ScheduledTask -TaskName $TaskName -InputObject $task -Force | Out-Null
Write-Host "Registered '$TaskName' for $scheduleDescription as '$userId' (interactive, limited)."
