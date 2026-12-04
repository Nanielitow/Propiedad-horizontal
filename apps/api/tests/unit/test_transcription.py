import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from app.models.enums import ExtractionMethod
from app.services.ingestion.errors import PermanentIngestionError
from app.services.transcription import (
    Intervencion,
    Transcripcion,
    format_clock,
    parse_offset,
    to_blocks,
    transcribe_audio,
)
from app.services.transcription.audio import audio_mime, is_audio_mime, looks_like_audio


@pytest.mark.parametrize(
    ("value", "seconds"),
    [("00:00", 0), ("07:15", 435), ("1:02:03", 3723), ("09:59.5", 599), ("basura", 0), ("", 0)],
)
def test_parse_offset(value: str, seconds: int) -> None:
    assert parse_offset(value) == seconds


def test_format_clock() -> None:
    assert format_clock(0) == "00:00:00"
    assert format_clock(3723) == "01:02:03"


def test_to_blocks_hora_absoluta_y_limite_del_tramo() -> None:
    t = Transcripcion(
        intervenciones=[
            Intervencion(inicio="00:05", hablante="El presidente", texto="Se verifica  el quórum."),
            Intervencion(inicio="12:00", hablante="Hablante 2", texto="Propongo aprobar."),  # se pasa del tramo
            Intervencion(inicio="03:00", hablante="Hablante 3", texto="   "),  # vacía: se omite
        ]
    )
    blocks = to_blocks(t, start_seconds=600, segment_seconds=600)
    assert blocks == [
        "[00:10:05] El presidente: Se verifica el quórum.",
        "[00:20:00] Hablante 2: Propongo aprobar.",
    ]


def test_tipos_y_firmas_de_audio() -> None:
    assert audio_mime("Asamblea 2026.MP3") == "audio/mpeg"
    assert audio_mime("nota.opus") == "audio/ogg"
    assert audio_mime("acta.pdf") is None
    assert is_audio_mime("audio/mp4") and not is_audio_mime("application/pdf")
    assert looks_like_audio(b"ID3\x04\x00")
    assert looks_like_audio(b"\xff\xfb\x90\x00")
    assert looks_like_audio(b"RIFF\x00\x00\x00\x00WAVEfmt ")
    assert looks_like_audio(b"\x00\x00\x00\x20ftypM4A ")
    assert looks_like_audio(b"OggS\x00")
    assert not looks_like_audio(b"%PDF-1.7")
    assert not looks_like_audio(b"MZ\x90\x00")


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg no instalado")


def _tono(path: Path, seconds: int) -> None:
    subprocess.run(  # noqa: S603
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", str(path)],  # noqa: S607
        check=True,
    )


@needs_ffmpeg
def test_transcribe_audio_por_tramos(tmp_path: Path) -> None:
    src = tmp_path / "asamblea.wav"
    _tono(src, 25)
    llamadas: list[int] = []
    candado = threading.Lock()

    def falso(audio: bytes) -> Transcripcion:
        # Los tramos van en paralelo: la segunda llamada (cualquier tramo) sale sin voz
        with candado:
            llamadas.append(len(audio))
            sin_voz = len(llamadas) == 2
        if sin_voz:
            return Transcripcion(intervenciones=[])
        return Transcripcion(
            intervenciones=[Intervencion(inicio="00:02", hablante="Hablante 1", texto="Buenas noches")]
        )

    avances: list[tuple[int, int]] = []
    pages = transcribe_audio(
        src, tmp_path, transcribe=falso, segment_seconds=10, on_progress=lambda h, t: avances.append((h, t))
    )

    assert avances == [(0, 3), (1, 3), (2, 3), (3, 3)]  # al dividir y al terminar cada tramo
    assert [p.page_number for p in pages] == [1, 2, 3]
    assert all(p.method == ExtractionMethod.TRANSCRIPTION for p in pages)
    # Cada tramo lleva la hora absoluta: el que tiene voz, inicio del tramo + 2 s; el vacío, su marca
    for p in pages:
        inicio = (p.page_number - 1) * 10
        assert p.text in {
            f"[{format_clock(inicio + 2)}] Hablante 1: Buenas noches",
            f"[{format_clock(inicio)}] (sin voz)",
        }
    assert sum("(sin voz)" in p.text for p in pages) == 1
    assert len(llamadas) == 3 and all(n > 0 for n in llamadas)


@needs_ffmpeg
def test_transcribe_audio_sin_voz_falla(tmp_path: Path) -> None:
    src = tmp_path / "silencio.wav"
    _tono(src, 3)
    with pytest.raises(PermanentIngestionError):
        transcribe_audio(src, tmp_path, transcribe=lambda _a: Transcripcion(intervenciones=[]), segment_seconds=10)


def test_archivo_que_no_es_audio(tmp_path: Path) -> None:
    if shutil.which("ffprobe") is None:
        pytest.skip("ffprobe no instalado")
    src = tmp_path / "falso.mp3"
    src.write_bytes(b"esto no es audio")
    with pytest.raises(PermanentIngestionError):
        transcribe_audio(src, tmp_path, transcribe=lambda _a: Transcripcion(intervenciones=[]))
