// App de escritorio para Windows (apps/desktop). Es la misma plataforma abierta en una ventana propia; la web solo
// necesita saber dos cosas: dónde se descarga y si la página se está viendo dentro de ella (para no ofrecer descargarla
// a quien ya la tiene). La app expone window.phEscritorio desde su preload y envía la cabecera X-PH-Escritorio.
// El hook useEsEscritorio vive en components/escritorio/solo-navegador.tsx (solo puede usarse en componentes cliente).

// GitHub redirige «latest» a la versión publicada más reciente: este enlace no cambia nunca
export const DESCARGA_WINDOWS = "https://github.com/Nanielitow/Propiedad-horizontal/releases/latest/download/PH-Gestion-Setup.exe";

declare global {
  interface Window {
    phEscritorio?: { plataforma: string };
  }
}

// --- Solo en la app ------------------------------------------------------------------------------------------------
// Decisión de producto (2026-12-27): el equipo de la copropiedad (administración, contabilidad, recepción, consejo,
// mantenimiento) usa la plataforma SOLO desde la app de Windows. En el navegador quedan:
//  - los residentes (entran desde el celular a su portal, estado de cuenta, PQRS, reservas);
//  - los técnicos (MANTENIMIENTO) en lo que hacen con el celular frente al equipo: el QR, la hoja del activo y
//    «Mi trabajo».
// Es una regla de uso, no una barrera de seguridad: lo que protege los datos sigue siendo la sesión, los roles y la RLS.

/** Esquema que abre la app instalada desde el navegador: phgestion://abrir?ruta=/los-pinos/documents */
export const PROTOCOLO = "phgestion";

export const enlaceAbrirEnLaApp = (ruta: string) => `${PROTOCOLO}://abrir?ruta=${encodeURIComponent(ruta)}`;

/** Página que se muestra en el navegador al personal en vez de la plataforma. */
export const rutaUsarLaApp = (ruta: string) => `/usar-la-app?ruta=${encodeURIComponent(ruta)}`;

/** Cabecera que la app de escritorio envía en cada solicitud a la plataforma. */
export const CABECERA_ESCRITORIO = "x-ph-escritorio";

const UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}";

/** ¿Puede este rol usar esta ruta de su copropiedad desde el navegador? */
export function permitidoEnNavegador(role: string, ruta: string, tenantSlug: string): boolean {
  if (role === "RESIDENTE") return true;
  if (role === "MANTENIMIENTO") {
    const base = `/${tenantSlug}/activos/`;
    const camino = ruta.split(/[?#]/)[0] ?? "";
    if (!camino.startsWith(base)) return false;
    const resto = camino.slice(base.length);
    return /^(mi-trabajo|qr\/[^/]+)\/?$/.test(resto) || new RegExp(`^${UUID}/?$`, "i").test(resto);
  }
  return false;
}
