import uuid

from pydantic import BaseModel, Field

from app.models.enums import UserRole


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=1, max_length=256)


class MembershipOut(BaseModel):
    tenant_id: uuid.UUID
    tenant_name: str
    tenant_slug: str
    role: UserRole
    is_demo: bool = False  # conjunto de ejemplo


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_platform_admin: bool = False
    requiere_politica: bool = False  # debe aceptar la versión vigente de la política de datos antes de seguir
    dos_pasos: bool = False  # tiene activa la verificación en dos pasos


class MeResponse(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]


class TokenPair(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105  (tipo de token OAuth2, no un secreto)
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


class LoginResponse(MeResponse, TokenPair):
    pass


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=2000)


# --- Verificación en dos pasos ------------------------------------------------------------------
class CodigoRequerido(BaseModel):
    """Respuesta del login (o de restablecer la clave) cuando la cuenta tiene verificación en dos pasos: la
    contraseña fue correcta, falta el código. `desafio` vale 5 minutos y solo sirve para /auth/login/codigo."""

    requiere_codigo: bool = True
    desafio: str


class LoginCodigoIn(BaseModel):
    desafio: str = Field(min_length=20, max_length=2000)
    codigo: str = Field(min_length=6, max_length=20)  # 6 dígitos o un código de respaldo «abcd-efgh»


class DosPasosEstado(BaseModel):
    activa: bool
    obligatoria: bool  # el dueño de la plataforma no puede desactivarla
    codigos_restantes: int


class DosPasosIniciarIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class DosPasosIniciarOut(BaseModel):
    secreto: str  # para escribirlo a mano si no se puede escanear el QR
    uri: str
    qr_svg: str


class DosPasosCodigoIn(BaseModel):
    codigo: str = Field(min_length=6, max_length=20)


class DosPasosConfirmarIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)
    codigo: str = Field(min_length=6, max_length=20)


class CodigosRespaldoOut(BaseModel):
    codigos: list[str]  # se muestran UNA sola vez
