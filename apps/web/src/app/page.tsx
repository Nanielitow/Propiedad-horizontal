import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { Landing } from "@/components/landing/landing";
import { REFRESH_COOKIE } from "@/lib/config";
import { administradas } from "@/lib/destino";
import { getMe } from "@/lib/server-api";

export default async function Home() {
  const me = await getMe();
  if (me && administradas(me) >= 2) redirect("/mis-copropiedades");
  const first = me?.memberships[0];
  if (first) redirect(`/${first.tenant_slug}/search`);
  if (me?.user.is_platform_admin) redirect("/plataforma");
  if (me) redirect("/sin-acceso");
  if ((await cookies()).get(REFRESH_COOKIE)) redirect("/api/auth/refresh?next=/");
  // Sin sesión: página pública de presentación (también es la «página principal» que revisa Google)
  return <Landing />;
}
