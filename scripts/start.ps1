$ErrorActionPreference = 'Stop'
python "$PSScriptRoot/manage.py" start
exit $LASTEXITCODE
