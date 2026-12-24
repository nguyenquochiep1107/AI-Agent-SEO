# Đăng ký Windows Task Scheduler chạy run_daily.ps1 mỗi ngày.
# Chạy 1 lần trong PowerShell:  powershell -ExecutionPolicy Bypass -File .\register_daily_task.ps1
# Đổi giờ:                       .\register_daily_task.ps1 -At "10:00"
param([string]$At = "09:00")
$script = Join-Path $PSScriptRoot "run_daily.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# StartWhenAvailable: nếu máy tắt đúng giờ, task chạy ngay khi máy bật lại trong ngày.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 6) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "Backlink nepsongxanh - Claude daily" -Action $action -Trigger $trigger -Settings $settings -Description "Claude Code: viết + lên lịch backlink của hôm nay" -Force
Write-Host "Đã đăng ký task 'Backlink nepsongxanh - Claude daily' lúc $At hằng ngày."
