import os
import sys
from pathlib import Path

# Garante que o diretório backend/ esteja no sys.path mesmo quando o worker
# prefork executa as tasks em processos filhos (imports tardios de "database"
# e "config" dentro das funções de workers/tasks_*.py dependem disso).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# No macOS, dyld descarta DYLD_LIBRARY_PATH herdada do shell quando o pool
# prefork do Celery faz fork/exec dos processos filhos — por isso setamos via
# os.environ aqui dentro, que é lido por dlopen() em qualquer processo que
# importe este módulo (é o entrypoint "-A workers.celery_app" de todo worker).
if sys.platform == "darwin":
    os.environ.setdefault("DYLD_LIBRARY_PATH", "/opt/homebrew/lib")
    os.environ.setdefault("DYLD_FALLBACK_LIBRARY_PATH", "/opt/homebrew/lib")

from celery import Celery
from config import settings

celery_app = Celery(
    "rdo_suape",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "workers.tasks_pdf",
        "workers.tasks_email",
        "workers.tasks_lgpd",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="America/Recife",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,          # reconhece só após execução bem-sucedida
    worker_prefetch_multiplier=1,  # evita que um worker acumule tasks
)
