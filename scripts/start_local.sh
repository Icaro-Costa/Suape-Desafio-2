#!/usr/bin/env bash
# Sobe banco (assume já criado/migrado), backend, redis, celery e frontend
# de uma vez, para desenvolvimento local. Rode da raiz do projeto:
#   bash scripts/start_local.sh
set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "==> Verificando Postgres..."
pg_isready || { echo "Postgres não está respondendo. Suba-o antes de continuar."; exit 1; }

echo "==> Subindo Redis (se ainda não estiver rodando)..."
redis-cli ping > /dev/null 2>&1 || redis-server --daemonize yes

echo "==> Ativando venv do backend..."
cd "$BACKEND_DIR"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
source .venv/bin/activate

export DYLD_LIBRARY_PATH=/opt/homebrew/lib:${DYLD_LIBRARY_PATH:-}
export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib:${DYLD_FALLBACK_LIBRARY_PATH:-}

echo "==> Subindo backend (porta 8000)..."
nohup uvicorn main:app --host 0.0.0.0 --port 8000 --reload > /tmp/suape-backend.log 2>&1 &
echo "    log: /tmp/suape-backend.log"

echo "==> Subindo worker Celery..."
nohup celery -A workers.celery_app worker -l info --concurrency=2 > /tmp/suape-celery.log 2>&1 &
echo "    log: /tmp/suape-celery.log"

echo "==> Subindo frontend (porta 5173)..."
cd "$FRONTEND_DIR"
if [ ! -d "node_modules" ]; then
  npm install
fi
nohup npm run dev -- --host 0.0.0.0 > /tmp/suape-frontend.log 2>&1 &
echo "    log: /tmp/suape-frontend.log"

sleep 3
echo
echo "==> Status:"
curl -s http://localhost:8000/health && echo " <- backend" || echo "backend NÃO respondeu"
curl -s -o /dev/null -w "%{http_code}" http://localhost:5173 && echo " <- frontend" || echo "frontend NÃO respondeu"
echo
echo "Abra http://localhost:5173"
