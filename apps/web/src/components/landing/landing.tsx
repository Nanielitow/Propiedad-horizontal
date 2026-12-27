import {
  Building2,
  CalendarClock,
  Download,
  FileSearch,
  FolderInput,
  Gavel,
  HardDrive,
  Landmark,
  LockKeyhole,
  MessageSquareText,
  Wrench,
} from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { DESCARGA_WINDOWS } from "@/lib/escritorio";

// Página pública de presentación. Además de explicar el producto, es la "página principal de la app" que exige Google
// para verificar la marca de la pantalla de permisos: debe ser pública, decir qué hace la app, explicar el uso de los
// datos de Google y enlazar la política de privacidad.

const CORREO = "9bgonzalezdaniel@gmail.com";
// WhatsApp en vez de mailto: en computador casi nadie tiene un programa de correo configurado
const WHATSAPP_DEMO = `https://wa.me/573114940699?text=${encodeURIComponent(
  "Hola, quiero una demostración de PH Gestión para mi copropiedad.",
)}`;

const MODULOS = [
  {
    icon: FileSearch,
    titulo: "Documentos con asistente",
    texto: "Reglamentos, actas y contratos en un solo lugar. Pregunte en lenguaje natural y reciba la respuesta con el documento y la página de donde sale.",
  },
  {
    icon: Landmark,
    titulo: "Cartera y recaudos",
    texto: "Cuotas por coeficiente, pagos, mora, paz y salvos y conciliación con el extracto del banco.",
  },
  {
    icon: MessageSquareText,
    titulo: "Portal del residente",
    texto: "Estado de cuenta, PQRS, reservas de zonas comunes y circulares, desde el celular.",
  },
  {
    icon: Gavel,
    titulo: "Asambleas",
    texto: "Quórum por coeficiente, asistencia, poderes, votaciones y borrador del acta a partir de la grabación.",
  },
  {
    icon: Wrench,
    titulo: "Mantenimiento",
    texto: "Inventario de equipos, plan de mantenimiento, órdenes de trabajo y hoja de vida de cada activo.",
  },
  {
    icon: CalendarClock,
    titulo: "Vencimientos",
    texto: "Pólizas, contratos y certificados que vencen, detectados en los documentos y con recordatorios.",
  },
];

