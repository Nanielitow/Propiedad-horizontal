"use client";

import { BotonSalir } from "@/components/auth/boton-salir";
import { DosPasosPanel } from "@/components/auth/dos-pasos";

/** El panel de la plataforma (crear y borrar copropiedades, descargar respaldos) exige verificación en dos pasos. */
export function ExigirDosPasos() {
  return (
    <div>
      <h2 className="text-2xl font-semibold tracking-tight">Proteja la cuenta del dueño</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Esta cuenta puede crear y eliminar copropiedades y descargar los respaldos de toda la base de datos. Para usar
        el panel de la plataforma, active la verificación en dos pasos.
      </p>
      <div className="mt-6">
        <DosPasosPanel onActivada={() => window.location.reload()} />
      </div>
      <BotonSalir variant="ghost" className="mt-6 w-full" />
    </div>
  );
}
