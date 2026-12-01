$ErrorActionPreference='Continue'
$ev='<repo>\evidence'
$exe='<repo>\src\F75.Tray\bin\Release\net8.0-windows\F75.Tray.exe'
Get-Process F75.Tray,chrome -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq 'F75.Tray' } | Stop-Process -Force
Start-Sleep -Seconds 1
$p = Start-Process -FilePath $exe -PassThru
Start-Sleep -Seconds 6
$url = Get-Content "$env:TEMP\f75-tray-url.txt"
$port = ([uri]$url).Port; $tok = ([uri]$url).Query.Replace('?t=','')
$base = "http://127.0.0.1:$port"
Write-Output "port=$port"

function Sample($procId, $seconds, $label) {
  $p1 = Get-Process -Id $procId
  $c1 = $p1.TotalProcessorTime.TotalMilliseconds
  Start-Sleep -Seconds $seconds
  $p2 = Get-Process -Id $procId -ErrorAction SilentlyContinue
  if (-not $p2) { return [pscustomobject]@{label=$label; ws=0; priv=0; cpu=0; handles=0} }
  $c2 = $p2.TotalProcessorTime.TotalMilliseconds
  $cpu = (($c2-$c1)/1000.0)/$seconds*100/[Environment]::ProcessorCount
  return [pscustomobject]@{
    label=$label
    ws=[math]::Round($p2.WorkingSet64/1MB,1)
    priv=[math]::Round($p2.PrivateMemorySize64/1MB,1)
    cpu=[math]::Round($cpu,3)
    handles=$p2.HandleCount
  }
}

$rows = @()
$rows += Sample $p.Id 12 '1 空闲托盘（无浏览器、浮窗关闭）'

$chrome='C:\Program Files\Google\Chrome\Application\chrome.exe'
Start-Process $chrome -ArgumentList ('--new-window', $url)
Start-Sleep -Seconds 6
$rows += Sample $p.Id 12 '2 网页打开（3 秒轮询）'

Invoke-WebRequest -Uri ($base + '/api/light?t=' + $tok) -Method POST -ContentType 'application/json' -Body '{"kind":"mode","mode":"solid","color":"#62d3d9"}' -UseBasicParsing -TimeoutSec 5 | Out-Null
$rows += Sample $p.Id 12 '3 静态灯效（主机端，30 fps 空闲）'

Invoke-WebRequest -Uri ($base + '/api/light?t=' + $tok) -Method POST -ContentType 'application/json' -Body '{"kind":"mode","mode":"rainbow"}' -UseBasicParsing -TimeoutSec 5 | Out-Null
$rows += Sample $p.Id 12 '4 动态灯效（彩虹，30 fps 渲染）'

Invoke-WebRequest -Uri ($base + '/api/light?t=' + $tok) -Method POST -ContentType 'application/json' -Body '{"kind":"off"}' -UseBasicParsing -TimeoutSec 5 | Out-Null
$rows += Sample $p.Id 10 '5 停止预览后'

$rows | Format-Table -AutoSize | Out-String
$rows | ConvertTo-Json -Depth 4 | Out-File -LiteralPath "$ev\r3-perf.json" -Encoding utf8
Write-Output ('saved ' + $ev + '\r3-perf.json')