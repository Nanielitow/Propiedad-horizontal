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
