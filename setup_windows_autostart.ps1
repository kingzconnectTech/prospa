# PROSPA Windows Auto-Start Setup
# Run this script as Administrator in PowerShell

param(
    [string]$ProspaPath = "C:\prospa",
    [string]$PythonPath = "python"
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PROSPA Windows Auto-Start Setup" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# ── Option 1: Windows Startup Folder (simplest) ──────────────────────────
$StartupFolder = [Environment]::GetFolderPath("Startup")
$ShortcutPath  = "$StartupFolder\PROSPA.lnk"

$WShell   = New-Object -ComObject WScript.Shell
$Shortcut = $WShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath       = $PythonPath
$Shortcut.Arguments        = "`"$ProspaPath\main.py`""
$Shortcut.WorkingDirectory = $ProspaPath
$Shortcut.WindowStyle      = 7   # Minimised
$Shortcut.Description      = "PROSPA AI Assistant"
$Shortcut.Save()

Write-Host "[OK] Startup shortcut created at: $ShortcutPath" -ForegroundColor Green

# ── Option 2: Task Scheduler (more reliable, runs at login) ──────────────
$TaskName    = "PROSPA_AI_Assistant"
$TaskAction  = New-ScheduledTaskAction `
    -Execute $PythonPath `
    -Argument "`"$ProspaPath\main.py`"" `
    -WorkingDirectory $ProspaPath

$TaskTrigger  = New-ScheduledTaskTrigger -AtLogOn
$TaskSettings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Days 365) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

$TaskPrincipal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Limited

try {
    Register-ScheduledTask `
        -TaskName  $TaskName `
        -Action    $TaskAction `
        -Trigger   $TaskTrigger `
        -Settings  $TaskSettings `
        -Principal $TaskPrincipal `
        -Force | Out-Null

    Write-Host "[OK] Task Scheduler entry '$TaskName' created." -ForegroundColor Green
} catch {
    Write-Host "[WARN] Task Scheduler setup failed: $_" -ForegroundColor Yellow
}

Write-Host "`nSetup complete. PROSPA will start automatically on next login." -ForegroundColor Cyan
Write-Host "To start now, run: python `"$ProspaPath\main.py`"" -ForegroundColor White
