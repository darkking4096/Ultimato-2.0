@echo off
echo ========================================
echo     INSTALANDO FERNANDA IA
echo ========================================
echo.
echo [1] Instalando dependencias...

pip install fastapi uvicorn google-generativeai httpx python-dotenv

echo.
echo [2] Criando pastas necessarias...

if not exist "data" mkdir data
if not exist "logs" mkdir logs
if not exist "config" mkdir config

echo.
echo ========================================
echo     INSTALACAO CONCLUIDA!
echo ========================================
echo.
echo Para iniciar a Fernanda:
echo 1. Clique duas vezes em: rodar_fernanda.bat
echo.
pause