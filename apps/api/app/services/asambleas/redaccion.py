"""Borrador del acta desde la grabación transcrita de la asamblea.

Flujo: el administrador sube el audio en Documentos (se transcribe solo), lo elige en la
asamblea cerrada y pide el borrador. Un worker le pasa a la IA el orden del día, el resultado
OFICIAL de cada votación y la transcripción con sus marcas de tiempo; la IA redacta el
desarrollo y la conclusión de cada punto, las proposiciones y varios, y una lista de avisos.

Principios (los mismos del resto del sistema: la IA propone, el código verifica):
  - las cifras oficiales (quórum, votos) las imprime el acta desde el sistema, nunca la IA;
  - cada punto lleva el minuto del audio donde empieza, para que el secretario lo escuche;
  - un porcentaje del texto que no está en la grabación ni en el resultado oficial se
    señala como aviso; un punto que no aparece en la grabación también;
  - todo queda editable hasta guardar el acta en Documentos (la base lo hace cumplir).
"""

import logging
import re
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Asamblea, Document, DocumentPage, PuntoAsamblea, RedaccionActa, Tenant
from app.models.enums import DocumentStatus, EstadoAsamblea, TipoPunto, UserRole
from app.schemas.asambleas import RedaccionIn
from app.services.asambleas import dominio as d
from app.services.comun import TZ, Actor, NoEncontrado, ValidacionError, exigir
from app.services.transcription import format_clock, parse_offset
from app.services.transcription.audio import is_audio_mime

log = logging.getLogger(__name__)

REDACTAR_TASK = "asambleas.redactar_acta"
PUEDE_VER = frozenset({UserRole.ADMIN, UserRole.CONSEJO})
MAX_TRANSCRIPCION_CHARS = 400_000  # ~5 h de reunión; Gemini admite mucho más contexto


# --- Esquema de la respuesta de la IA (Structured Outputs) ----------------------------------------
class PuntoRedactado(BaseModel):
    orden: int = Field(description="Número del punto en el orden del día")
    inicio: str = Field(description="hh:mm:ss de la grabación donde empieza este punto; vacío si no se trató")
    desarrollo: str = Field(description="Redacción del desarrollo del punto para el acta")
    conclusion: str = Field(description="Conclusión o decisión en una o dos frases; vacío si fue informativo")


class BorradorActa(BaseModel):
    puntos: list[PuntoRedactado]
    proposiciones: str = Field(description="Proposiciones y varios tratados fuera del orden del día; vacío si no hubo")
    observaciones: str = Field(description="Hechos relevantes para el acta que no encajan en un punto; vacío si no hay")
    avisos: list[str] = Field(description="Dudas que el secretario debe verificar escuchando el audio")


SYSTEM = (
    "Eres secretario de actas de asambleas de copropietarios de propiedad horizontal en Colombia "
    "(Ley 675 de 2001). Redactas el texto del acta a partir de la transcripción automática de la "
    "grabación. Reglas:\n"
    "1. Estilo de acta: tercera persona, tiempo pasado, formal y conciso. Resume las intervenciones "
    "(no las copies literalmente) indicando quién habló cuando se sepa (nombre, cargo o unidad). "
    "No uses muletillas ni opiniones propias.\n"
    "2. Redacta UN elemento por cada punto del orden del día, con el mismo número de orden. Si un "
    "punto no se trató en la grabación, deja desarrollo, conclusión e inicio vacíos y añade un aviso.\n"
    "3. NUNCA escribas el quórum ni los resultados de las votaciones con cifras propias: el acta "
    "los imprime desde el sistema. Puedes decir 'se sometió a votación' y si se aprobó o no según el "
    "RESULTADO OFICIAL que se te da. Si la grabación contradice el resultado oficial, añade un aviso.\n"
    "4. Escribe cifras, valores en pesos, fechas y plazos tal como se dijeron en la grabación. No "
    "inventes nada que no esté en la transcripción. Si algo es inaudible o dudoso, añade un aviso.\n"
    "5. 'inicio' es la marca de tiempo [hh:mm:ss] de la transcripción donde empieza el punto.\n"
    "6. La transcripción automática puede confundir hablantes y palabras: corrige solo errores "
    "evidentes por el contexto y señala en avisos los nombres propios o cifras dudosas."
)


# --- Lectura (API) ---------------------------------------------------------------------------------
async def obtener(db: AsyncSession, actor: Actor, asamblea_id: uuid.UUID) -> RedaccionActa | None:
    exigir(actor, PUEDE_VER, "ver la redacción del acta")
    return await db.get(RedaccionActa, asamblea_id, populate_existing=True)


async def _asamblea_para_redactar(db: AsyncSession, actor: Actor, asamblea_id: uuid.UUID) -> Asamblea:
    exigir(actor, d.PUEDE_GESTIONAR, "redactar el acta")
    a = await db.get(Asamblea, asamblea_id)
    if a is None:
        raise NoEncontrado("Asamblea no encontrada")
    if a.estado != EstadoAsamblea.CERRADA:
        raise ValidacionError("El acta se redacta cuando la asamblea está cerrada")
    if a.acta_document_id:
        raise ValidacionError("El acta ya se guardó en Documentos: su redacción no cambia")
    return a


