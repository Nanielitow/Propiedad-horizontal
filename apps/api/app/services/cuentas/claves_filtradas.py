"""¿La contraseña aparece en filtraciones públicas? (Have I Been Pwned, «Pwned Passwords»).

Las contraseñas filtradas son las primeras que prueban los atacantes (relleno de credenciales), aunque sean largas.

Privacidad (k-anonimato): se calcula el SHA-1 de la contraseña y solo se envían sus PRIMEROS 5 caracteres; el
servicio devuelve los cientos de sufijos que comparten ese prefijo y la comparación se hace aquí. Ni la contraseña
ni su hash completo salen del servidor. Con `Add-Padding` la respuesta tiene tamaño aleatorio, para que ni siquiera
por el tamaño se pueda inferir algo.

Si el servicio no responde, se permite la contraseña (fail-open): una caída ajena no debe impedir activar la cuenta.
"""

import hashlib
import logging

import httpx

log = logging.getLogger(__name__)

URL = "https://api.pwnedpasswords.com/range/"
TIMEOUT = httpx.Timeout(3.0)


async def veces_filtrada(password: str) -> int:
    """Cuántas veces aparece en filtraciones conocidas (0 si ninguna o si el servicio no responde)."""
    sha1 = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
    prefijo, sufijo = sha1[:5], sha1[5:]
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as cliente:
            r = await cliente.get(URL + prefijo, headers={"Add-Padding": "true", "User-Agent": "PH-Gestion"})
            r.raise_for_status()
    except httpx.HTTPError:
        log.warning("Pwned Passwords no respondió; se omite la comprobación")
        return 0
    for linea in r.text.splitlines():
        candidato, _, veces = linea.partition(":")
        if candidato.strip() == sufijo:
            return int(veces.strip() or 0)  # con relleno, los sufijos falsos traen 0
    return 0
