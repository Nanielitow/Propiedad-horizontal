import uuid
from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, DbSession
from app.core.rate_limit import (
    CODIGO_PER_USER,
    LINKS_PER_IP,
    LOGIN_PER_ACCOUNT,
    LOGIN_PER_IP,
    PASSWORD_CHANGE_PER_USER,
    RECOVER_PER_ACCOUNT,
    RECOVER_PER_IP,
    client_ip,
    enforce,
)
from app.core.security import (
    DESAFIO_TTL,
    burn_verification_time,
    create_access_token,
    create_challenge_token,
    create_refresh_token,
    decode_challenge_token,
    decode_refresh_token,
    hash_password,
    sessions_cutoff,
    token_revoked,
    verify_password,
)
from app.db.rls import set_rls_context
from app.models import AccountToken, Membership, Tenant, User
from app.schemas.auth import (
    CodigoRequerido,
    CodigosRespaldoOut,
    DosPasosCodigoIn,
    DosPasosConfirmarIn,
    DosPasosEstado,
    DosPasosIniciarIn,
    DosPasosIniciarOut,
    LoginCodigoIn,
    LoginRequest,
    LoginResponse,
    MembershipOut,
    MeResponse,
    RefreshRequest,
    TokenPair,
    UserOut,
)
from app.schemas.cuentas import (
    AceptarPoliticaIn,
    ActivarIn,
    CambiarClaveIn,
    EnlaceIn,
    EnlaceOut,
    RecuperarIn,
    RestablecerIn,
)
from app.services.cuentas import claves_filtradas, dos_pasos, enlaces
from app.workers.celery_app import celery_app

router = APIRouter(prefix="/auth", tags=["auth"])

CORREO_TASK = "cuentas.correo"

_INVALID = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales inválidas")
_SESSION_EXPIRED = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="La sesión expiró")


REFRESH_REUSE_GRACE_SECONDS = 30

# Rotación en un solo paso atómico. Entre consumir el token viejo y guardar la copia de gracia no puede colarse
# otra petición: la que llegara en medio no vería ni lo uno ni lo otro y cerraría la sesión del usuario.
_ROTAR = """
local gracia = redis.call('GET', KEYS[2])
if gracia then return gracia end
if redis.call('GET', KEYS[1]) ~= ARGV[1] then return false end
redis.call('DEL', KEYS[1])
redis.call('SET', KEYS[3], ARGV[1], 'EX', ARGV[2])
redis.call('SET', KEYS[2], ARGV[3], 'EX', ARGV[4])
return ARGV[3]
"""


def _refresh_key(jti: str) -> str:
    return f"refresh:{jti}"


def _grace_key(jti: str) -> str:
    return f"refresh_grace:{jti}"


def _nuevo_par(user_id: uuid.UUID) -> tuple[TokenPair, str]:
    access, access_ttl = create_access_token(user_id)
    refresh, jti, refresh_ttl = create_refresh_token(user_id)
    par = TokenPair(access_token=access, expires_in=access_ttl, refresh_token=refresh, refresh_expires_in=refresh_ttl)
    return par, jti


async def _issue_tokens(redis: Redis, user_id: uuid.UUID) -> TokenPair:
    par, jti = _nuevo_par(user_id)
    # Lista de permitidos: solo los refresh tokens registrados aquí son válidos.
    # Cerrar sesión o rotar = borrar la clave.
    await redis.set(_refresh_key(jti), str(user_id), ex=par.refresh_expires_in)
    return par


async def _memberships(db: AsyncSession, user_id: uuid.UUID) -> list[MembershipOut]:
    # Visible gracias a la política own_memberships (user_id = app.user_id)
    rows = await db.execute(
        select(Membership.tenant_id, Membership.role, Tenant.name, Tenant.slug, Tenant.is_demo)
        .join(Tenant, Tenant.id == Membership.tenant_id)
        .where(Membership.user_id == user_id, Tenant.deleted_at.is_(None))
        .order_by(Tenant.name)
    )
    return [
        MembershipOut(tenant_id=r.tenant_id, role=r.role, tenant_name=r.name, tenant_slug=r.slug, is_demo=r.is_demo)
        for r in rows
    ]


