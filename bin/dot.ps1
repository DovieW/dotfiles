& (Join-Path $PSScriptRoot 'dotfiles.ps1') @args
if ($LASTEXITCODE) { exit $LASTEXITCODE }
