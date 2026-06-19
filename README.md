# RDO Digital — SUAPE DINFRA

Sistema de Registro Diário de Obra (RDO) digital para o Complexo Industrial
Portuário de SUAPE. Backend FastAPI + PostgreSQL, frontend React/Vite.

## Pré-requisitos

- Python 3.9+
- Node.js 18+
- PostgreSQL 14+ rodando localmente
- (Opcional, só para PDF/notificações assíncronas) Redis + Celery

No macOS, via Homebrew:

```bash
brew install postgresql@14 redis
brew install cairo pango gdk-pixbuf glib harfbuzz   # libs nativas do WeasyPrint (geração de PDF)
brew services start postgresql@14
```

## 1. Banco de dados

```bash
createdb suape_rdo_dev

cd backend/migrations
for f in $(ls *.sql | sort); do psql -d suape_rdo_dev -v ON_ERROR_STOP=1 -f "$f"; done
```

As migrações `002_auth_functions.sql` e `018_storage_policies.sql` dependem dos
schemas `auth` e `storage`, que só existem em um projeto Supabase gerenciado.
Em Postgres local puro, crie o schema `auth` manualmente antes de rodar a 002,
e pule a 018 (políticas de Storage — não é necessária para rodar a API):

```bash
psql -d suape_rdo_dev -c "CREATE SCHEMA IF NOT EXISTS auth;"
psql -d suape_rdo_dev -f 002_auth_functions.sql
# pule 018_storage_policies.sql
```

Depois de rodar a `017_rls.sql`, defina a senha da role da aplicação:

```bash
psql -d suape_rdo_dev -c "ALTER ROLE suape_api PASSWORD 'sua-senha-aqui';"
```

## 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edite .env — no mínimo ajuste DATABASE_URL e DATABASE_SERVICE_URL para
# apontar para o Postgres local (ver nota abaixo sobre RLS)
```

**Nota sobre RLS**: a maior parte das *leituras* (`db.fetchall`/`fetchone`) não
injeta o contexto JWT que as políticas de RLS exigem — só as escritas feitas
via `db_session_com_contexto` fazem isso. Por isso, para desenvolvimento local,
aponte `DATABASE_URL`/`DATABASE_SERVICE_URL` para um usuário com privilégio de
superusuário (ex.: o seu usuário do Postgres local), que bypassa RLS:

```
DATABASE_URL=postgresql://SEU_USUARIO@localhost:5432/suape_rdo_dev
DATABASE_SERVICE_URL=postgresql://SEU_USUARIO@localhost:5432/suape_rdo_dev
```

Antes de ir para produção com a role `suape_api` + RLS de fato, as leituras
precisam ser migradas para passar pelo contexto JWT também.

### Popular com dados de exemplo

```bash
python scripts/seed_dev.py
```

Cria 8 usuários, 3 obras e 13 RDOs em status variados. Login do super admin:
`admin@suape.gov.br` / `admin@suape2026` (demais usuários: senha `suape2026`).

### Subir a API

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

No macOS, se a geração de PDF (WeasyPrint) der erro de biblioteca nativa
(`cannot load library 'gobject-2.0-0'`), exporte antes de subir:

```bash
export DYLD_LIBRARY_PATH=/opt/homebrew/lib
export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib
```

### (Opcional) Worker Celery — PDF assíncrono, e-mails, LGPD

```bash
redis-server --daemonize yes
celery -A workers.celery_app worker -l info --concurrency=2
```

Sem isso, o sistema funciona normalmente — apenas a geração automática de PDF
após aprovação do RDO e os e-mails não disparam (a aprovação não trava por
causa disso; o PDF pode ser gerado on-demand via `GET /relatorios/rdos/{id}/pdf`).

## 3. Frontend

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0
```

Abre em `http://localhost:5173`. O frontend descobre a URL da API
automaticamente pelo host que você usou para abrir a página (porta `8000`) —
não precisa configurar nada se backend e frontend estiverem na mesma máquina.
Se a API estiver em outro host/porta, crie `frontend/.env.local`:

```
VITE_API_URL=http://SEU_HOST:8000
```

## Checando que está tudo no ar

```bash
curl http://localhost:8000/health   # {"status":"ok"}
curl http://localhost:5173          # HTML da SPA
```

Se o front mostrar o selo **"Demo"** em vez de **"API real"**, é porque a
chamada para a API falhou — confira se o backend está rodando e acessível a
partir do host onde o navegador abriu o frontend.
