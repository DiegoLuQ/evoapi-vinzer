@echo off
echo ========================================================
echo  Iniciando Sandbox Evolution API v2 (WhatsApp Simulator)
echo ========================================================
echo.

echo Verificando servicios Docker (Evolution API + Redis)...
docker compose up -d

echo.
echo Iniciando Servidor Web FastAPI en http://localhost:8001 ...
echo (Para pruebas desde celular en tu Wi-Fi: http://172.50.0.207:8001)
echo.
python main.py
pause
