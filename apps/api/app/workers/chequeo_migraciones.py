"""Al arrancar, el worker comprueba que la base esté al día con las migraciones del código.

El worker se despliega aparte de la API: si la API no aplicó las migraciones, el worker
nuevo trabaja contra el esquema viejo y falla solo en lo nuevo. No se detiene (el resto
de tareas sigue funcionando); lo deja escrito en el registro, y en Sentry si está activo.
En un despliegue normal el worker puede arrancar segundos antes de que la API migre: por
eso, si al arrancar está atrasada, vuelve a mirar a los pocos minutos antes de dar la alarma.
"""

import logging
import threading

from celery.signals import worker_ready
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.migraciones import CONSULTA, evaluar

log = logging.getLogger(__name__)
REVISAR_DE_NUEVO_SEGUNDOS = 300


def revisar() -> tuple[bool, str]:
    # Conexión propia y desechable: este código corre en el proceso principal del worker
    engine = create_engine(get_settings().sync_database_url, poolclass=NullPool)
    try:
        with engine.connect() as conn:
            return evaluar(conn.execute(text(CONSULTA)).scalar())
    finally:
        engine.dispose()


def _revisar_y_avisar(ultima: bool) -> None:
    try:
        al_dia, mensaje = revisar()
    except Exception as exc:  # noqa: BLE001 — nunca tumbar el worker por este chequeo
        log.warning("migraciones sin verificar: %s", exc.__class__.__name__)
        return
    if al_dia:
        log.info("migraciones: %s", mensaje)
    elif ultima:
        log.error("MIGRACIONES PENDIENTES en la base de datos — %s", mensaje)
    else:
        log.warning("migraciones: %s; se revisa de nuevo en %s s", mensaje, REVISAR_DE_NUEVO_SEGUNDOS)
        t = threading.Timer(REVISAR_DE_NUEVO_SEGUNDOS, _revisar_y_avisar, kwargs={"ultima": True})
        t.daemon = True
        t.start()


@worker_ready.connect
def al_arrancar(**_: object) -> None:
    _revisar_y_avisar(ultima=False)