export function Landing() {
  return (
    <div className="min-h-dvh bg-background">
      <header className="bg-sidebar">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex size-8 items-center justify-center rounded-md bg-sidebar-primary text-sidebar-primary-foreground">
              <Building2 className="size-4.5" />
            </div>
            <span className="font-semibold tracking-tight text-white">PH Gestión</span>
          </div>
          <div className="flex items-center gap-1 sm:gap-2">
            <Button asChild size="lg" variant="ghost" className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-white">
              <Link href="/login">Portal de residentes</Link>
            </Button>
            <Button asChild size="lg" className="hidden bg-sidebar-primary text-sidebar-primary-foreground hover:bg-sidebar-primary/90 sm:inline-flex">
              <Link href="/descargar">Descargar</Link>
            </Button>
          </div>
        </div>
      </header>

      <main>
        <section className="bg-sidebar text-sidebar-foreground">
          <div className="mx-auto max-w-5xl px-4 pt-10 pb-16 sm:px-6 sm:pt-14 sm:pb-20">
            <p className="text-sm font-medium text-sidebar-muted">Administración de propiedad horizontal · Ley 675 de 2001</p>
            <h1 className="mt-3 max-w-2xl text-3xl leading-tight font-semibold text-white sm:text-4xl">
              La administración de su edificio o conjunto, en una sola plataforma.
            </h1>
            <p className="mt-4 max-w-2xl text-sidebar-muted">
              PH Gestión es un programa para Windows para administradores, consejos de administración, contadores y personal
              de copropiedades en Colombia. Reúne los documentos, la cartera, las asambleas y el mantenimiento, con un
              asistente de inteligencia artificial que responde citando los documentos oficiales. Los residentes tienen su
              propio portal desde el celular.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button asChild size="lg" className="h-10 bg-sidebar-primary px-4 text-sidebar-primary-foreground hover:bg-sidebar-primary/90">
                <a href={DESCARGA_WINDOWS}>
                  <Download className="size-4" />
                  Descargar para Windows
                </a>
              </Button>
              <Button asChild size="lg" variant="outline" className="h-10 border-sidebar-border bg-transparent px-4 text-white hover:bg-sidebar-accent hover:text-white">
                <a href={WHATSAPP_DEMO} target="_blank" rel="noopener noreferrer">
                  Solicitar una demostración
                </a>
              </Button>
            </div>
            <p className="mt-4 text-sm text-sidebar-muted">
              Windows 10 u 11 ·{" "}
              <Link href="/descargar" className="font-medium text-white underline-offset-4 hover:underline">
                Cómo instalarlo
              </Link>{" "}
              · ¿Es residente?{" "}
              <Link href="/login" className="font-medium text-white underline-offset-4 hover:underline">
                Entre a su portal
              </Link>
            </p>
          </div>
        </section>

        <section className="mx-auto max-w-5xl px-4 py-14 sm:px-6">
          <h2 className="text-xl font-semibold tracking-tight">Qué incluye</h2>
          <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {MODULOS.map(({ icon: Icon, titulo, texto }) => (
              <li key={titulo} className="rounded-lg border bg-card p-5">
                <div className="flex size-9 items-center justify-center rounded-md bg-primary/10 text-primary">
                  <Icon className="size-4.5" />
                </div>
                <p className="mt-3 font-medium">{titulo}</p>
                <p className="mt-1 text-sm text-muted-foreground">{texto}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="border-y bg-card">
          <div className="mx-auto grid max-w-5xl gap-10 px-4 py-14 sm:px-6 md:grid-cols-2">
            <div>
              <div className="flex items-center gap-2">
                <HardDrive className="size-5 text-primary" />
                <h2 className="text-xl font-semibold tracking-tight">Importar desde Google Drive</h2>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                La administración puede traer a PH Gestión documentos que ya tiene en su Google Drive (PDF, Documentos,
                Hojas de cálculo y Presentaciones de Google), en lugar de descargarlos y volver a subirlos.
              </p>
              <ul className="mt-4 space-y-2 text-sm leading-relaxed">
                <li className="flex gap-2">
                  <FolderInput className="mt-0.5 size-4 shrink-0 text-primary" />
                  <span>
                    La aplicación pide solo el permiso <strong>«ver y administrar los archivos de Google Drive que usted abra o
                    cree con esta app»</strong> (<code className="text-xs">drive.file</code>). Accede únicamente a los archivos
                    que usted elige en el selector de Google; nunca ve el resto de su Drive.
                  </span>
                </li>
                <li className="flex gap-2">
                  <FolderInput className="mt-0.5 size-4 shrink-0 text-primary" />
                  <span>
                    Los archivos elegidos se copian a la copropiedad en PH Gestión para consultarlos con el asistente. La
                    aplicación no modifica ni borra nada en su Drive.
                  </span>
                </li>
                <li className="flex gap-2">
                  <FolderInput className="mt-0.5 size-4 shrink-0 text-primary" />
                  <span>
                    El permiso de Google se usa solo durante la importación y no se guarda en nuestros servidores. Puede retirarlo cuando quiera
                    desde <a href="https://myaccount.google.com/permissions" className="text-primary underline-offset-4 hover:underline">su cuenta de Google</a>.
                  </span>
                </li>
              </ul>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <LockKeyhole className="size-5 text-primary" />
                <h2 className="text-xl font-semibold tracking-tight">Privacidad y seguridad</h2>
              </div>
              <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted-foreground">
                <li>Cada copropiedad está aislada de las demás y cada rol ve solo lo que le corresponde.</li>
                <li>Conexiones cifradas, contraseñas guardadas de forma irreversible y registro de auditoría de los cambios.</li>
                <li>Respaldo diario de la base de datos.</li>
                <li>Los datos no se venden ni se usan para publicidad, y la inteligencia artificial se usa en una modalidad en la que el proveedor no entrena sus modelos con ellos.</li>
              </ul>
              <p className="mt-4 text-sm">
                Todos los detalles están en la{" "}
                <Link href="/privacidad" className="font-medium text-primary underline-offset-4 hover:underline">
                  política de tratamiento de datos personales
                </Link>
                .
              </p>
            </div>
          </div>
        </section>
      </main>

      <footer className="mx-auto flex max-w-5xl flex-col gap-2 px-4 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>© {new Date().getFullYear()} PH Gestión · Bogotá, Colombia</p>
        <nav className="flex flex-wrap gap-x-5 gap-y-1">
          <Link href="/privacidad" className="hover:text-foreground">
            Política de privacidad
          </Link>
          <Link href="/descargar" className="hover:text-foreground">
            Descargar para Windows
          </Link>
          <a href={`mailto:${CORREO}`} className="hover:text-foreground">
            Contacto
          </a>
          <Link href="/login" className="hover:text-foreground">
            Portal de residentes
          </Link>
        </nav>
      </footer>
    </div>
  );
}