@router.post("/login", response_model=LoginResponse | CodigoRequerido)
async def login(body: LoginRequest, db: DbSession, request: Request) -> LoginResponse | CodigoRequerido:
    email = body.email.strip().lower()
    # Fuerza bruta: límite por cuenta y por IP (antes de tocar la base o argon2)
    await enforce(request, LOGIN_PER_IP, client_ip(request))
    await enforce(request, LOGIN_PER_ACCOUNT, email)

    user = await db.scalar(select(User).where(User.email == email))
    # argon2 es CPU-intensivo a propósito: se ejecuta fuera del event loop
    if user is None or user.password_hash is None:  # inexistente o invitado sin clave: mismo tiempo
        await run_in_threadpool(burn_verification_time, body.password)
        raise _INVALID
    if not await run_in_threadpool(verify_password, body.password, user.password_hash):
        raise _INVALID
    if not user.is_active:
        raise _INVALID

    return await _entrar(db, request, user)


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, db: DbSession, request: Request) -> TokenPair:
    """Rotación: el refresh token usado se invalida y se emite un par nuevo.

    La rotación es atómica: solo una petición puede rotar un token. Pero el navegador
    suele lanzar varias peticiones a la vez cuando el acceso vence; sin más, la
    segunda recibiría 401 y cerraría la sesión del usuario. Por eso hay una
    ventana de gracia: durante unos segundos, reutilizar el token recién rotado
    devuelve EL MISMO par nuevo (no uno adicional). Pasada la ventana, reutilizar
    un token rotado es sospechoso y se rechaza."""
    try:
        user_id, jti = decode_refresh_token(body.refresh_token)
    except jwt.InvalidTokenError as exc:
        raise _SESSION_EXPIRED from exc
    # La base se consulta ANTES de rotar: si falla, el token sigue sirviendo para reintentar
    user = await db.get(User, user_id)
    if user is None or not user.is_active or token_revoked(body.refresh_token, user.sessions_valid_after):
        raise _SESSION_EXPIRED
    redis: Redis = request.app.state.redis
    nuevo, nuevo_jti = _nuevo_par(user_id)
    vigente = await redis.eval(
        _ROTAR,
        3,
        _refresh_key(jti),
        _grace_key(jti),
        _refresh_key(nuevo_jti),
        str(user_id),
        nuevo.refresh_expires_in,
        nuevo.model_dump_json(),
        REFRESH_REUSE_GRACE_SECONDS,
    )
    if vigente is None:
        raise _SESSION_EXPIRED  # ya usado (fuera de la ventana), revocado o expirado
    return TokenPair.model_validate_json(vigente)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: RefreshRequest, request: Request) -> None:
    """Revoca el refresh token (el access token expira solo en minutos)."""
    try:
        _, jti = decode_refresh_token(body.refresh_token)
    except jwt.InvalidTokenError:
        return  # token inválido: no hay nada que revocar
    await request.app.state.redis.delete(_refresh_key(jti), _grace_key(jti))


@router.get("/me", response_model=MeResponse)
async def me(user: CurrentUser, db: DbSession) -> MeResponse:
    return MeResponse(
        user=_user_out(user),
        memberships=await _memberships(db, user.id),
    )


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_platform_admin=user.is_platform_admin,
        # Las cuentas demo son compartidas: nadie acepta en nombre de otros
        requiere_politica=not enlaces.es_cuenta_demo(user.email) and user.terms_version != enlaces.POLITICA_VERSION,
        dos_pasos=user.totp_activado_at is not None,
    )


# ---------------------------------------------------------------------------------------------
# Enlaces de un solo uso: activar la cuenta (invitación) y recuperar la contraseña
# ---------------------------------------------------------------------------------------------
async def _no_filtrada(password: str) -> None:
    if await claves_filtradas.veces_filtrada(password):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Esa contraseña aparece en filtraciones de datos publicadas en internet y es de las primeras que prueban "
            "los atacantes. Elija otra.",
        )


def _encolar(correo: enlaces.Correo) -> None:
    celery_app.send_task(CORREO_TASK, args=[correo.destino, correo.asunto, correo.texto, correo.html])


async def _entrar(db: AsyncSession, request: Request, user: User) -> LoginResponse | CodigoRequerido:
    """Abre la sesión tras comprobar la contraseña (login) o definirla (activar, restablecer).

    Con verificación en dos pasos activa NO entrega tokens: devuelve un desafío y la sesión se abre en
    /auth/login/codigo. Así ni el login ni un enlace de recuperación (que solo prueba acceso al correo) bastan."""
    if user.totp_activado_at is not None:
        await db.commit()  # guarda lo que haya cambiado quien llama (p. ej. la clave nueva)
        desafio, jti = create_challenge_token(user.id)
        ttl = int(DESAFIO_TTL.total_seconds())
        await request.app.state.redis.set(_desafio_key(jti), str(user.id), ex=ttl)
        return CodigoRequerido(desafio=desafio)
    return await _abrir_sesion(db, request, user)


