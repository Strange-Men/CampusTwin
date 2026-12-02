$ErrorActionPreference = 'Stop'
python "$PSScriptRoot/manage.py" check
exit $LASTEXITCODE
