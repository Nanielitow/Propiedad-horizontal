"""Códigos TOTP, cifrado del secreto y códigos de respaldo."""

from app.services.cuentas import dos_pasos

# RFC 6238, apéndice B: secreto ASCII "12345678901234567890" (SHA-1), últimos 6 de los 8 dígitos publicados
SECRETO_RFC = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_vectores_oficiales_rfc_6238() -> None:
    assert dos_pasos.codigo_actual(SECRETO_RFC, 59) == "287082"
    assert dos_pasos.codigo_actual(SECRETO_RFC, 1111111109) == "081804"
    assert dos_pasos.codigo_actual(SECRETO_RFC, 1234567890) == "005924"
    assert dos_pasos.codigo_actual(SECRETO_RFC, 2000000000) == "279037"


def test_acepta_un_paso_de_desfase_y_no_mas() -> None:
    ahora = 1_800_000_000.0
    actual = dos_pasos.codigo_actual(SECRETO_RFC, ahora)
    anterior = dos_pasos.codigo_actual(SECRETO_RFC, ahora - 30)
    viejo = dos_pasos.codigo_actual(SECRETO_RFC, ahora - 90)
    assert dos_pasos.verificar(SECRETO_RFC, actual, ahora) == int(ahora // 30)
    assert dos_pasos.verificar(SECRETO_RFC, anterior, ahora) == int(ahora // 30) - 1
    assert dos_pasos.verificar(SECRETO_RFC, viejo, ahora) is None


def test_tolera_espacios_y_rechaza_formatos_raros() -> None:
    ahora = 1_800_000_000.0
    c = dos_pasos.codigo_actual(SECRETO_RFC, ahora)
    assert dos_pasos.verificar(SECRETO_RFC, f"{c[:3]} {c[3:]}", ahora) is not None
    assert dos_pasos.verificar(SECRETO_RFC, "12345", ahora) is None
    assert dos_pasos.verificar(SECRETO_RFC, "abcdef", ahora) is None


def test_secreto_cifrado_ida_y_vuelta() -> None:
    s = dos_pasos.nuevo_secreto()
    assert len(s) == 32
    cifrado = dos_pasos.cifrar(s)
    assert s not in cifrado
    assert dos_pasos.descifrar(cifrado) == s
    assert dos_pasos.descifrar("basura") is None


def test_codigos_de_respaldo() -> None:
    codigos, hashes = dos_pasos.nuevos_respaldos()
    assert len(codigos) == len(set(codigos)) == 10
    assert all(len(c) == 9 and c[4] == "-" for c in codigos)
    assert all(dos_pasos.parece_respaldo(c) for c in codigos)
    # Se aceptan sin guion y en mayúsculas
    assert dos_pasos.hash_respaldo(codigos[0].upper().replace("-", "")) == hashes[0]
    assert not dos_pasos.parece_respaldo("123456")


def test_uri_para_la_app() -> None:
    u = dos_pasos.uri("ABC", "ana@ejemplo.co")
    assert u.startswith("otpauth://totp/PH%20Gesti%C3%B3n%3Aana%40ejemplo.co?secret=ABC&issuer=PH%20Gesti%C3%B3n")
    assert dos_pasos.qr_svg(u).startswith("<svg")
