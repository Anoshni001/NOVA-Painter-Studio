# NOVA GUI UAT CORE V0.1 | Windows PowerShell 5.1
# Dot-source only. No automatic launch, inference, installation or application edits.
function Connect-NovaCDP {
    param([int]$Port = 9227, [string]$Title = '', [int]$TimeoutSeconds = 120)
    $pages = @(Invoke-RestMethod -Uri "http://127.0.0.1:$Port/json/list" -TimeoutSec 5 | Where-Object { $_.type -eq 'page' -and $_.webSocketDebuggerUrl -and (!$Title -or $_.title -eq $Title) })
    if ($pages.Count -ne 1) { throw "Expected exactly one matching CDP page; found $($pages.Count)" }
    $uri = [Uri]$pages[0].webSocketDebuggerUrl
    if ($uri.Scheme -ne 'ws' -or $uri.Host -notin @('127.0.0.1','localhost','[::1]') -or $uri.Port -ne $Port) { throw 'Unexpected CDP endpoint' }
    $ws = New-Object System.Net.WebSockets.ClientWebSocket
    $cts = New-Object System.Threading.CancellationTokenSource
    try {
        $cts.CancelAfter(10000)
        $null = $ws.ConnectAsync($uri,$cts.Token).GetAwaiter().GetResult()
        return [pscustomobject]@{ Socket=$ws; Seq=0; TimeoutSeconds=$TimeoutSeconds; Title=$pages[0].title }
    } catch { $ws.Dispose(); throw } finally { $cts.Dispose() }
}
function Disconnect-NovaCDP {
    param([Parameter(Mandatory)]$Session)
    $Session.Socket.Dispose()
}
function Invoke-NovaCDP {
    param([Parameter(Mandatory)]$Session,[Parameter(Mandatory)][string]$Method,[hashtable]$Params=@{})
    $Session.Seq++
    $id=$Session.Seq
    $json=@{id=$id;method=$Method;params=$Params}|ConvertTo-Json -Depth 30 -Compress
    $bytes=[Text.Encoding]::UTF8.GetBytes($json)
    $cts=New-Object System.Threading.CancellationTokenSource
    $cts.CancelAfter($Session.TimeoutSeconds*1000)
    try {
        $null=$Session.Socket.SendAsync([ArraySegment[byte]]::new($bytes),[System.Net.WebSockets.WebSocketMessageType]::Text,$true,$cts.Token).GetAwaiter().GetResult()
        do {
            $buf=New-Object byte[] 65536
            $mem=New-Object IO.MemoryStream
            try {
                do {
                    $r=$Session.Socket.ReceiveAsync([ArraySegment[byte]]::new($buf),$cts.Token).GetAwaiter().GetResult()
                    if ($r.MessageType -eq 'Close') { throw 'CDP connection closed' }
                    $mem.Write($buf,0,$r.Count)
                    if ($mem.Length -gt 67108864) { throw 'CDP message exceeds 64 MiB limit' }
                } until ($r.EndOfMessage)
                $msg=[Text.Encoding]::UTF8.GetString($mem.ToArray())|ConvertFrom-Json
            } finally { $mem.Dispose() }
        } until ($msg.id -eq $id)
        if ($msg.error) { throw ($msg.error|ConvertTo-Json -Compress) }
        return $msg.result
    } finally { $cts.Dispose() }
}
function Invoke-NovaJS {
    param([Parameter(Mandatory)]$Session,[Parameter(Mandatory)][string]$Code)
    $r=Invoke-NovaCDP $Session 'Runtime.evaluate' @{expression=$Code;returnByValue=$true;awaitPromise=$true}
    if ($r.exceptionDetails) { throw ($r.exceptionDetails|ConvertTo-Json -Depth 15 -Compress) }
    return $r.result.value
}
function Wait-NovaJS {
    param([Parameter(Mandatory)]$Session,[Parameter(Mandatory)][string]$Code,[int]$Seconds=12)
    $deadline=[DateTime]::UtcNow.AddSeconds($Seconds)
    do { if (Invoke-NovaJS $Session $Code) { return $true }; Start-Sleep -Milliseconds 200 } while ([DateTime]::UtcNow -lt $deadline)
    return $false
}
function Save-NovaScreenshot {
    param([Parameter(Mandatory)]$Session,[Parameter(Mandatory)][string]$Path)
    $r=Invoke-NovaCDP $Session 'Page.captureScreenshot' @{format='png'}
    [IO.File]::WriteAllBytes($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path),[Convert]::FromBase64String($r.data))
}
function Get-NovaInventory {
    param([Parameter(Mandatory)]$Session)
    Invoke-NovaJS $Session @'
(() => ({title:document.title,ready:document.readyState,controls:[...document.querySelectorAll('button,a,input,select,textarea,[role],[tabindex]')].map(e=>({tag:e.tagName,id:e.id,role:e.getAttribute('role'),cls:e.getAttribute('class'),title:e.title,text:(e.innerText||'').trim().slice(0,150),disabled:!!e.disabled,visible:!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'}))}))()
'@
}
function Send-NovaMouse {
    param([Parameter(Mandatory)]$Session,[Parameter(Mandatory)][ValidateSet('mouseMoved','mousePressed','mouseReleased')][string]$Type,[double]$X,[double]$Y,[switch]$Held)
    $p=@{type=$Type;x=$X;y=$Y;buttons=0}
    if ($Type -eq 'mousePressed' -or $Held) { $p.buttons=1 }
    if ($Type -ne 'mouseMoved') { $p.button='left';$p.clickCount=1 }
    elseif ($Held) { $p.button='left' }
    $null=Invoke-NovaCDP $Session 'Input.dispatchMouseEvent' $p
}
function Send-NovaDrag {
    param([Parameter(Mandatory)]$Session,[double]$FromX,[double]$FromY,[double]$ToX,[double]$ToY,[ValidateRange(1,100)][int]$Steps=8)
    Send-NovaMouse $Session mouseMoved $FromX $FromY
    Send-NovaMouse $Session mousePressed $FromX $FromY
    try { for($i=1;$i -le $Steps;$i++){ Send-NovaMouse $Session mouseMoved ($FromX+($ToX-$FromX)*$i/$Steps) ($FromY+($ToY-$FromY)*$i/$Steps) -Held } }
    finally { Send-NovaMouse $Session mouseReleased $ToX $ToY }
}
function Send-NovaKey {
    param([Parameter(Mandatory)]$Session,[string]$Key,[int]$VirtualKey,[string]$Code='')
    if (!$Code) { $Code=$Key }
    $p=@{type='rawKeyDown';key=$Key;code=$Code;windowsVirtualKeyCode=$VirtualKey}
    $null=Invoke-NovaCDP $Session 'Input.dispatchKeyEvent' $p
    $p.type='keyUp';$null=Invoke-NovaCDP $Session 'Input.dispatchKeyEvent' $p
}
function Test-NovaPort {
    param([int]$Port)
    $client=New-Object Net.Sockets.TcpClient
    try { $task=$client.ConnectAsync('127.0.0.1',$Port); if($task.Wait(1000)){return $client.Connected};return $false } catch {return $false} finally {$client.Dispose()}
}
function New-NovaReport {
    [pscustomobject]@{ Entries=(New-Object 'System.Collections.Generic.List[object]'); Started=(Get-Date).ToString('o') }
}
function Add-NovaResult {
    param([Parameter(Mandatory)]$Report,[string]$Name,[ValidateSet('PASS','FAIL','BLOCKED','SKIP','INFO')][string]$Status,[string]$Detail='')
    $Report.Entries.Add([pscustomobject]@{Name=$Name;Status=$Status;Detail=$Detail})
    Write-Host "[$Status] $Name | $Detail"
}
function Save-NovaReport {
    param([Parameter(Mandatory)]$Report,[Parameter(Mandatory)][string]$Path)
    $lines=@("Started: $($Report.Started)")
    foreach($e in $Report.Entries){$lines+="[$($e.Status)] $($e.Name) | $($e.Detail)"}
    foreach($status in @('PASS','FAIL','BLOCKED','SKIP','INFO')){ $lines+="${status}: $(@($Report.Entries|Where-Object Status -eq $status).Count)" }
    $lines|Set-Content -LiteralPath $Path -Encoding UTF8
    $lines|Write-Host
}
