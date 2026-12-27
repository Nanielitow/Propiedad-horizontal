import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { ConsolidadoView } from "@/components/consolidado/consolidado-view";
import { REFRESH_COOKIE } from "@/lib/config";
import { CABECERA_ESCRITORIO, rutaUsarLaApp } from "@/lib/escritorio";
import { getMe } from "@/lib/server-api";

export const metadata: Metadata = { title: "Mis copropiedades" };

export default async function Page() {
  const me = await getMe();
  if (!me) {
    if ((await cookies()).get(REFRESH_COOKIE)) redirect("/api/auth/refresh?next=/mis-copropiedades");
    redirect("/login?next=/mis-copropiedades");
  }
  // Solo la ve quien administra dos o más copropiedades: es personal, usa la app de Windows
  if (!(await headers()).get(CABECERA_ESCRITORIO)) redirect(rutaUsarLaApp("/mis-copropiedades"));
  return <ConsolidadoView me={me} />;
}
