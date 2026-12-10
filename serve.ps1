param([switch]$run)
$ErrorActionPreference = "Stop"
python "$PSScriptRoot\serve.py"
