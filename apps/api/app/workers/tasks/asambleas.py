"""Borrador del acta desde la grabación transcrita (la API la encola tras el commit)."""

import logging
import uuid

from celery import Task

from app.services.asambleas.redaccion import REDACTAR_TASK, marcar_error, run_redaccion
from app.services.ingestion.errors import PermanentIngestionError
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)

MAX_RETRIES = 3


@celery_app.task(name=REDACTAR_TASK, bind=True, max_retries=MAX_RETRIES, soft_time_limit=600, time_limit=660)
def redactar_acta(self: Task, tenant_id: str, asamblea_id: str) -> dict[str, object]:
    ids = (uuid.UUID(tenant_id), uuid.UUID(asamblea_id))
    try:
        return run_redaccion(*ids)
    except PermanentIngestionError as exc:
        marcar_error(*ids, str(exc))
        return {"error": str(exc)}
    except Exception as exc:
        # Transitorio (cuota o caída del proveedor de IA): reintento con espera creciente
        if self.request.retries < MAX_RETRIES:
            raise self.retry(exc=exc, countdown=60 * 2**self.request.retries) from exc
        log.exception("borrador de acta fallido asamblea=%s", asamblea_id)
        marcar_error(*ids, "No se pudo generar el borrador; intente de nuevo en unos minutos")
        raise
