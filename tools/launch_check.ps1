# Launch the frozen Windows app and fail unless its main window appears.
#
# A running process isn't enough: users have seen xkoranate.exe in Task
# Manager with no window on screen, and a "still running after 5s" check
# passes that. This waits for a real top-level window (MainWindowHandle) and
# for the app's own "main window on screen" line in app.log.
#
# Usage: tools\launch_check.ps1 [-Exe dist\xkoranate\xkoranate.exe] [-TimeoutSeconds 30]
param(
    [string]$Exe = "dist\xkoranate\xkoranate.exe",
    [int]$TimeoutSeconds = 30
)

$log = Join-Path $env:LOCALAPPDATA "xkoranate\logs\app.log"
$before = if (Test-Path $log) { @(Get-Content $log).Count } else { 0 }
function NewLogLines { if (Test-Path $log) { @(Get-Content $log | Select-Object -Skip $before) } else { @() } }
function Fail($message) {
    Write-Host "::error::$message"
    Write-Host "--- app.log (this launch) ---"
    NewLogLines | ForEach-Object { Write-Host $_ }
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
    exit 1
}

$started = Get-Date
$proc = Start-Process -FilePath $Exe -PassThru
$deadline = $started.AddSeconds($TimeoutSeconds)

while ($true) {
    if ($proc.HasExited) { Fail "xkoranate.exe exited (code $($proc.ExitCode)) before its window appeared" }
    $proc.Refresh()
    $windowUp = $proc.MainWindowHandle -ne 0
    $logged = NewLogLines | Where-Object { $_ -match "startup: main window on screen" }
    if ($windowUp -and $logged) { break }
    if ((Get-Date) -gt $deadline) {
        Fail "no xkoranate window after ${TimeoutSeconds}s (window handle: $windowUp, logged on screen: $([bool]$logged)) - running with no window"
    }
    Start-Sleep -Milliseconds 500
}

$seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
if ($logged -match "onScreen=False") { Fail "main window opened off-screen: $logged" }

Start-Sleep -Seconds 2
if ($proc.HasExited) { Fail "xkoranate.exe exited right after its window appeared" }

Write-Host "--- app.log (this launch) ---"
NewLogLines | ForEach-Object { Write-Host $_ }
Stop-Process -Id $proc.Id -Force
Write-Host "Window '$($proc.MainWindowTitle)' appeared after ${seconds}s and stayed up"