async def _abrir_sesion(db: AsyncSession, request: Request, user: User) -> LoginResponse:
    await set_rls_context(db, user_id=user.id)
    memberships = await _memberships(db, user.id)
    user.last_login_at = datetime.now(UTC)
    await db.commit()
    tokens = await _issue_tokens(request.app.state.redis, user.id)
    return LoginResponse(**tokens.model_dump(), user=_user_out(user), memberships=memberships)


@router.post("/enlace", response_model=EnlaceOut)
async def ver_enlace(body: EnlaceIn, db: DbSession, request: Request) -> EnlaceOut:
    """Datos para mostrar en la página del enlace (a quién pertenece, de qué copropiedad).

    POST con el token en el cuerpo, no en la ruta: las rutas quedan en los registros de acceso del servidor."""
    await enforce(request, LINKS_PER_IP, client_ip(request))
    enlace, user = await enlaces.validar(db, body.token)
    return EnlaceOut(
        tipo=enlace.kind,  # type: ignore[arg-type]
        email=user.email,
        nombre=user.full_name,
        copropiedad=await enlaces.nombre_copropiedad(db, enlace.tenant_id),
        requiere_politica=user.terms_version != enlaces.POLITICA_VERSION,
        politica_version=enlaces.POLITICA_VERSION,
    )


@router.post("/activar", response_model=LoginResponse | CodigoRequerido)
async def activar(body: ActivarIn, db: DbSession, request: Request) -> LoginResponse | CodigoRequerido:
    """Primera contraseña de un invitado. Exige aceptar la política de tratamiento de datos (Ley 1581)."""
    await enforce(request, LINKS_PER_IP, client_ip(request))
    enlace, user = await enlaces.validar(db, body.token, enlaces.INVITACION)
    if not body.acepta_politica:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Debe aceptar la política de tratamiento de datos")
    await _no_filtrada(body.password)
    ahora = datetime.now(UTC)
    user.password_hash = await run_in_threadpool(hash_password, body.password)
    user.terms_accepted_at, user.terms_version = ahora, enlaces.POLITICA_VERSION
    user.sessions_valid_after = sessions_cutoff()
    enlace.used_at = ahora
    return await _entrar(db, request, user)


@router.post("/recuperar", status_code=status.HTTP_202_ACCEPTED)
async def recuperar(body: RecuperarIn, db: DbSession, request: Request) -> dict[str, str]:
    """Siempre responde lo mismo, exista o no la cuenta (no revela qué correos están registrados)."""
    email = body.email.strip().lower()
    await enforce(request, RECOVER_PER_IP, client_ip(request))
    await enforce(request, RECOVER_PER_ACCOUNT, email)
    respuesta = {"detail": "Si el correo está registrado, le llegará un enlace en unos minutos."}
    user = await db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or enlaces.es_cuenta_demo(email):
        return respuesta
    if user.password_hash is None:  # nunca activó su cuenta: se le reenvía la invitación
        enlace_previo = await db.scalar(
            select(AccountToken.tenant_id)
            .where(AccountToken.user_id == user.id, AccountToken.kind == enlaces.INVITACION)
            .order_by(AccountToken.created_at.desc())
            .limit(1)
        )
        url = await enlaces.emitir(db, user, enlaces.INVITACION, tenant_id=enlace_previo)
        correo = enlaces.correo_invitacion(user, url, await enlaces.nombre_copropiedad(db, enlace_previo), None)
    else:
        url = await enlaces.emitir(db, user, enlaces.RECUPERACION)
        correo = enlaces.correo_recuperacion(user, url)
    await db.commit()
    _encolar(correo)
    return respuesta


@router.post("/restablecer", response_model=LoginResponse | CodigoRequerido)
async def restablecer(body: RestablecerIn, db: DbSession, request: Request) -> LoginResponse | CodigoRequerido:
    """Contraseña nueva con el enlace de recuperación. Cierra todas las demás sesiones."""
    await enforce(request, LINKS_PER_IP, client_ip(request))
    enlace, user = await enlaces.validar(db, body.token, enlaces.RECUPERACION)
    await _no_filtrada(body.password)
    user.password_hash = await run_in_threadpool(hash_password, body.password)
    user.sessions_valid_after = sessions_cutoff()
    enlace.used_at = datetime.now(UTC)
    return await _entrar(db, request, user)


