# R6 soak + wireless functional suite. Waits for RF online, then runs tests.
$ErrorActionPreference = 'Continue'
$ev = Join-Path (Split-Path $PSScriptRoot) 'evidence'
$url = Get-Content "$env:TEMP\f75-tray-url.txt"
$port = ([uri]$url).Port; $tok = ([uri]$url).Query.Replace('?t=','')
$base = "http://127.0.0.1:$port"
function St { ((Invoke-WebRequest -Uri "$base/api/ui/v1/state?t=$tok" -UseBasicParsing -TimeoutSec 6).Content | ConvertFrom-Json).state }
function Cmd($j) { $b=[Text.Encoding]::UTF8.GetBytes($j); try { (Invoke-WebRequest -Uri "$base/api/ui/v1/command?t=$tok" -Method POST -ContentType 'application/json' -Body $b -UseBasicParsing -TimeoutSec 10).Content } catch { 'ERR ' + $_.ErrorDetails.Message } }

# 1) 等待射频在线
$waited = 0
while ($waited -lt 1800) {
  $s = St
  if ($s.online) { break }
  Start-Sleep -Seconds 3; $waited += 3
}
$s = St
Write-Output ("online=" + $s.online + " link=" + $s.link + " waited=" + $waited + "s")
if (-not $s.online) { Write-Output 'RF never came online'; exit 1 }

# 2) 功能套件：80 色 / 渐变 / 随机 / 动态
$ids = @(0,12,18,24,30,36,42,48,54,60,66,72,78,1,7,13,19,25,31,37,43,49,55,61,67,73,79,85,2,8,14,20,26,32,38,44,50,56,62,68,74,80,86,3,9,15,21,27,33,39,45,51,57,63,69,81,87,4,10,16,22,28,34,40,46,52,58,64,70,82,88,5,11,17,35,53,59,77,83,89)
$func = @()
function Rec($name, $ok, $detail) { $script:func += [pscustomobject]@{ test=$name; ok=$ok; detail=$detail }; Write-Output ("  [$name] ok=$ok $detail") }

$pk = @{}
for ($i=0; $i -lt $ids.Count; $i++) {
  $r=[int](128+127*[math]::Sin($i*0.35)); $g=[int](128+127*[math]::Sin($i*0.35+2.1)); $b=[int](128+127*[math]::Sin($i*0.35+4.2))
  $pk["$($ids[$i])"] = ('#{0:x2}{1:x2}{2:x2}' -f [math]::Max(0,[math]::Min(255,$r)),[math]::Max(0,[math]::Min(255,$g)),[math]::Max(0,[math]::Min(255,$b)))
}
$resp = Cmd ('{"kind":"patch","patch":{"on":true,"effect":"solid","clearPerKey":true,"perKey":' + ($pk | ConvertTo-Json -Compress) + '}}')
Start-Sleep -Seconds 5
$d1 = ((Invoke-WebRequest -Uri "$base/api/diag?t=$tok" -UseBasicParsing).Content | ConvertFrom-Json)
Rec '80-distinct-colors' ($resp -like '*"ok":true*') ("frames=" + $d1.framesPushed + " pkts=" + $d1.state.wirelessPackets + " lastMs=" + $d1.state.lastWirelessMs)

# 渐变：按物理列从左到右
$grad = @{}
foreach ($k in $ids) { $t = [math]::Min(1.0, [math]::Floor($k/6)/15.0)
  $grad["$k"] = ('#{0:x2}{1:x2}{2:x2}' -f [int](255*(1-$t)), 0, [int](255*$t)) }
$resp = Cmd ('{"kind":"patch","patch":{"on":true,"effect":"solid","clearPerKey":true,"perKey":' + ($grad | ConvertTo-Json -Compress) + '}}')
Start-Sleep -Seconds 4
Rec 'gradient' ($resp -like '*"ok":true*') ''

# 随机配色
$rnd = @{}; Get-Random -SetSeed 42 | Out-Null
foreach ($k in $ids) { $rnd["$k"] = ('#{0:x2}{1:x2}{2:x2}' -f (Get-Random -Min 0 -Max 255),(Get-Random -Min 0 -Max 255),(Get-Random -Min 0 -Max 255)) }
$resp = Cmd ('{"kind":"patch","patch":{"on":true,"effect":"solid","clearPerKey":true,"perKey":' + ($rnd | ConvertTo-Json -Compress) + '}}')
Start-Sleep -Seconds 4
Rec 'random' ($resp -like '*"ok":true*') ''

