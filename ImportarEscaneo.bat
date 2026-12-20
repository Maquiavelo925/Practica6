@echo off
rem Importa el escaneo de la carpeta Fotogrametria en SM_Relieve (malla, texturas, material, LODs, colision).
rem Cierra el editor antes de ejecutarlo. El informe queda en Tools\GeneradorPython\importar_relieve.txt
powershell -ExecutionPolicy Bypass -File "%~dp0Tools\GeneradorPython\run.ps1" importar_relieve
pause
