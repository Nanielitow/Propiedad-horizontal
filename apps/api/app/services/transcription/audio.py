"""Formatos de audio admitidos y preparación con ffmpeg.

El audio se re-codifica a MP3 mono de 16 kHz y 32 kbps antes de enviarlo a Gemini:
el modelo trabaja internamente a 16 kHz, así que no se pierde calidad útil y un
tramo de 10 min pesa ~2,4 MB (cabe en una solicitud sin subir a la Files API).
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePath

from app.services.ingestion.errors import PermanentIngestionError

# extensión -> tipo MIME con que se guarda y se sirve el original
AUDIO_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",  # notas de voz de algunos celulares
    ".aac": "audio/aac",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",  # notas de voz de WhatsApp
    ".oga": "audio/ogg",
    ".webm": "audio/webm",
    ".flac": "audio/flac",
}

SEGMENT_SECONDS = 600


def audio_mime(filename: str) -> str | None:
    return AUDIO_TYPES.get(PurePath(filename).suffix.lower())


def is_audio_mime(mime: str | None) -> bool:
    return bool(mime) and mime.startswith("audio/")  # type: ignore[union-attr]


def looks_like_audio(head: bytes) -> bool:
    """Firma mágica de los primeros bytes (no basta la extensión del nombre)."""
    if head.startswith((b"ID3", b"OggS", b"fLaC", b"\x1a\x45\xdf\xa3")):
        return True
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return True
    if head[4:8] == b"ftyp":  # contenedor MP4/M4A
        return True
    # Trama MPEG (MP3) o ADTS (AAC) sin etiqueta: 11 bits de sincronía en 1
    return len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0


@dataclass(frozen=True)
class Segment:
    index: int  # 1, 2, 3… (se guarda como "página" del documento)
    start_seconds: int
    path: Path


def duration_seconds(src: Path) -> float:
    try:
        out = subprocess.run(  # noqa: S603 - comando fijo, sin shell
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(src)],  # noqa: S607 - ffmpeg del sistema (Dockerfile)
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout
        return float(json.loads(out)["format"]["duration"])
    except (subprocess.CalledProcessError, KeyError, ValueError, TypeError) as exc:
        raise PermanentIngestionError("No se pudo leer el audio (¿archivo dañado o formato no soportado?)") from exc


def split_audio(src: Path, out_dir: Path, seconds: int = SEGMENT_SECONDS) -> list[Segment]:
    """Parte el audio en tramos de `seconds` ya re-codificados para Gemini."""
    total = duration_seconds(src)
    if total < 1:
        raise PermanentIngestionError("El audio está vacío")
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(  # noqa: S603 - comando fijo, sin shell
            [  # noqa: S607 - ffmpeg del sistema (Dockerfile)
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(src),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-b:a",
                "32k",
                "-f",
                "segment",
                "-segment_time",
                str(seconds),
                "-reset_timestamps",
                "1",
                str(out_dir / "tramo_%03d.mp3"),
            ],
            capture_output=True,
            check=True,
            timeout=900,
        )
    except subprocess.CalledProcessError as exc:
        detalle = exc.stderr.decode(errors="replace")[-300:] if exc.stderr else ""
        raise PermanentIngestionError(f"No se pudo convertir el audio: {detalle}".strip()) from exc
    files = sorted(out_dir.glob("tramo_*.mp3"))
    return [Segment(index=i + 1, start_seconds=i * seconds, path=p) for i, p in enumerate(files)]
