@echo off
cls
echo ============================================================
echo     FERNANDA IA - SISTEMA COMPLETO v2.0
echo ============================================================
echo.
echo [1] Verificando Python...
python --version
echo.

echo [2] Instalando/Atualizando dependencias...
pip install --upgrade fastapi uvicorn google-generativeai httpx python-dotenv

echo.
echo [3] Criando estrutura de pastas...
if not exist "data" mkdir data
if not exist "logs" mkdir logs

echo.
echo ============================================================
echo     INICIANDO FERNANDA IA
echo ============================================================
echo.
echo IMPORTANTE:
echo -----------
echo 1. Evolution API deve estar rodando em: http://localhost:8080
echo 2. Instancia "clinica" deve estar conectada ao WhatsApp
echo 3. Webhook configurado para: http://localhost:8000/webhook
echo.
echo ACESSOS:
echo --------
echo Interface Web: http://localhost:8000
echo Ver Status: http://localhost:8000/status
echo Ver Logs: http://localhost:8000/logs
echo.
echo Para PARAR: Pressione CTRL+C
echo ============================================================
echo.

python fernanda_completa.py

pause