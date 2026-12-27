"use client";

import { useSyncExternalStore } from "react";

const nada = () => () => {};

/** true dentro de la app de escritorio; null mientras no se sabe (en el servidor y en el primer render). */
export function useEsEscritorio(): boolean | null {
  return useSyncExternalStore(
    nada,
    () => Boolean(window.phEscritorio),
    () => null,
  );
}

/** Muestra su contenido solo en el navegador, nunca dentro de la app de escritorio (p. ej. «Descargar para Windows»). */
export function SoloNavegador({ children }: { children: React.ReactNode }) {
  return useEsEscritorio() === false ? <>{children}</> : null;
}
