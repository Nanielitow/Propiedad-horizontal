"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { permitidoEnNavegador, rutaUsarLaApp } from "@/lib/escritorio";

import { useEsEscritorio } from "./solo-navegador";

/**
 * Segunda capa de «solo en la app»: el layout de la copropiedad lo revisa en la primera carga, pero al navegar entre
 * páginas Next.js no vuelve a ejecutarlo. Aquí se revisa cada cambio de ruta en el navegador.
 */
export function GuardiaNavegador({ role, tenantSlug, children }: { role: string; tenantSlug: string; children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const esEscritorio = useEsEscritorio();
  const bloqueado = esEscritorio === false && !permitidoEnNavegador(role, pathname, tenantSlug);

  useEffect(() => {
    if (bloqueado) router.replace(rutaUsarLaApp(pathname));
  }, [bloqueado, pathname, router]);

  return bloqueado ? null : <>{children}</>;
}
