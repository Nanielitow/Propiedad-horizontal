import { Building2, Download, Globe, MonitorCheck, RefreshCw, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { DESCARGA_WINDOWS } from "@/lib/escritorio";

export const metadata: Metadata = {
  title: "Descargar para Windows",
  description: "Instale PH Gestión en su computador con Windows: la misma plataforma, en su propia ventana.",
};

const VENTAJAS = [
  { icon: MonitorCheck, titulo: "Un clic desde el escritorio", texto: "Ícono en el escritorio y en el menú Inicio, en su propia ventana, sin pestañas ni barra de direcciones." },
  { icon: RefreshCw, titulo: "Siempre actualizada", texto: "Cada mejora de la plataforma llega sola. El programa también se actualiza por sí mismo." },
  { icon: ShieldCheck, titulo: "Sus datos, en la plataforma", texto: "La información se guarda en los servidores de PH Gestión, no en el computador: si se daña o lo cambia, no se pierde nada." },
];

const PASOS = [
  "Pulse «Descargar para Windows» y abra el archivo PH-Gestion-Setup.exe cuando termine la descarga.",
  "Si Windows muestra «Windows protegió su PC», pulse «Más información» y luego «Ejecutar de todas formas». El aviso aparece con los programas nuevos que aún no son muy conocidos por Windows.",
  "La instalación toma unos segundos y no pide permisos de administrador. Al terminar, PH Gestión se abre sola.",
  "Inicie sesión con su correo y contraseña de siempre. La próxima vez la encontrará en el escritorio.",
];

export default function Page() {
  return (
    <div className="min-h-dvh bg-background">
      <header className="bg-sidebar">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex size-8 items-center justify-center rounded-md bg-sidebar-primary text-sidebar-primary-foreground">
              <Building2 className="size-4.5" />
            </div>
            <span className="font-semibold tracking-tight text-white">PH Gestión</span>
          </Link>
          <Button asChild size="lg" variant="ghost" className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-white">
            <Link href="/login">Portal de residentes</Link>
          </Button>
        </div>
      </header>

      <main>
        <section className="bg-sidebar text-sidebar-foreground">
          <div className="mx-auto max-w-5xl px-4 pt-8 pb-14 sm:px-6 sm:pt-12 sm:pb-16">
            <p className="text-sm font-medium text-sidebar-muted">Aplicación de escritorio</p>
            <h1 className="mt-3 max-w-2xl text-3xl leading-tight font-semibold text-white sm:text-4xl">PH Gestión para Windows</h1>
            <p className="mt-4 max-w-2xl text-sidebar-muted">
              El programa con el que trabaja el equipo de la copropiedad: administración, contabilidad, recepción, consejo y
              mantenimiento. Se instala en un minuto y se entra con el correo y la contraseña de siempre.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Button asChild size="lg" className="h-11 bg-sidebar-primary px-5 text-sidebar-primary-foreground hover:bg-sidebar-primary/90">
                <a href={DESCARGA_WINDOWS}>
                  <Download className="size-4" />
                  Descargar para Windows
                </a>
              </Button>
              <p className="text-sm text-sidebar-muted">Windows 10 u 11 de 64 bits · Gratis para usuarios de la plataforma</p>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
          <ul className="grid gap-4 sm:grid-cols-3">
            {VENTAJAS.map(({ icon: Icon, titulo, texto }) => (
              <li key={titulo} className="rounded-lg border bg-card p-5">
                <div className="flex size-9 items-center justify-center rounded-md bg-primary/10 text-primary">
                  <Icon className="size-4.5" />
                </div>
                <p className="mt-3 font-medium">{titulo}</p>
                <p className="mt-1 text-sm text-muted-foreground">{texto}</p>
              </li>
            ))}
          </ul>

          <h2 className="mt-12 text-xl font-semibold tracking-tight">Cómo instalarla</h2>
          <ol className="mt-5 space-y-3">
            {PASOS.map((paso, i) => (
              <li key={i} className="flex gap-3 text-sm leading-relaxed">
                <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
                  {i + 1}
                </span>
                <span className="pt-0.5">{paso}</span>
              </li>
            ))}
          </ol>

          <div className="mt-12 flex gap-3 rounded-lg border bg-muted/40 p-5 text-sm">
            <Globe className="mt-0.5 size-4.5 shrink-0 text-primary" />
            <p className="text-muted-foreground">
              <span className="font-medium text-foreground">¿Es residente?</span> No necesita instalar nada: su estado de
              cuenta, PQRS, reservas y circulares están en el{" "}
              <Link href="/login" className="font-medium text-primary underline-offset-4 hover:underline">
                portal de residentes
              </Link>
              , desde el celular o cualquier navegador. Los técnicos de mantenimiento también pueden usar el celular para
              escanear el código QR de los equipos y ver «Mi trabajo».
            </p>
          </div>
        </section>
      </main>

      <footer className="mx-auto flex max-w-5xl flex-col gap-2 px-4 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>© {new Date().getFullYear()} PH Gestión · Bogotá, Colombia</p>
        <nav className="flex flex-wrap gap-x-5 gap-y-1">
          <Link href="/privacidad" className="hover:text-foreground">
            Política de privacidad
          </Link>
          <Link href="/" className="hover:text-foreground">
            Inicio
          </Link>
        </nav>
      </footer>
    </div>
  );
}