async def iniciar(
    db: AsyncSession, actor: Actor, asamblea_id: uuid.UUID, grabacion_document_id: uuid.UUID
) -> RedaccionActa:
    """Deja la redacción en GENERANDO; quien llama hace commit y encola REDACTAR_TASK."""
    a = await _asamblea_para_redactar(db, actor, asamblea_id)
    doc = await db.get(Document, grabacion_document_id)
    if doc is None or doc.deleted_at is not None:
        raise NoEncontrado("Grabación no encontrada")
    if not is_audio_mime(doc.mime_type):
        raise ValidacionError("Elija un audio: el borrador se redacta desde la grabación de la asamblea")
    if doc.status != DocumentStatus.READY:
        raise ValidacionError("La grabación aún se está transcribiendo; intente en unos minutos")
    r = await db.get(RedaccionActa, a.id)
    if r is None:
        r = RedaccionActa(asamblea_id=a.id, tenant_id=a.tenant_id, grabacion_document_id=doc.id)
        db.add(r)
    elif r.estado == "GENERANDO":
        raise ValidacionError("El borrador ya se está generando")
    r.grabacion_document_id = doc.id
    r.estado = "GENERANDO"
    r.error = None
    await db.flush()
    return r


async def editar(db: AsyncSession, actor: Actor, asamblea_id: uuid.UUID, data: RedaccionIn) -> RedaccionActa:
    a = await _asamblea_para_redactar(db, actor, asamblea_id)
    r = await db.get(RedaccionActa, a.id)
    if r is None or r.estado == "GENERANDO":
        raise ValidacionError("Espere a que termine de generarse el borrador")
    ids = set(await db.scalars(select(PuntoAsamblea.id).where(PuntoAsamblea.asamblea_id == a.id)))
    if extra := {p.punto_id for p in data.puntos} - ids:
        raise ValidacionError(f"Puntos que no son de esta asamblea: {len(extra)}")
    previos = {p["punto_id"]: p for p in r.puntos}
    r.puntos = [
        {
            "punto_id": str(p.punto_id),
            "desarrollo": p.desarrollo.strip(),
            "conclusion": p.conclusion.strip(),
            "inicio_segundos": previos.get(str(p.punto_id), {}).get("inicio_segundos"),
        }
        for p in data.puntos
    ]
    r.proposiciones = (data.proposiciones or "").strip() or None
    r.observaciones = (data.observaciones or "").strip() or None
    r.estado = "LISTA"
    r.editada_at = datetime.now(UTC)
    r.editada_por_id = actor.user_id
    await db.flush()
    return r


# --- Redacción con IA (worker) ---------------------------------------------------------------------
def _pct(v: Any, total: Decimal) -> str:
    return f"{(Decimal(str(v)) / total * 100):.2f}".replace(".", ",") if total else "0,00"


def resultado_oficial(p: PuntoAsamblea, total: Decimal) -> str:
    if p.tipo != TipoPunto.VOTACION or not p.resultado:
        return ""
    por_opcion = p.resultado.get("por_opcion", {})
    detalle = "; ".join(f"{o}: {_pct(por_opcion.get(o, 0), total)} % del conjunto" for o in p.opciones)
    decision = {True: "APROBADO", False: "NO APROBADO", None: "sin decisión registrada"}[p.aprobado]
    return f"{decision} ({detalle})"


def armar_prompt(a: Asamblea, copropiedad: str, puntos: list[PuntoAsamblea], transcripcion: str) -> str:
    total = a.coeficiente_total or Decimal(0)
    fecha = (a.abierta_at or a.fecha_hora).astimezone(TZ)
    orden = []
    for p in puntos:
        linea = f"{p.orden}. {p.titulo}"
        if p.descripcion:
            linea += f" — {p.descripcion}"
        if oficial := resultado_oficial(p, total):
            linea += f"\n   RESULTADO OFICIAL (no lo reescribas con cifras): {oficial}"
        orden.append(linea)
    return (
        f"Copropiedad: {copropiedad}\n"
        f"Asamblea general {a.tipo.value.lower()} del {fecha:%d/%m/%Y}. "
        f"Presidente: {a.presidente or 'sin registrar'}. Secretario: {a.secretario or 'sin registrar'}.\n\n"
        "ORDEN DEL DÍA:\n" + "\n".join(orden) + "\n\n"
        "TRANSCRIPCIÓN AUTOMÁTICA DE LA GRABACIÓN (cada línea: [hh:mm:ss] hablante: texto):\n"
        + transcripcion[:MAX_TRANSCRIPCION_CHARS]
    )


_PCT = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:%|por\s*ciento)", re.IGNORECASE)


