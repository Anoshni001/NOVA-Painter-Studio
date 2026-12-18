# Offline P17-D evidence replay. Use Windows PowerShell 5.1. Never launch real.py or worker_test.py here.
$ErrorActionPreference='Stop'
# Standalone backend inventory compatible with NOVA-GUI-UAT-CORE V0.1 text reports.
# No CDP required. The downloaded GUI core remains untouched.
function New-NovaReport { [pscustomobject]@{Started=(Get-Date).ToString('o');Entries=[Collections.Generic.List[object]]::new()} }
function Add-NovaResult($Report,$Name,$Status,$Detail) {
    $Report.Entries.Add([pscustomobject]@{Name=$Name;Status=$Status;Detail=$Detail})
}
function Save-NovaReport($Report,$Path) {
    $lines=@("Started: $($Report.Started)")
    foreach($row in $Report.Entries){$lines+="[$($row.Status)] $($row.Name) | $($row.Detail)"}
    foreach($key in 'PASS','FAIL','BLOCKED','SKIP','INFO'){$lines+="$($key): $(@($Report.Entries|Where-Object Status -eq $key).Count)"}
    $lines|Set-Content -LiteralPath $Path -Encoding UTF8
    $lines|Write-Output
}
function Test-NovaPort($Port) {
    $socket=[System.Net.Sockets.TcpClient]::new()
    try {$socket.Connect('127.0.0.1',$Port);return $true}
    catch [System.Net.Sockets.SocketException] {if($_.Exception.SocketErrorCode -ne 'ConnectionRefused'){throw};return $false}
    finally {$socket.Dispose()}
}
$root=Split-Path $PSScriptRoot
$ev=Join-Path $root 'outputs\P17D_20261217_233000'
$dest=Join-Path $ev ('R1\run-'+(Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
$python=Join-Path $root '.venv-face-cpu\Scripts\python.exe'
$report=New-NovaReport
Push-Location "$root\painter-studio-v02"
try {
    New-Item -ItemType Directory -Path $dest|Out-Null
    Write-Output $dest
    foreach($test in @(
        @{name='historical';file="$ev\preflight.py"},
        @{name='local';file='P16\test_local.py'},
        @{name='gallery';file='test_gallery.py'},
        @{name='contract';file="$ev\test_contract.py"},
        @{name='focused';file="$ev\focused.py"},
        @{name='audit';file="$ev\audit.py"},
        @{name='replay';file="$PSScriptRoot\P17D-replay.py"}
    )){
        $name=$test.name
        $flag=if($name -eq 'gallery'){'-B'}else{'-IB'}
        try {
            $ErrorActionPreference='Continue'
            & $python $flag -X utf8 $test.file 1> "$dest\$name.stdout" 2> "$dest\$name.stderr"
            $code=$LASTEXITCODE
            $ErrorActionPreference='Stop'
            $status=if($code -eq 0){'PASS'}else{'FAIL'}
            Add-NovaResult $report $name $status "exit=$code / $name.stdout / $name.stderr"
        } catch {Add-NovaResult $report $name BLOCKED $_.Exception.Message} finally {$ErrorActionPreference='Stop'}
    }
    $open=Test-NovaPort 7861
    $processes=@(Get-Process -Name python,pythonw -ErrorAction SilentlyContinue)
    $processes|Select-Object Id,Path|Out-File "$dest\python.txt"
    $gpu=@(& nvidia-smi --query-compute-apps=pid,name --format=csv,noheader)
    $code=$LASTEXITCODE
    $gpu|Out-File "$dest\gpu.txt"
    $status=if($open -or $code -ne 0 -or $processes.Count -or $gpu.Count){'BLOCKED'}else{'PASS'}
    Add-NovaResult $report cleanup $status "7861 open=$open python=$($processes.Count) GPU compute=$($gpu.Count) nvidia-smi exit=$code"
    foreach($item in 'GUI-P17E-and-human-UAT','experimental-geometry-live','legacy-live-generation'){
        Add-NovaResult $report $item SKIP 'Outside P17-D runtime scope'
    }
    Save-NovaReport $report "$dest\TESTER.txt"
    if(@($report.Entries|Where-Object {$_.Status -in 'FAIL','BLOCKED'}).Count){throw 'Review TESTER.txt'}
} finally {Pop-Location}


