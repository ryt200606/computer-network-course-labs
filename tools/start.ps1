$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    & py -3.13 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Install 64-bit Python 3.13 for this Windows release.' }
}
& $python -X utf8 -c "import importlib.util as u,sys;sys.exit(int(not all(u.find_spec(n) for n in ('uvicorn','fastapi','sqlalchemy','psycopg','docx'))))"
if ($LASTEXITCODE -ne 0) {
    $wheelDir = Join-Path (Get-Location) 'data\wheels'
    if (Test-Path -LiteralPath $wheelDir) {
        & $python -m pip install --disable-pip-version-check --no-index --find-links $wheelDir -r requirements-win-py313.lock.txt
    } else {
        & $python -m pip install -r requirements-win-py313.lock.txt
    }
    if ($LASTEXITCODE -ne 0) { throw 'Unable to prepare NetLab Python dependencies.' }
}
& $python -X utf8 tools/open_app.py
exit $LASTEXITCODE
