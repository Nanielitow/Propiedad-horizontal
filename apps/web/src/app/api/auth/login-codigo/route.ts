import { reenviarCuenta } from "@/lib/auth-bff";

// Segundo paso del login (verificación en dos pasos): desafío + código. Si es correcto, abre la sesión.
export async function POST(request: Request) {
  return reenviarCuenta(request, "login/codigo", true);
}
