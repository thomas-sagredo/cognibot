#!/bin/sh
set -e

echo "🔄 Esperando que PostgreSQL esté listo..."
sleep 2

echo "🗄️  Inicializando base de datos y planes..."
python init_db.py

echo "🚀 Arrancando servidor FastAPI con Long Polling de Telegram..."
exec uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
