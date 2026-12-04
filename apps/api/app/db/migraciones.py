"""¿La base de datos está al día con las migraciones que trae el código?

En Railway la API aplica las migraciones antes de desplegar, pero si ese paso no corre
el código nuevo queda trabajando contra el esquema viejo y falla solo en lo nuevo (así
pasó con 0013/0014). Este chequeo lo hace visible: la API no se declara lista y el
worker lo advierte en su registro.

Que la base vaya ADELANTE del código es normal mientras se despliega (la API nueva ya
migró y la vieja sigue respondiendo): eso no es un error.
"""

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

_RAIZ = Path(__file__).resolve().parents[2]  # carpeta que contiene alembic.ini

CONSULTA = "SELECT version_num FROM alembic_version"


@lru_cache
def revisiones_del_codigo() -> tuple[str, ...]:
    """Revisiones conocidas por el código, de la más nueva a la más vieja."""
    cfg = Config(str(_RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(_RAIZ / "alembic"))
    return tuple(r.revision for r in ScriptDirectory.from_config(cfg).walk_revisions())


def evaluar(version_db: str | None, revisiones: tuple[str, ...] | None = None) -> tuple[bool, str]:
    """(al_dia, mensaje). `al_dia` es False solo si la base está ATRÁS del código."""
    cadena = revisiones or revisiones_del_codigo()
    esperada = cadena[0]
    if version_db == esperada:
        return True, "ok"
    if version_db is None or version_db in cadena:
        actual = version_db or "sin migraciones"
        return False, f"atrasada: la base está en {actual} y el código espera {esperada} (falta alembic upgrade head)"
    return True, f"ok (la base va adelante del código: {version_db})"
