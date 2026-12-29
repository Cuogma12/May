$ErrorActionPreference = 'Stop'
$desktopRoot = $PSScriptRoot
$storageRoot = Join-Path $env:LOCALAPPDATA 'MayCinema'
$storageConfig = Join-Path $storageRoot 'storage.json'
if (Test-Path -LiteralPath $storageConfig) {
    $storageRoot = (Get-Content -LiteralPath $storageConfig -Raw -Encoding UTF8 | ConvertFrom-Json).root
}
$env:UV_CACHE_DIR = Join-Path $storageRoot 'cache\uv'
$env:TEMP = Join-Path $storageRoot 'temp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
$uvCommand = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue
if ($uvCommand) {
    $uvPath = $uvCommand.Source
} else {
    $uvPath = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
    if (-not (Test-Path -LiteralPath $uvPath -PathType Leaf)) {
        throw 'Can cai uv: https://docs.astral.sh/uv/getting-started/installation/'
    }
}
& $uvPath sync --project $desktopRoot --python 3.12 --locked
if ($LASTEXITCODE -ne 0) { throw 'Cai dat thu vien that bai. Xem loi phia tren.' }
$desktopPython = Join-Path $desktopRoot '.venv\Scripts\pythonw.exe'
$logRoot = Join-Path $storageRoot 'logs'
New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
$launchId = [guid]::NewGuid().ToString('N')
$errorLog = Join-Path $logRoot "startup-$launchId.stderr.log"
# pythonw already runs without a console; Hidden also hides the Qt window.
$appProcess = Start-Process -FilePath $desktopPython -ArgumentList @('-m', 'may_cinema') -WorkingDirectory $desktopRoot -RedirectStandardOutput (Join-Path $logRoot "startup-$launchId.stdout.log") -RedirectStandardError $errorLog -PassThru
if ($appProcess.WaitForExit(3000) -and $appProcess.ExitCode -ne 0) {
    Get-Content -LiteralPath $errorLog | Write-Host
    throw "Khong mo duoc May Cinema. Xem log: $errorLog"
}
