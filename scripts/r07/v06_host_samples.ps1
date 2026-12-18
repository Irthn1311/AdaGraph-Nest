param(
    [Parameter(Mandatory = $true)][string]$Stage,
    [Parameter(Mandatory = $true)][int]$CoordinatorPid,
    [ValidateRange(30, 600)][int]$IntervalSeconds = 180,
    [Parameter(Mandatory = $true)][long]$MonitorAffinityMask
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Stage).Path
$controller = Get-CimInstance Win32_Process -Filter "ProcessId=$CoordinatorPid"
if (!$controller -or $controller.CommandLine -notlike '*run_v06_campaign.ps1*') {
    throw 'No matching campaign coordinator'
}
$coordinator = Get-Process -Id $CoordinatorPid
$created = $coordinator.StartTime
$monitor = Get-Process -Id $PID
$monitor.ProcessorAffinity = [IntPtr]$MonitorAffinityMask
if ([long]$monitor.ProcessorAffinity -ne $MonitorAffinityMask) { throw 'Sampling affinity readback differs' }
$ledger = Join-Path $root 'host-samples.jsonl'

function Test-Coordinator {
    $process = Get-Process -Id $CoordinatorPid -ErrorAction SilentlyContinue
    $process -and $process.StartTime -eq $created
}

while (Test-Coordinator) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $now = [DateTimeOffset]::Now
    $running = @(Get-ChildItem -LiteralPath $root -Directory | ForEach-Object {
        $path = Join-Path $_.FullName 'progress.json'
        if (Test-Path -LiteralPath $path) {
            try { $state = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json } catch [System.IO.IOException] { return }
            if ($state.status -in 'running','draining_session','waiting_memory','waiting_disk' -and
                ([DateTimeOffset]::Parse($state.updated_utc) -gt $now.AddSeconds(-20))) {
                [ordered]@{phase=$_.Name; status=$state.status; active_runs=$state.active_runs;
                    completed_runs=$state.completed_runs; planned_runs=$state.planned_runs;
                    available_bytes=$state.memory.available_bytes; cpu_busy_pct=$state.cpu_busy_percent_since_resume;
                    throughput_hour=$state.throughput_runs_hour_since_resume}
            }
        }
    })
    $processor = $null
    try {
        $processor = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -Filter "Name='_Total'"
    } catch [Microsoft.Management.Infrastructure.CimException] {
        Write-Output 'Processor counters unavailable for this sample'
    }
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($root))
    [ordered]@{
        at=$now.ToUniversalTime().ToString('o'); phases=$running; disk_free_bytes=$drive.AvailableFreeSpace;
        monitor_affinity_mask=$MonitorAffinityMask; utility_pct=$processor.PercentProcessorUtility;
        performance_pct=$processor.PercentProcessorPerformance; percent_maximum_frequency=$processor.PercentofMaximumFrequency;
        processor_frequency_mhz=$processor.ProcessorFrequency; performance_limit_flags_raw=$processor.PerformanceLimitFlags;
        sample_milliseconds=$clock.ElapsedMilliseconds
    } | ConvertTo-Json -Depth 5 -Compress | Add-Content -LiteralPath $ledger -Encoding Ascii
    $next = $now.AddSeconds($IntervalSeconds)
    while ((Test-Coordinator) -and [DateTimeOffset]::Now -lt $next) { Start-Sleep -Seconds 15 }
}
