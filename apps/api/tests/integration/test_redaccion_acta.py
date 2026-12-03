"""Redacción del acta desde la grabación: reglas de estado, permisos, PDF e inmutabilidad."""

import hashlib
import uuid

import pymupdf
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.models import Document, DocumentPage, RedaccionActa
from app.models.enums import (
    AccessLevel,
    DocumentCategory,
    DocumentStatus,
    ExtractionMethod,
    ModalidadAsamblea,
    UserRole,
)
from app.schemas.asambleas import AbrirIn, CerrarIn, PuntoRedaccionIn, RedaccionIn
from app.services.asambleas import acta, redaccion
from app.services.asambleas import servicio as s
from app.services.comun import PermisoDenegado, ValidacionError
from tests.integration import test_asambleas as base
from tests.integration.conftest import Mundo
from tests.integration.test_asambleas import _asamblea, _asistir, _puntos

conjunto = base.conjunto  # fixture compartida con las pruebas de asambleas

A = UserRole.ADMIN


async def _documento(m: Mundo, *, audio: bool = True, listo: bool = True) -> uuid.UUID:
    await m.como(A)
    doc_id = uuid.uuid4()
    m.db.add(
        Document(
            id=doc_id,
            tenant_id=m.tenant,
            title="Grabación asamblea" if audio else "Un PDF",
            original_filename="asamblea.mp3" if audio else "x.pdf",
            category=DocumentCategory.ACTAS,
            access_level=AccessLevel.ADMIN,
            status=DocumentStatus.READY if listo else DocumentStatus.PROCESSING,
            storage_key=f"t/{doc_id}/original.mp3",
            mime_type="audio/mpeg" if audio else "application/pdf",
            size_bytes=1000,
            sha256=hashlib.sha256(doc_id.bytes).hexdigest(),
        )
    )
    await m.db.flush()
    if audio and listo:
        m.db.add(
            DocumentPage(
                id=uuid.uuid4(),
                tenant_id=m.tenant,
                document_id=doc_id,
                page_number=1,
                text="[00:00:05] Presidenta: Buenas noches.\n\n[00:03:10] Hablante 2: Propongo aprobar el presupuesto.",
                extraction_method=ExtractionMethod.TRANSCRIPTION,
            )
        )
        await m.db.flush()
    return doc_id


async def _cerrada(m: Mundo, conjunto: dict[str, uuid.UUID]) -> uuid.UUID:
    aid = await _asamblea(m, modalidad=ModalidadAsamblea.PRESENCIAL)
    admin = await m.como(A)
    await s.abrir(m.db, admin, aid, AbrirIn(presidente="Elena Vargas", secretario="Laura Gómez"))
    for numero in ("101", "102", "103"):
        await _asistir(m, aid, conjunto[numero])
    admin = await m.como(A)
    verificacion, presupuesto, _, _ = await _puntos(m, aid)
    await s.cerrar_punto(m.db, admin, verificacion.id)
    await s.abrir_votacion(m.db, admin, presupuesto.id)
    await s.cerrar_punto(m.db, admin, presupuesto.id)
    await s.cerrar(m.db, admin, aid, CerrarIn())
    return aid