@router.post("/cambiar-clave", response_model=TokenPair)
async def cambiar_clave(body: CambiarClaveIn, user: CurrentUser, db: DbSession, request: Request) -> TokenPair:
    """Cambia la contraseña conociendo la actual. Cierra las demás sesiones y entrega tokens nuevos."""
    await enforce(request, PASSWORD_CHANGE_PER_USER, str(user.id))
    if enlaces.es_cuenta_demo(user.email):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Las cuentas de demostración no pueden cambiar su contraseña")
    if not await run_in_threadpool(verify_password, body.actual, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña actual no es correcta")
    if body.actual == body.nueva:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña nueva debe ser distinta de la actual")
    await _no_filtrada(body.nueva)
    user.password_hash = await run_in_threadpool(hash_password, body.nueva)
    user.sessions_valid_after = sessions_cutoff()
    await db.commit()
    return await _issue_tokens(request.app.state.redis, user.id)


@router.post("/aceptar-politica", response_model=UserOut)
async def aceptar_politica(body: AceptarPoliticaIn, user: CurrentUser, db: DbSession) -> UserOut:
    """Registra que la persona aceptó la versión vigente de la política de tratamiento de datos (prueba de la
    autorización, Ley 1581). Se pide al entrar cuando la política cambió de fondo."""
    if body.version != enlaces.POLITICA_VERSION:
        raise HTTPException(status.HTTP_409_CONFLICT, "La política cambió mientras la leía: recargue la página")
    user.terms_accepted_at, user.terms_version = datetime.now(UTC), enlaces.POLITICA_VERSION
    await db.commit()
    return _user_out(user)


# ---------------------------------------------------------------------------------------------
# Verificación en dos pasos (services/cuentas/dos_pasos.py)
# ---------------------------------------------------------------------------------------------
_CODIGO_INVALIDO = HTTPException(status.HTTP_400_BAD_REQUEST, "El código no es correcto o ya se usó")
PENDIENTE_TTL = 600  # minutos para escanear el QR y confirmar


def _desafio_key(jti: str) -> str:
    return f"2fa-desafio:{jti}"


def _pendiente_key(user_id: uuid.UUID) -> str:
    return f"2fa-pendiente:{user_id}"


async def _segundo_factor_valido(redis: Redis, user: User, codigo: str) -> bool:
    """Código de la app (no reutilizable) o código de respaldo (se consume). No hace commit."""
    if dos_pasos.parece_respaldo(codigo):
        h = dos_pasos.hash_respaldo(codigo)
        if h not in user.codigos_respaldo:
            return False
        user.codigos_respaldo = [x for x in user.codigos_respaldo if x != h]
        return True
    secreto = dos_pasos.descifrar(user.totp_secreto) if user.totp_secreto else None
    paso = dos_pasos.verificar(secreto, codigo) if secreto else None
    if paso is None:
        return False
    # Un mismo código vale ~90 s (ventana ±1): quien lo vea por encima del hombro no puede reusarlo
    usado = await redis.set(f"2fa-usado:{user.id}:{paso}", "1", nx=True, ex=dos_pasos.PERIODO * 4)
    return bool(usado)


@router.post("/login/codigo", response_model=LoginResponse)
async def login_codigo(body: LoginCodigoIn, db: DbSession, request: Request) -> LoginResponse:
    """Segundo paso del login: el desafío (contraseña correcta hace < 5 min) + el código de la app o de respaldo."""
    try:
        user_id, jti = decode_challenge_token(body.desafio)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Pasaron más de 5 minutos: ingrese de nuevo") from exc
    await enforce(request, CODIGO_PER_USER, str(user_id))
    redis: Redis = request.app.state.redis
    if await redis.get(_desafio_key(jti)) is None:  # ya usado
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Pasaron más de 5 minutos: ingrese de nuevo")
    user = await db.get(User, user_id)
    if user is None or not user.is_active or user.totp_activado_at is None:
        raise _INVALID
    if not await _segundo_factor_valido(redis, user, body.codigo):
        raise _CODIGO_INVALIDO
    await redis.delete(_desafio_key(jti))
    return await _abrir_sesion(db, request, user)


def _sin_demo(user: User) -> None:
    # Las cuentas demo son compartidas: si alguien activara la verificación, dejaría fuera a todos los demás
    if enlaces.es_cuenta_demo(user.email):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Las cuentas de demostración no usan verificación en dos pasos")


async def _clave_correcta(user: User, password: str) -> None:
    if not await run_in_threadpool(verify_password, password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña no es correcta")


@router.get("/dos-pasos", response_model=DosPasosEstado)
async def estado_dos_pasos(user: CurrentUser) -> DosPasosEstado:
    return DosPasosEstado(
        activa=user.totp_activado_at is not None,
        obligatoria=user.is_platform_admin,
        codigos_restantes=len(user.codigos_respaldo),
    )


@router.post("/dos-pasos/iniciar", response_model=DosPasosIniciarOut)
async def iniciar_dos_pasos(body: DosPasosIniciarIn, user: CurrentUser, request: Request) -> DosPasosIniciarOut:
    """Genera un secreto nuevo (pendiente hasta confirmarlo con un código). Pide la contraseña: una sesión abierta
    en un equipo ajeno no basta para atar la cuenta a otro celular."""
    _sin_demo(user)
    await enforce(request, PASSWORD_CHANGE_PER_USER, str(user.id))
    if user.totp_activado_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "La verificación en dos pasos ya está activa")
    await _clave_correcta(user, body.password)
    secreto = dos_pasos.nuevo_secreto()
    await request.app.state.redis.set(_pendiente_key(user.id), dos_pasos.cifrar(secreto), ex=PENDIENTE_TTL)
    enlace = dos_pasos.uri(secreto, user.email)
    return DosPasosIniciarOut(secreto=secreto, uri=enlace, qr_svg=dos_pasos.qr_svg(enlace))


@router.post("/dos-pasos/activar", response_model=CodigosRespaldoOut)
async def activar_dos_pasos(
    body: DosPasosCodigoIn, user: CurrentUser, db: DbSession, request: Request
) -> CodigosRespaldoOut:
    """Confirma con el primer código de la app que quedó bien configurada. Devuelve los códigos de respaldo."""
    _sin_demo(user)
    await enforce(request, CODIGO_PER_USER, str(user.id))
    redis: Redis = request.app.state.redis
    cifrado = await redis.get(_pendiente_key(user.id))
    secreto = dos_pasos.descifrar(cifrado.decode() if isinstance(cifrado, bytes) else cifrado) if cifrado else None
    if secreto is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Pasaron más de 10 minutos: empiece de nuevo")
    paso = dos_pasos.verificar(secreto, body.codigo)
    if paso is None:
        raise _CODIGO_INVALIDO
    await redis.set(f"2fa-usado:{user.id}:{paso}", "1", ex=dos_pasos.PERIODO * 4)
    codigos, hashes = dos_pasos.nuevos_respaldos()
    user.totp_secreto, user.totp_activado_at, user.codigos_respaldo = (
        dos_pasos.cifrar(secreto),
        datetime.now(UTC),
        hashes,
    )
    await db.commit()
    await redis.delete(_pendiente_key(user.id))
    return CodigosRespaldoOut(codigos=codigos)


@router.post("/dos-pasos/codigos", response_model=CodigosRespaldoOut)
async def regenerar_codigos(
    body: DosPasosConfirmarIn, user: CurrentUser, db: DbSession, request: Request
) -> CodigosRespaldoOut:
    """Códigos de respaldo nuevos (los anteriores dejan de valer)."""
    await enforce(request, CODIGO_PER_USER, str(user.id))
    if user.totp_activado_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "La verificación en dos pasos no está activa")
    await _clave_correcta(user, body.password)
    if not await _segundo_factor_valido(request.app.state.redis, user, body.codigo):
        raise _CODIGO_INVALIDO
    codigos, hashes = dos_pasos.nuevos_respaldos()
    user.codigos_respaldo = hashes
    await db.commit()
    return CodigosRespaldoOut(codigos=codigos)


@router.post("/dos-pasos/desactivar", status_code=status.HTTP_204_NO_CONTENT)
async def desactivar_dos_pasos(body: DosPasosConfirmarIn, user: CurrentUser, db: DbSession, request: Request) -> None:
    await enforce(request, CODIGO_PER_USER, str(user.id))
    if user.is_platform_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Para el dueño de la plataforma es obligatoria")
    if user.totp_activado_at is None:
        return
    await _clave_correcta(user, body.password)
    if not await _segundo_factor_valido(request.app.state.redis, user, body.codigo):
        raise _CODIGO_INVALIDO
    user.totp_secreto, user.totp_activado_at, user.codigos_respaldo = None, None, []
    await db.commit()
