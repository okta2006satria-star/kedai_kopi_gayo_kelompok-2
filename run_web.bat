@echo off
title Kedai Kopi Gayo Server
echo ============================================================
echo   MENJALANKAN WEB KEDAI KOPI GAYO (FASTAPI + JINJA2 + 3D)
echo ============================================================
echo.
echo URL Web Publik: http://127.0.0.1:8000
echo Portal Admin  : http://127.0.0.1:8000/admin/login
echo Sandi Admin   : kedaigayoadmin2026
echo.
"C:\Users\Asusv\AppData\Local\Python\bin\python.exe" -m uvicorn web.main:app --host 127.0.0.1 --port 8000
pause
