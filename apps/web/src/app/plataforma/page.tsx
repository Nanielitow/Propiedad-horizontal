import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import { notFound, redirect } from "next/navigation";

import { AuthShell } from "@/components/auth/auth-shell";
import { ExigirDosPasos } from "@/components/plataforma/exigir-dos-pasos";
import { PlataformaView } from "@/components/plataforma/plataforma-view";
import { REFRESH_COOKIE } from "@/lib/config";
import { CABECERA_ESCRITORIO, rutaUsarLaApp } from "@/lib/escritorio";
import { getMe } from "@/lib/server-api";

export const metadata: Metadata = { title: "Plataforma" };

export default async function Page() {
  const me = await getMe();
  if (!me) {
    if ((await cookies()).get(REFRESH_COOKIE)) redirect("/api/auth/refresh?next=/plataforma");
    redirect("/login?next=/plataforma");
  }
  if (!me.user.is_platform_admin) notFound();
  if (!(await headers()).get(CABECERA_ESCRITORIO)) redirect(rutaUsarLaApp("/plataforma"));
  // La API también lo exige (deps.require_platform_admin): aquí solo se muestra cómo activarla
  if (!me.user.dos_pasos) {
    return (
      <AuthShell>
        <ExigirDosPasos />
      </AuthShell>
    );
  }
  return <PlataformaView me={me} />;
}
