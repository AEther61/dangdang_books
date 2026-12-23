param([switch]$Install, [switch]$Wide, [ValidateRange(1,25)][int]$Pages = 1)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = (Get-Item -LiteralPath (Join-Path $root '.venv\Scripts\python.exe')).FullName
$arguments = "-X utf8 manage.py update_books --resume --pages $Pages"
if ($Wide) { $arguments += ' --wide' }
if (-not $Install) {
    Write-Output "Preview only. Daily at 09:00 in $root"
    Write-Output "$python $arguments"
    return
}
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $root -Argument $arguments
$trigger = New-ScheduledTaskTrigger -Daily -At '09:00'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
Register-ScheduledTask -TaskName 'ShumaiDailyRefresh' -Trigger $trigger -Settings $settings -Action $action -Description 'Refresh public book lists for Shumai'
