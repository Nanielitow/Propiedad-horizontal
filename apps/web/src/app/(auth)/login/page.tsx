import { Download } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/auth/login-form";
import { SoloNavegador } from "@/components/escritorio/solo-navegador";

export const metadata: Metadata = { title: "Iniciar sesión" };

export default function LoginPage() {
  return (
    <AuthShell>
      <Suspense>
        <LoginForm />
      </Suspense>
      {/* En el navegador entran los residentes; el equipo de la copropiedad usa la app (lib/escritorio.ts) */}
      <SoloNavegador>
        <p className="mt-6 flex items-start gap-2 rounded-md border bg-muted/40 p-3 text-xs leading-relaxed text-muted-foreground">
          <Download className="mt-0.5 size-3.5 shrink-0" />
          <span>
            ¿Trabaja en la administración, la contabilidad, la recepción o el consejo? Use la{" "}
            <Link href="/descargar" className="font-medium text-primary underline-offset-4 hover:underline">
              app de PH Gestión para Windows
            </Link>
            .
          </span>
        </p>
      </SoloNavegador>
    </AuthShell>
  );
}
