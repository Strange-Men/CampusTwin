$ErrorActionPreference = 'Stop'
python "$PSScriptRoot/manage.py" reset
exit $LASTEXITCODE
