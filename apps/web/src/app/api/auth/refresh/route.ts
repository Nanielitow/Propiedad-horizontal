// Renovación para navegaciones de página: los Server Components no pueden escribir
// cookies, así que cuando el token de acceso venció, el layout redirige aquí; este
// route handler renueva la sesión y devuelve al usuario a donde iba.
import { cookies } from "next/headers";
import type { NextRequest } from "next/server";

import { refreshSession } from "@/lib/session";

export async function GET(request: NextRequest) {
  const raw = request.nextUrl.searchParams.get("next") ?? "/";
  const next = raw.startsWith("/") && !raw.startsWith("//") ? raw : "/"; // evita redirecciones abiertas
  let token: string | null;
  try {
    token = await refreshSession(await cookies());
  } catch {
    return new Response("El servidor no está disponible en este momento. Espere unos segundos y recargue la página.", {
      status: 503,
      headers: { "content-type": "text/plain; charset=utf-8", "retry-after": "10" },
    });
  }
  const target = token ? next : `/login?expired=1&next=${encodeURIComponent(next)}`;
  // Location relativa a propósito: en el contenedor, request.url es https://0.0.0.0:3000 y no el dominio público
  return new Response(null, { status: 307, headers: { location: target, "cache-control": "no-store" } });
}
