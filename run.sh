#!/bin/sh
# Prisma Fiscal — sobe o serviço com 1 comando.
# Uso: ./run.sh   (sobe em http://127.0.0.1:8000)
set -e
cd "$(dirname "$0")"
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
