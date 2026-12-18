# V0.3. PowerShell 7. No generation. Uses the stored isolated fixture set.
param([ValidateSet('component','regress')][string]$Scenario='component')
$ErrorActionPreference='Stop'
$lab=Split-Path $PSScriptRoot
$studio=Join-Path $lab 'painter-studio-v02'
$proof=Join-Path $lab 'outputs\P17E_20261218_1248'
$run=Join-Path $proof ('retest-'+(Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
$py=Join-Path $lab '.venv-face-cpu\Scripts\python.exe'
if($PSVersionTable.PSVersion.Major -lt 7){throw 'Use PowerShell 7'}
New-Item -ItemType Directory $run|Out-Null
Copy-Item "$proof\portrait.png" $run
Push-Location $studio
try {
    . "$proof\launch.ps1"
    try {
        & node "$PSScriptRoot\P17E.mjs" "$run" $Scenario
        if($LASTEXITCODE){throw "CDP assertions failed. See $run"}
    } finally {
        if(!$app.HasExited){
            $app.Refresh()
            $null=$app.CloseMainWindow()
            if(!$app.WaitForExit(12000)){throw 'Studio did not close normally'}
        }
        Start-Sleep -Seconds 2
        $status=[ordered]@{
            exit=$app.HasExited
            python=@(Get-Process -Name python,pythonw -ErrorAction Ignore|Select-Object Id,Path)
            gpu=@(nvidia-smi --query-compute-apps=pid,name --format=csv,noheader)
            port=(& $py -B -c "import studio_bridge as b;print(b.port_open(7861))")
        }
        $status|ConvertTo-Json|Set-Content "$run\cleanup.json"
        if($status.port -ne 'False' -or $status.python.Count -or $status.gpu.Count){throw 'Inspect cleanup.json. Do not terminate unrelated processes.'}
    }
    $rows=Get-Content "$run\$Scenario.log"
    $rows|Where-Object {$_ -match '^(PASS|FAIL|BLOCKED|SKIP) '}|ForEach-Object {
        $state,$test=$_ -split ' ',2
        "[$state] $test | CDP $Scenario"
    }|Set-Content "$run\TESTER.txt"
    Write-Output $run
} finally {Pop-Location}
