@echo off
REM Script para ejecutar el ETL en modo dry_run (solo prueba, sin modificar datos)

cd /d C:\ABD_PROYECTO_FINAL

C:\ABD_PROYECTO_FINAL\.venv\Scripts\python.exe C:\ABD_PROYECTO_FINAL\src\etl_main.py --modo dry_run --batch-size 2000
