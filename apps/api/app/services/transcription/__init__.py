"""Transcripción automática de audios (asambleas, reuniones del consejo, notas de voz).

Cada tramo de ~10 min se transcribe con Gemini y se guarda como una "página" del
documento, con cada intervención en una línea "[hh:mm:ss] Hablante N: texto".
Así el audio reutiliza todo lo que ya existe para los PDF: chunking, embeddings,
buscador con citas, detector de vencimientos y resumidor de actas.
"""

import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.models.enums import ExtractionMethod
from app.services.ingestion.errors import PermanentIngestionError
from app.services.ingestion.extract import ExtractedPage
from app.services.transcription.audio import Segment, split_audio

log = logging.getLogger(__name__)

PARALLEL_SEGMENTS = 4

SYSTEM = (
    "Eres un transcriptor profesional de reuniones de propiedad horizontal en Colombia "
    "(asambleas de copropietarios, consejos de administración). Transcribe el audio en español "
    "de forma literal y completa, sin resumir ni omitir intervenciones. Corrige solo muletillas "
    "evidentes (eh, mmm). Separa una intervención cada vez que cambie quien habla o haya una "
    "pausa larga. Identifica a los hablantes como 'Hablante 1', 'Hablante 2', etc.; si alguien "
    "dice su nombre, cargo o unidad (p. ej. 'el presidente', 'apartamento 502'), úsalo como "
    "etiqueta. Escribe cifras, porcentajes, fechas y valores en pesos con números. "
    "Si una parte es inaudible escribe [inaudible]. Si el audio no tiene voz, devuelve la lista vacía."
)

PROMPT = (
    "Transcribe este audio. 'inicio' es el minuto y segundo (MM:SS) en que empieza cada "
    "intervención, contado desde el inicio de ESTE audio."
)


class Intervencion(BaseModel):
    inicio: str = Field(description="MM:SS desde el inicio del audio")
    hablante: str
    texto: str


class Transcripcion(BaseModel):
    intervenciones: list[Intervencion]


_MMSS = re.compile(r"^\s*(?:(\d+):)?(\d{1,3}):(\d{1,2})(?:[.,]\d+)?\s*$")


def parse_offset(value: str) -> int:
    """'07:15' -> 435; '1:02:03' -> 3723; valor ilegible -> 0."""
    m = _MMSS.match(value or "")
    if not m:
        return 0
    h, mnt, s = (int(g) if g else 0 for g in m.groups())
    return h * 3600 + mnt * 60 + s


def format_clock(seconds: int) -> str:
    h, rest = divmod(max(0, seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def to_blocks(t: Transcripcion, start_seconds: int, segment_seconds: int) -> list[str]:
    """Una línea por intervención con la hora ABSOLUTA del audio completo.
    La hora relativa se limita al largo del tramo (el modelo a veces se pasa)."""
    blocks = []
    for it in t.intervenciones:
        texto = " ".join(it.texto.split())
        if not texto:
            continue
        rel = min(parse_offset(it.inicio), segment_seconds)
        hablante = " ".join(it.hablante.split()) or "Hablante"
        blocks.append(f"[{format_clock(start_seconds + rel)}] {hablante}: {texto}")
    return blocks


def _transcriber() -> Callable[[bytes], Transcripcion]:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise PermanentIngestionError("La transcripción de audios requiere GEMINI_API_KEY")
    from google import genai
    from google.genai import errors, types

    from app.services.llm.chat import GeminiChat

    client = genai.Client(api_key=settings.gemini_api_key)
    model = settings.transcription_model or settings.extraction_model

    def run(audio: bytes) -> Transcripcion:
        try:
            response = client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=audio, mime_type="audio/mp3"), PROMPT],
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM,
                    temperature=0,
                    response_mime_type="application/json",
                    response_schema=Transcripcion,
                ),
            )
        except errors.APIError as exc:
            raise GeminiChat._wrap(exc) from exc
        if isinstance(response.parsed, Transcripcion):
            return response.parsed
        return Transcripcion.model_validate_json(response.text or '{"intervenciones": []}')

    run.model = model  # type: ignore[attr-defined]
    return run


def transcribe_audio(
    src: Path,
    work_dir: Path,
    transcribe: Callable[[bytes], Transcripcion] | None = None,
    segment_seconds: int | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[ExtractedPage]:
    """Audio completo -> una página por tramo. `transcribe` se inyecta en las pruebas.

    `on_progress(hechos, total)` se llama al dividir el audio y cada vez que termina un
    tramo, siempre desde el hilo que llamó (puede usar la sesión de base de datos).
    """
    from app.services.transcription.audio import SEGMENT_SECONDS

    seconds = segment_seconds or SEGMENT_SECONDS
    segments = split_audio(src, work_dir / "tramos", seconds)
    if not segments:
        raise PermanentIngestionError("El audio no tiene contenido")
    run = transcribe or _transcriber()

    def one(seg: Segment) -> ExtractedPage:
        t = run(seg.path.read_bytes())
        blocks = to_blocks(t, seg.start_seconds, seconds)
        log.info("transcripción tramo=%s intervenciones=%s", seg.index, len(blocks))
        return ExtractedPage(page_number=seg.index, blocks=blocks, method=ExtractionMethod.TRANSCRIPTION)

    # Los tramos son independientes: se transcriben en paralelo (una asamblea de
    # 3 h son 18 tramos; en serie superaría el tiempo máximo de la tarea).
    avisar = on_progress or (lambda _hechos, _total: None)
    avisar(0, len(segments))
    with ThreadPoolExecutor(max_workers=PARALLEL_SEGMENTS) as pool:
        pendientes = {pool.submit(one, seg): seg.index for seg in segments}
        por_tramo: dict[int, ExtractedPage] = {}
        for futuro in as_completed(pendientes):
            por_tramo[pendientes[futuro]] = futuro.result()
            avisar(len(por_tramo), len(segments))
    pages = [por_tramo[seg.index] for seg in segments]

    if not any(p.blocks for p in pages):
        raise PermanentIngestionError("No se reconoció voz en el audio")
    # Un tramo sin voz (silencio, pausa) deja una página con una marca, para que la
    # numeración de tramos siga coincidiendo con el minuto del audio.
    return [
        p
        if p.blocks
        else ExtractedPage(p.page_number, [f"[{format_clock((p.page_number - 1) * seconds)}] (sin voz)"], p.method)
        for p in pages
    ]
