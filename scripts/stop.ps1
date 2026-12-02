$ErrorActionPreference = 'Stop'
python "$PSScriptRoot/manage.py" stop
exit $LASTEXITCODE
