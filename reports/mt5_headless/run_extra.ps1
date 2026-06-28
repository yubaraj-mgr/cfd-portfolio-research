$exe   = "C:\Program Files\MetaTrader\terminal64.exe"
$inidir= "C:\Users\yubar\AppData\Local\Temp\claude\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\mt5"
$data  = "C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844"
$experts = "$data\MQL5\Experts"

# ea | symbol | tf | report basename | extra inputs
$matrix = @(
  @{ea="Indices_ORB_Session_Breakout_EA";       sym="USATECH.IDX"; tf="M15"; rep="mt5_Indices_ORB_USTEC"; inp=""},
  @{ea="AUDJPY_H1D1_LongShort_Combined_EA";      sym="AUDJPY";      tf="H1";  rep="mt5_AUDJPY_Combined";   inp=""},
  @{ea="GBPJPY_H1H4_LongShort_Combined_EA";      sym="GBPJPY";      tf="H1";  rep="mt5_GBPJPY_Combined";   inp=""},
  @{ea="USDJPY_H1D1_LongShort_Combined_EA";      sym="USDJPY";      tf="H1";  rep="mt5_USDJPY_Combined";   inp=""}
)

$results = @()
foreach ($m in $matrix) {
  $ex5 = "$experts\$($m.ea).ex5"
  if (-not (Test-Path $ex5)) { $results += "SKIP (no ex5): $($m.ea)"; continue }
  $ini = "$inidir\$($m.rep).ini"
  $lines = @(
    "[Tester]","Expert=$($m.ea).ex5","Symbol=$($m.sym)","Period=$($m.tf)","Model=1",
    "Optimization=0","FromDate=2018.01.01","ToDate=2026.06.19","ForwardMode=0",
    "Deposit=20000","Currency=USD","Leverage=30","ExecutionMode=0",
    "ReplaceReport=1","ShutdownTerminal=1","Report=$($m.rep)"
  )
  if ($m.inp -ne "") { $lines += "[TesterInputs]"; foreach ($kv in $m.inp.Split(";")) { $lines += $kv } }
  [System.IO.File]::WriteAllText($ini, ($lines -join "`r`n"), [System.Text.Encoding]::ASCII)

  $start = Get-Date
  $p = Start-Process -FilePath $exe -ArgumentList "/config:`"$ini`"" -PassThru
  $ok = $p.WaitForExit(420000)
  $secs = [math]::Round(((Get-Date)-$start).TotalSeconds)
  if (-not $ok) { $p.Kill(); $results += "TIMEOUT $($m.rep) (${secs}s)"; continue }
  $htm = "$data\$($m.rep).htm"
  if (Test-Path $htm) {
    $kb = [math]::Round((Get-Item $htm).Length/1KB)
    $results += "OK   $($m.rep) on $($m.sym) (${kb}KB, ${secs}s, exit=$($p.ExitCode))"
  } else { $results += "NOREPORT $($m.rep) (exit=$($p.ExitCode), ${secs}s)" }
}
"================ EXTRA RUN SUMMARY ================"
$results | ForEach-Object { $_ }