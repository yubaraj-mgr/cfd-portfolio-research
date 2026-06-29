$exe   = "C:\Program Files\MetaTrader\terminal64.exe"
$inidir= "C:\Users\yubar\AppData\Local\Temp\claude\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\mt5"
$data  = "C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844"
$experts = "$data\MQL5\Experts"
New-Item -ItemType Directory -Force -Path $inidir | Out-Null

# rebuilt-this-session EAs to reconcile vs Python. Dukascopy symbols (current tester login).
$matrix = @(
  @{ea="EURUSD_MR_DipFade_Long_EA";        sym="EURUSD";      tf="H1"},
  @{ea="USDCHF_MR_StretchFade_Short_EA";   sym="USDCHF";      tf="H1"},
  @{ea="USTEC_Reclaim_NR7_EA";             sym="USATECH.IDX"; tf="H1"},
  @{ea="WTI_Donchian55_Short_EA";          sym="LIGHT.CMD";   tf="H1"}
)

$results = @()
foreach ($m in $matrix) {
  $ex5 = "$experts\$($m.ea).ex5"
  if (-not (Test-Path $ex5)) { $results += "SKIP (no ex5): $($m.ea)"; Write-Host $results[-1]; continue }
  $report = "mt5_$($m.ea)"
  $ini = "$inidir\$($m.ea).ini"
  $lines = @(
    "[Tester]","Expert=$($m.ea).ex5","Symbol=$($m.sym)","Period=$($m.tf)",
    "Model=1","Optimization=0","FromDate=2018.01.01","ToDate=2026.06.19",
    "ForwardMode=0","Deposit=20000","Currency=USD","Leverage=30",
    "ExecutionMode=0","ReplaceReport=1","ShutdownTerminal=1","Report=$report"
  )
  [System.IO.File]::WriteAllText($ini, ($lines -join "`r`n"), [System.Text.Encoding]::ASCII)
  $htm = "$data\$report.htm"

  Write-Host "RUN $($m.ea) on $($m.sym) ..."
  $start = Get-Date
  $p = Start-Process -FilePath $exe -ArgumentList "/config:`"$ini`"" -PassThru
  $ok = $p.WaitForExit(600000)
  $secs = [math]::Round(((Get-Date)-$start).TotalSeconds)
  if (-not $ok) { try { $p.Kill() } catch {}; $results += "TIMEOUT $($m.ea) (${secs}s)"; Write-Host $results[-1]; continue }
  # a FRESH report = .htm whose modtime is after this run started
  if ((Test-Path $htm) -and ((Get-Item $htm).LastWriteTime -gt $start)) {
    $kb = [math]::Round((Get-Item $htm).Length/1KB)
    $results += "OK   $($m.ea) on $($m.sym) -> ${report}.htm (${kb}KB, ${secs}s)"
  } else {
    $results += "NOREPORT $($m.ea) on $($m.sym) (exit=$($p.ExitCode), ${secs}s) -- symbol/data may be missing on this login"
  }
  Write-Host $results[-1]
}
Write-Host "`n==== RUN SUMMARY ===="
$results | ForEach-Object { Write-Host $_ }
Write-Host "DONE_RUN_REBUILT"
