$exe   = "C:\Program Files\MetaTrader\terminal64.exe"
$inidir= "C:\Users\yubar\AppData\Local\Temp\claude\C--Users-yubar-Documents-Codex-2026-06-20-files-mentioned-by-the-user-new\b5deec8a-cf6a-4829-90dd-2e8cd65a1eff\scratchpad\mt5"
$data  = "C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844"
$experts = "$data\MQL5\Experts"

# ea_basename | dukascopy symbol | period | extra TesterInputs (k=v;...)
$matrix = @(
  @{ea="EURUSD_MR_DipFade_EA";              sym="EURUSD";      tf="H1";  inp=""},
  @{ea="USDJPY_MR_DipFade_EA";              sym="USDJPY";      tf="H1";  inp=""},
  @{ea="USDCHF_MR_StretchFade_EA";          sym="USDCHF";      tf="H1";  inp=""},
  @{ea="EURUSD_FailedNR7_Short_EA";         sym="EURUSD";      tf="H1";  inp=""},
  @{ea="XAUUSD_H1D1_Inside_Breakout_EA";    sym="XAUUSD";      tf="H1";  inp=""},
  @{ea="BTC_H1_D1_Stacked_Portfolio_EA";    sym="BTCUSD";      tf="H1";  inp=""},
  @{ea="JPY_ThreePair_LongShort_Portfolio_EA"; sym="AUDJPY";   tf="H1";  inp="AUDJPY_Symbol=AUDJPY;GBPJPY_Symbol=GBPJPY;USDJPY_Symbol=USDJPY"},
  @{ea="US500_H1D1_PDL_Sweep_EA";           sym="USA500.IDX";  tf="H1";  inp=""},
  @{ea="USTEC_H1D1_EMA20_Reclaim_EA";       sym="USATECH.IDX"; tf="H1";  inp=""},
  @{ea="Indices_ORB_Session_Breakout_EA";   sym="USA500.IDX";  tf="M15"; inp=""}
)

$results = @()
foreach ($m in $matrix) {
  $ex5 = "$experts\$($m.ea).ex5"
  if (-not (Test-Path $ex5)) { $results += "SKIP (no ex5): $($m.ea)"; continue }
  $report = "mt5_$($m.ea)"
  $ini = "$inidir\$($m.ea).ini"
  $lines = @(
    "[Tester]",
    "Expert=$($m.ea).ex5",
    "Symbol=$($m.sym)",
    "Period=$($m.tf)",
    "Model=1",
    "Optimization=0",
    "FromDate=2018.01.01",
    "ToDate=2026.06.19",
    "ForwardMode=0",
    "Deposit=20000",
    "Currency=USD",
    "Leverage=30",
    "ExecutionMode=0",
    "ReplaceReport=1",
    "ShutdownTerminal=1",
    "Report=$report"
  )
  if ($m.inp -ne "") {
    $lines += "[TesterInputs]"
    foreach ($kv in $m.inp.Split(";")) { $lines += $kv }
  }
  [System.IO.File]::WriteAllText($ini, ($lines -join "`r`n"), [System.Text.Encoding]::ASCII)

  $start = Get-Date
  $p = Start-Process -FilePath $exe -ArgumentList "/config:`"$ini`"" -PassThru
  $ok = $p.WaitForExit(420000)
  $secs = [math]::Round(((Get-Date)-$start).TotalSeconds)
  if (-not $ok) { $p.Kill(); $results += "TIMEOUT $($m.ea) (${secs}s)"; continue }
  $htm = "$data\$report.htm"
  if (Test-Path $htm) {
    $kb = [math]::Round((Get-Item $htm).Length/1KB)
    $results += "OK   $($m.ea) on $($m.sym) -> ${report}.htm (${kb}KB, ${secs}s, exit=$($p.ExitCode))"
  } else {
    $results += "NOREPORT $($m.ea) (exit=$($p.ExitCode), ${secs}s)"
  }
}
"================ RUN SUMMARY ================"
$results | ForEach-Object { $_ }