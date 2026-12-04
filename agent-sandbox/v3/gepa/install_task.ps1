# Registers (or replaces) the scheduled task that runs supervisor.py, and starts it.
# Triggers: now, then every 15 min for 7 days (relaunches a dead supervisor; a live one keeps the task "running", and
# MultipleInstances=IgnoreNew drops the extra launch), and at logon (resumes after a reboot once you sign in).
# The supervisor removes the task itself when the queue finishes. To stop everything by hand:
#   Unregister-ScheduledTask -TaskName "china-kg GEPA supervisor" -Confirm:$false
#   then end pythonw.exe / python.exe (the supervisor and its stage) in Task Manager.
$ErrorActionPreference = "Stop"
$name = "china-kg GEPA supervisor"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyw = Join-Path $here "..\..\.venv-kg\Scripts\pythonw.exe" | Resolve-Path
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

$action = New-ScheduledTaskAction -Execute $pyw -Argument "-X utf8 supervisor.py" -WorkingDirectory $here
$repeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddSeconds(5) -RepetitionInterval (New-TimeSpan -Minutes 15) `
          -RepetitionDuration (New-TimeSpan -Days 7)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
            -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -DontStopOnIdleEnd `
            -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $name -Action $action -Trigger @($repeat, $logon) -Settings $settings `
    -Principal $principal -Description "v3 GEPA queue (agent-sandbox/v3/gepa/supervisor.py)" | Out-Null
Start-ScheduledTask -TaskName $name
Get-ScheduledTask -TaskName $name | Select-Object TaskName, State

