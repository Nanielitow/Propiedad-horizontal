import { Building2, Download, ExternalLink, Home } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { BotonSalir } from "@/components/auth/boton-salir";
import { Button } from "@/components/ui/button";
import { DESCARGA_WINDOWS, enlaceAbrirEnLaApp } from "@/lib/escritorio";
import { getMe } from "@/lib/server-api";

export const metadata: Metadata = { title: "Use la app de Windows" };

// Lo que ve el personal de la copropiedad si abre la plataforma en el navegador (ver lib/escritorio.ts).
export default async function Page({ searchParams }: { searchParams: Promise<{ ruta?: string }> }) {
  const { ruta: pedida } = await searchParams;
  // Solo rutas internas: nada de «//otro-sitio» ni direcciones completas
  const ruta = pedida && pedida.startsWith("/") && !pedida.startsWith("//") ? pedida : "/";
  const me = await getMe();
  const portales = me?.memberships.filter((m) => m.role === "RESIDENTE") ?? [];

  return (
    <div className="flex min-h-dvh flex-col bg-sidebar text-sidebar-foreground">
      <header className="mx-auto flex w-full max-w-5xl items-center gap-2.5 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex size-8 items-center justify-center rounded-md bg-sidebar-primary text-sidebar-primary-foreground">
            <Building2 className="size-4.5" />
          </div>
          <span className="font-semibold tracking-tight text-white">PH Gestión</span>
        </Link>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-lg">
          <h1 className="text-2xl leading-tight font-semibold text-white sm:text-3xl">Abra PH Gestión en la app de Windows</h1>
          <p className="mt-3 text-sidebar-muted">
            El equipo de la copropiedad (administración, contabilidad, recepción, consejo y mantenimiento) trabaja con PH
            Gestión desde la aplicación instalada en el computador. Es la misma plataforma, con sus mismos datos y su misma
            contraseña.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="lg" className="h-11 bg-sidebar-primary px-5 text-sidebar-primary-foreground hover:bg-sidebar-primary/90">
              <a href={enlaceAbrirEnLaApp(ruta)}>
                <ExternalLink className="size-4" />
                Abrir en la app
              </a>
            </Button>
            <Button asChild size="lg" variant="outline" className="h-11 border-sidebar-border bg-transparent px-5 text-white hover:bg-sidebar-accent hover:text-white">
              <a href={DESCARGA_WINDOWS}>
                <Download className="size-4" />
                Descargar para Windows
              </a>
            </Button>
          </div>
          <p className="mt-3 text-sm text-sidebar-muted">
            ¿No la tiene instalada? Descárguela, ábrala e inicie sesión.{" "}
            <Link href="/descargar" className="font-medium text-white underline-offset-4 hover:underline">
              Ver cómo instalarla
            </Link>
          </p>

          {portales.length > 0 && (
            <div className="mt-8 rounded-lg border border-sidebar-border p-4">
              <p className="text-sm font-medium text-white">También es residente</p>
              <p className="mt-1 text-sm text-sidebar-muted">Su portal de residente sí funciona en el navegador y en el celular.</p>
              <ul className="mt-3 space-y-1.5">
                {portales.map((m) => (
                  <li key={m.tenant_id}>
                    <Link href={`/${m.tenant_slug}/inicio`} className="inline-flex items-center gap-2 text-sm font-medium text-white underline-offset-4 hover:underline">
                      <Home className="size-4" />
                      {m.tenant_name}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {me && (
            <div className="mt-10 flex items-center justify-between gap-3 border-t border-sidebar-border pt-4 text-sm text-sidebar-muted">
              <span className="truncate">Sesión iniciada como {me.user.email}</span>
              <BotonSalir variant="ghost" className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-white" />
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
