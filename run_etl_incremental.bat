@echo off
REM Script para ejecutar el ETL en modo incremental

cd /d C:\ABD_PROYECTO_FINAL

REM Usamos el python del entorno virtual directamente
C:\ABD_PROYECTO_FINAL\.venv\Scripts\python.exe C:\ABD_PROYECTO_FINAL\src\etl_main.py --modo incremental --batch-size 2000
