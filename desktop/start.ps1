$ErrorActionPreference = 'Stop'
$desktopRoot = $PSScriptRoot
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw 'Can cai uv: https://docs.astral.sh/uv/getting-started/installation/'
}
& uv sync --project $desktopRoot --python 3.12 --locked
if ($LASTEXITCODE -ne 0) { throw 'Cai dat thu vien that bai. Xem loi phia tren.' }
$desktopPython = Join-Path $desktopRoot '.venv\Scripts\pythonw.exe'
Start-Process -FilePath $desktopPython -ArgumentList @('-m', 'may_cinema') -WorkingDirectory $desktopRoot -WindowStyle Hidden