# 动态：彩虹 20 秒，测帧率
$resp = Cmd '{"kind":"patch","patch":{"on":true,"effect":"rainbow","brightness":6}}'
$f0 = ((Invoke-WebRequest -Uri "$base/api/ui/v1/state?t=$tok" -UseBasicParsing).Content | ConvertFrom-Json).state.framesPushed
Start-Sleep -Seconds 20
$st = ((Invoke-WebRequest -Uri "$base/api/ui/v1/state?t=$tok" -UseBasicParsing).Content | ConvertFrom-Json).state
$df = $st.framesPushed - $f0
Rec 'dynamic-rainbow' ($resp -like '*"ok":true*') ("frames/20s=" + $df + " => " + [math]::Round($df/20.0,2) + " fps, pkts=" + $st.wirelessPackets + ", lastMs=" + $st.lastWirelessMs)

# 关灯 + 恢复
$resp = Cmd '{"kind":"patch","patch":{"on":false}}'; Start-Sleep -Seconds 3
$so = St
Rec 'off' ($so.on -eq $false) ''
$resp = Cmd '{"kind":"release"}'; Start-Sleep -Seconds 2
$sr = St
Rec 'release' ($sr.owner -eq 'firmware') ''
$func | ConvertTo-Json -Depth 4 | Out-File -LiteralPath "$ev\r6-wireless-functional.json" -Encoding utf8
Write-Output ('functional saved: ' + $func.Count + ' tests')

# 3) 60 分钟四阶段采样（15 分钟/阶段）
$samples = @()
$proc = Get-Process F75.Tray -ErrorAction SilentlyContinue | Select-Object -First 1
$started = $proc.StartTime
$prev = $proc.TotalProcessorTime.TotalMilliseconds
function Sample($phase) {
  $p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
  if (-not $p) { return $null }
  $cpu = $p.TotalProcessorTime.TotalMilliseconds
  $st = $null
  try { $st = ((Invoke-WebRequest -Uri "$base/api/ui/v1/state?t=$tok" -UseBasicParsing -TimeoutSec 5).Content | ConvertFrom-Json).state } catch {}
  $o = [pscustomobject]@{
    phase=$phase; uptimeMin=[math]::Round(((Get-Date)-$started).TotalMinutes,1)
    wsMB=[math]::Round($p.WorkingSet64/1MB,1); privateMB=[math]::Round($p.PrivateMemorySize64/1MB,1)
    handles=$p.HandleCount; threads=$p.Threads.Count
    cpuPct=[math]::Round((($cpu-$script:prev)/30000)*100/[Environment]::ProcessorCount,3)
    online=$(if($st){$st.online}else{$null}); frames=$(if($st){$st.framesPushed}else{$null})
    pkts=$(if($st){$st.wirelessPackets}else{$null}); lastMs=$(if($st){$st.lastWirelessMs}else{$null})
  }
  $script:prev = $cpu
  return $o
}
$phases = @('idle','web-polling','static','dynamic')
foreach ($ph in $phases) {
  switch ($ph) {
    'static' { Cmd '{"kind":"patch","patch":{"on":true,"effect":"solid","color":"#62d3d9","brightness":7,"clearPerKey":true}}' | Out-Null }
    'dynamic' { Cmd '{"kind":"patch","patch":{"on":true,"effect":"rainbow","brightness":7}}' | Out-Null }
    default {}
  }
  for ($i=0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 30
    $o = Sample $ph
    if ($o -eq $null) { break }
    $samples += $o
    $samples | ConvertTo-Json -Depth 4 | Out-File -LiteralPath "$ev\r6-soak-60min.json" -Encoding utf8
    Write-Output ("[$ph #{0}] up={1} ws={2} priv={3} h={4} cpu={5}% online={6} frames={7}" -f $i,$o.uptimeMin,$o.wsMB,$o.privateMB,$o.handles,$o.cpuPct,$o.online,$o.frames)
  }
}
Write-Output 'SOAK DONE'