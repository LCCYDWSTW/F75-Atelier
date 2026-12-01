$ErrorActionPreference = 'Continue'
$out = '<repo>\evidence\r2-soak.json'
$samples = @()
$pid0 = (Get-Process F75.Tray -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Id)
if (-not $pid0) { Write-Output 'no tray process'; exit 1 }
$t0 = Get-Date
$prevCpu = (Get-Process -Id $pid0).TotalProcessorTime.TotalMilliseconds
for ($i = 0; $i -lt 31; $i++) {
  Start-Sleep -Seconds 60
  $p = Get-Process -Id $pid0 -ErrorAction SilentlyContinue
  if (-not $p) { Write-Output 'process exited'; break }
  $cpu = $p.TotalProcessorTime.TotalMilliseconds
  $samples += [pscustomobject]@{
    minute = $i + 1
    workingSetMB = [math]::Round($p.WorkingSet64/1MB, 1)
    privateMB = [math]::Round($p.PrivateMemorySize64/1MB, 1)
    handles = $p.HandleCount
    threads = $p.Threads.Count
    cpuPct = [math]::Round((($cpu - $prevCpu) / 60000) * 100 / [Environment]::ProcessorCount, 3)
  }
  $prevCpu = $cpu
  $samples | ConvertTo-Json -Depth 4 | Out-File -LiteralPath $out -Encoding utf8
  Write-Output ("第 {0} 分钟: WS {1} MB, 私有 {2} MB, 句柄 {3}, 线程 {4}, CPU {5}%" -f $samples[-1].minute, $samples[-1].workingSetMB, $samples[-1].privateMB, $samples[-1].handles, $samples[-1].threads, $samples[-1].cpuPct)
}
$samples | ConvertTo-Json -Depth 4 | Out-File -LiteralPath $out -Encoding utf8
Write-Output ('saved ' + $out + ' (' + $samples.Count + ' 采样)')