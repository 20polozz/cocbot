param([string]$Pyw)
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\CocBot.lnk')
$lnk.TargetPath = $Pyw
$lnk.Arguments = '"' + (Join-Path $dir 'app.py') + '"'
$lnk.WorkingDirectory = $dir
$lnk.IconLocation = (Join-Path $dir 'ui\cocbot.ico')
$lnk.Description = 'CocBot - Clash of Clans auto attack'
$lnk.Save()
Write-Host ''
Write-Host '  Fet! Tens la icona de CocBot a l''escriptori.'
