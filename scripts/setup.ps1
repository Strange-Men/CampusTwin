$ErrorActionPreference = 'Stop'
python "$PSScriptRoot/manage.py" setup
exit $LASTEXITCODE