async def test_flujo_de_redaccion(
    mundo: Mundo, conjunto: dict[str, uuid.UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    grabacion = await _documento(mundo)
    pdf_id = await _documento(mundo, audio=False)
    pendiente = await _documento(mundo, listo=False)

    # Asamblea aún programada: no se redacta
    aid_programada = await _asamblea(mundo)
    admin = await mundo.como(A)
    with pytest.raises(ValidacionError, match="cerrada"):
        await redaccion.iniciar(mundo.db, admin, aid_programada, grabacion)

    aid = await _cerrada(mundo, conjunto)
    admin = await mundo.como(A)
    with pytest.raises(ValidacionError, match="Elija un audio"):
        await redaccion.iniciar(mundo.db, admin, aid, pdf_id)
    with pytest.raises(ValidacionError, match="transcribiendo"):
        await redaccion.iniciar(mundo.db, admin, aid, pendiente)
    r = await redaccion.iniciar(mundo.db, admin, aid, grabacion)
    assert r.estado == "GENERANDO"
    with pytest.raises(ValidacionError, match="ya se está generando"):
        await redaccion.iniciar(mundo.db, admin, aid, grabacion)
    with pytest.raises(ValidacionError, match="Espere"):
        await redaccion.editar(mundo.db, admin, aid, RedaccionIn(puntos=[]))

    # Lo que haría el worker al terminar (aquí con el admin, que también puede escribir)
    puntos = await _puntos(mundo, aid)
    r.puntos = [
        {"punto_id": str(puntos[0].id), "desarrollo": "Se verificó el quórum.", "conclusion": "", "inicio_segundos": 5},
        {
            "punto_id": str(puntos[1].id),
            "desarrollo": "El Hablante 2 propuso aprobar el presupuesto.",
            "conclusion": "Se aprobó el presupuesto 2027.",
            "inicio_segundos": 190,
        },
    ]
    r.proposiciones = "Se pidió revisar la iluminación del parqueadero."
    r.avisos = ["Verificar el nombre del Hablante 2"]
    r.estado = "LISTA"
    await mundo.db.flush()

    # El secretario corrige el texto; el minuto del audio se conserva
    r = await redaccion.editar(
        mundo.db,
        admin,
        aid,
        RedaccionIn(
            puntos=[
                PuntoRedaccionIn(
                    punto_id=puntos[1].id,
                    desarrollo="Jorge Rincón (apto 502) propuso aprobar el presupuesto.\nNo hubo objeciones.",
                    conclusion="Se aprobó el presupuesto 2027.",
                ),
            ],
            proposiciones="Se pidió revisar la iluminación del parqueadero.",
        ),
    )
    assert r.editada_por_id == mundo.usuarios["ADMIN"]
    assert r.puntos[0]["inicio_segundos"] == 190
    with pytest.raises(ValidacionError, match="no son de esta asamblea"):
        await redaccion.editar(mundo.db, admin, aid, RedaccionIn(puntos=[PuntoRedaccionIn(punto_id=uuid.uuid4())]))

    # El PDF del acta lleva la redacción
    a = await s.obtener(mundo.db, admin, aid)
    pdf = await acta.generar_pdf(mundo.db, a)
    with pymupdf.open("pdf", pdf) as doc:
        contenido = " ".join(page.get_text() for page in doc)
    assert "Jorge Rincón (apto 502) propuso aprobar el presupuesto." in contenido
    assert "No hubo objeciones." in contenido
    assert "Proposiciones y varios" in contenido and "iluminación del parqueadero" in contenido
    assert "grabada en audio" in contenido

    # Permisos: el Consejo lee pero no edita; el residente ni lee
    await mundo.usuario("CONSEJO", "CONSEJO")
    consejo = await mundo.como(UserRole.CONSEJO)
    assert await redaccion.obtener(mundo.db, consejo, aid) is not None
    with pytest.raises(PermisoDenegado):
        await redaccion.editar(mundo.db, consejo, aid, RedaccionIn(puntos=[]))
    ana = await mundo.como(UserRole.RESIDENTE, "ANA")
    with pytest.raises(PermisoDenegado):
        await redaccion.obtener(mundo.db, ana, aid)
    mundo.db.expunge_all()
    filas = (await mundo.db.execute(text("SELECT count(*) FROM asamblea_redacciones"))).scalar_one()
    assert filas == 0  # RLS: el residente no ve borradores

    # Guardada el acta en Documentos, la redacción queda fija (servicio y base de datos)
    class StorageFalso:
        def document_key(self, t: uuid.UUID, d: uuid.UUID, n: str) -> str:
            return f"{t}/{d}/{n}"

        def put_bytes(self, *_: object) -> None:
            return None

    monkeypatch.setattr("app.services.asambleas.acta.get_storage", lambda: StorageFalso())
    admin = await mundo.como(A)
    a = await s.obtener(mundo.db, admin, aid)
    await acta.guardar_en_documentos(mundo.db, admin, a, pdf)
    with pytest.raises(ValidacionError, match="ya se guardó"):
        await redaccion.editar(mundo.db, admin, aid, RedaccionIn(puntos=[]))
    with pytest.raises(DBAPIError, match="su redacción no cambia"):
        async with mundo.db.begin_nested():
            await mundo.db.execute(
                text("UPDATE asamblea_redacciones SET observaciones = 'otra' WHERE asamblea_id = :id"), {"id": aid}
            )
    with pytest.raises(DBAPIError, match="permission denied"):
        async with mundo.db.begin_nested():
            await mundo.db.execute(text("DELETE FROM asamblea_redacciones WHERE asamblea_id = :id"), {"id": aid})
    assert await mundo.db.get(RedaccionActa, aid) is not None
