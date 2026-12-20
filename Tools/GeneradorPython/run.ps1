# Ejecuta un script de esta carpeta dentro del editor (sin abrir la ventana). Cierra antes el editor.
# Uso:  powershell -File Tools\GeneradorPython\run.ps1 importar_relieve
param([string]$name)
if (-not $env:UE_ROOT) { $env:UE_ROOT = "C:\Program Files\Epic Games\UE_5.8" }
$ue = "$env:UE_ROOT\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$t = $PSScriptRoot -replace '\\','/'
$pr = (Resolve-Path "$PSScriptRoot\..\..\Practica6.uproject").Path
& $ue $pr -run=pythonscript -script="$t/$name.py" -culture=en -SCCProvider=None -NullRHI -unattended -nosplash -nosound -abslog="$t/$name.log" | Out-Null
"exit $LASTEXITCODE"
Get-Content "$t/$name.txt" -Encoding UTF8 -ErrorAction SilentlyContinue
