"""Verificación en dos pasos: códigos de 6 dígitos de una app autenticadora (TOTP, RFC 6238).

Funciona con Google Authenticator, Microsoft Authenticator, Authy, 1Password, Bitwarden, etc.

- El secreto se guarda CIFRADO (Fernet) con una clave derivada de JWT_SECRET: quien lea una copia de la base no
  puede generar códigos. Consecuencia: si se cambia JWT_SECRET, quienes tengan la verificación activa deben usar un
  código de respaldo y volver a configurarla.
- Códigos de respaldo: 10 de un solo uso para cuando se pierde el celular. Se guarda solo su SHA-256 (son
  aleatorios y largos: no hace falta un hash lento).
- Un código ya usado no se acepta otra vez (lo evita quien llama, con Redis, usando el `paso` que devuelve verificar).
"""

import base64
import hashlib
import hmac
import io
import secrets
import struct
import time
from urllib.parse import quote

import segno
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_settings

EMISOR = "PH Gestión"
PERIODO = 30  # segundos por código
DIGITOS = 6
VENTANA = 1  # acepta el código anterior y el siguiente (relojes de celular desfasados hasta ~30 s)
CANTIDAD_RESPALDO = 10
_ALFABETO_RESPALDO = "abcdefghjkmnpqrstuvwxyz23456789"  # sin 0/o, 1/l/i: se leen sin confusión


# --- Secreto -------------------------------------------------------------------------------------
def nuevo_secreto() -> str:
    """160 bits aleatorios en base32 (lo que escanean las apps autenticadoras)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _fernet() -> Fernet:
    clave = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"ph-gestion/totp/v1").derive(
        get_settings().jwt_secret.encode()
    )
    return Fernet(base64.urlsafe_b64encode(clave))


def cifrar(secreto: str) -> str:
    return _fernet().encrypt(secreto.encode()).decode()


def descifrar(cifrado: str) -> str | None:
    """None si no se puede descifrar (p. ej. cambió JWT_SECRET)."""
    try:
        return _fernet().decrypt(cifrado.encode()).decode()
    except InvalidToken:
        return None


def uri(secreto: str, email: str) -> str:
    """Enlace otpauth:// que codifica el QR."""
    etiqueta = quote(f"{EMISOR}:{email}")
    return f"otpauth://totp/{etiqueta}?secret={secreto}&issuer={quote(EMISOR)}&digits={DIGITOS}&period={PERIODO}"


def qr_svg(texto: str) -> str:
    buffer = io.BytesIO()
    segno.make(texto, error="m").save(buffer, kind="svg", scale=5, border=2, xmldecl=False, dark="#1b2430")
    return buffer.getvalue().decode()


# --- Códigos de 6 dígitos ------------------------------------------------------------------------
def _codigo(secreto: str, paso: int) -> str:
    relleno = "=" * (-len(secreto) % 8)
    clave = base64.b32decode(secreto.upper() + relleno)
    digest = hmac.new(clave, struct.pack(">Q", paso), hashlib.sha1).digest()
    desplazamiento = digest[-1] & 0x0F
    numero = struct.unpack(">I", digest[desplazamiento : desplazamiento + 4])[0] & 0x7FFFFFFF
    return str(numero % 10**DIGITOS).zfill(DIGITOS)


def codigo_actual(secreto: str, ahora: float | None = None) -> str:
    """Código vigente (para pruebas)."""
    return _codigo(secreto, int((time.time() if ahora is None else ahora) // PERIODO))


def verificar(secreto: str, codigo: str, ahora: float | None = None) -> int | None:
    """Devuelve el paso de tiempo del código si es válido (para impedir que se reutilice), o None."""
    codigo = "".join(c for c in codigo if c.isdigit())
    if len(codigo) != DIGITOS:
        return None
    paso_actual = int((time.time() if ahora is None else ahora) // PERIODO)
    for paso in range(paso_actual - VENTANA, paso_actual + VENTANA + 1):
        if hmac.compare_digest(_codigo(secreto, paso), codigo):
            return paso
    return None


# --- Códigos de respaldo -------------------------------------------------------------------------
def _normalizar(codigo: str) -> str:
    return "".join(c for c in codigo.lower() if c.isalnum())


def hash_respaldo(codigo: str) -> str:
    return hashlib.sha256(_normalizar(codigo).encode()).hexdigest()


def nuevos_respaldos() -> tuple[list[str], list[str]]:
    """(códigos para mostrar UNA vez, hashes para guardar). Formato «abcd-efgh»: ~40 bits cada uno."""
    codigos = [
        "".join(secrets.choice(_ALFABETO_RESPALDO) for _ in range(4))
        + "-"
        + "".join(secrets.choice(_ALFABETO_RESPALDO) for _ in range(4))
        for _ in range(CANTIDAD_RESPALDO)
    ]
    return codigos, [hash_respaldo(c) for c in codigos]


def parece_respaldo(codigo: str) -> bool:
    return len(_normalizar(codigo)) == 8 and not _normalizar(codigo).isdigit()