def _norm_pct(valor: str) -> str:
    s = valor.replace(",", ".")
    return s.rstrip("0").rstrip(".") if "." in s else s  # "55,00" == "55"; "50" se queda "50"


def _porcentajes(texto: str) -> set[str]:
    return {_norm_pct(m) for m in _PCT.findall(texto)}


_NUM = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)?")


def _numeros(texto: str) -> set[str]:
    """Todos los números del texto: "bajó del 18 al 11 %" también respalda un "18 %" del acta."""
    return {_norm_pct(m) for m in _NUM.findall(texto)}


def _menciona_punto(avisos: list[str], orden: int) -> bool:
    patron = re.compile(rf"\bpunto\s+{orden}\b", re.IGNORECASE)
    return any(patron.search(a) for a in avisos)


def aplicar_borrador(
    b: BorradorActa, puntos: list[PuntoAsamblea], transcripcion: str, total: Decimal
) -> tuple[list[dict[str, Any]], list[str]]:
    """Ordena la respuesta por el orden del día y añade los avisos que detecta el código."""
    por_orden = {x.orden: x for x in b.puntos}
    salida: list[dict[str, Any]] = []
    avisos = [a.strip() for a in b.avisos if a.strip()]
    conocidos = _numeros(transcripcion)
    for p in puntos:
        conocidos |= _numeros(resultado_oficial(p, total))
    for p in puntos:
        x = por_orden.get(p.orden)
        desarrollo = (x.desarrollo if x else "").strip()
        conclusion = (x.conclusion if x else "").strip()
        inicio = parse_offset(x.inicio) if x and x.inicio.strip() else None
        if not desarrollo and not _menciona_punto(avisos, p.orden):  # sin repetir lo que ya avisó la IA
            avisos.append(f"Punto {p.orden} ({p.titulo}): no se encontró en la grabación; redáctelo a mano.")
        if raros := _porcentajes(f"{desarrollo} {conclusion}") - conocidos:
            avisos.append(
                f"Punto {p.orden}: revise {', '.join(sorted(f'{r} %' for r in raros))}; "
                "no aparece en la grabación ni en el resultado oficial."
            )
        salida.append(
            {"punto_id": str(p.id), "desarrollo": desarrollo, "conclusion": conclusion, "inicio_segundos": inicio}
        )
    return salida, avisos


def transcripcion_de(pages: list[DocumentPage]) -> str:
    return "\n".join(
        line for p in sorted(pages, key=lambda x: x.page_number) for line in p.text.split("\n\n") if line.strip()
    )


def run_redaccion(tenant_id: uuid.UUID, asamblea_id: uuid.UUID) -> dict[str, Any]:
    """Tarea del worker. Errores permanentes -> estado ERROR con mensaje legible."""
    from app.services.ingestion.errors import PermanentIngestionError
    from app.services.ingestion.pipeline import _system_session
    from app.services.llm.chat import LLMConfigError, get_extraction_model

    with _system_session(tenant_id) as db:
        r = db.get(RedaccionActa, asamblea_id)
        a = db.get(Asamblea, asamblea_id)
        if r is None or a is None or r.estado != "GENERANDO":
            return {"omitida": True}
        puntos = list(
            db.scalars(select(PuntoAsamblea).where(PuntoAsamblea.asamblea_id == a.id).order_by(PuntoAsamblea.orden))
        )
        pages = list(db.scalars(select(DocumentPage).where(DocumentPage.document_id == r.grabacion_document_id)))
        transcripcion = transcripcion_de(pages)
        if not transcripcion.strip():
            raise PermanentIngestionError("La grabación no tiene transcripción")
        tenant = db.get(Tenant, a.tenant_id)
        try:
            model = get_extraction_model()
        except LLMConfigError as exc:
            raise PermanentIngestionError(f"Configuración de IA: {exc}") from exc
        borrador = model.extract(
            SYSTEM, armar_prompt(a, tenant.name if tenant else "", puntos, transcripcion), BorradorActa
        )
        r.puntos, r.avisos = aplicar_borrador(borrador, puntos, transcripcion, a.coeficiente_total or Decimal(0))
        r.proposiciones = borrador.proposiciones.strip() or None
        r.observaciones = borrador.observaciones.strip() or None
        r.modelo = model.model
        r.estado = "LISTA"
        r.error = None
        r.generada_at = datetime.now(UTC)
        r.editada_at = None
        r.editada_por_id = None
        db.commit()
        return {"puntos": len(r.puntos), "avisos": len(r.avisos), "modelo": r.modelo}


def marcar_error(tenant_id: uuid.UUID, asamblea_id: uuid.UUID, error: str) -> None:
    from app.services.ingestion.pipeline import _system_session

    with _system_session(tenant_id) as db:
        r = db.get(RedaccionActa, asamblea_id)
        if r is not None and r.estado == "GENERANDO":
            r.estado = "ERROR"
            r.error = error[:500]
            db.commit()


def minuto(segundos: int | None) -> str | None:
    return format_clock(segundos) if segundos is not None else None
