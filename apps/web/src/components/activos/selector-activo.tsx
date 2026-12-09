"use client";

import { Plus } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";

import { useTenant } from "@/components/layout/tenant-context";
import { campoClase } from "@/components/recaudos/comunes";
import { Button } from "@/components/ui/button";
import { type ActivosPagina, baseActivos, puedeActivos } from "@/lib/activos";
import { fetcher } from "@/lib/api";
import { cn } from "@/lib/utils";

import { Campo, useRefrescarActivos } from "./comunes";
import { ActivoFormDialog } from "./formularios-activo";

/** Elegir el equipo en un formulario. Si la copropiedad aún no tiene activos, lo explica y (al administrador)
 *  le permite registrar el primero ahí mismo, en vez de mostrar una lista vacía sin salida. */
export function SelectorActivo({
  valor,
  onCambio,
  className,
}: {
  valor: string;
  onCambio: (id: string) => void;
  className?: string;
}) {
  const { tenant } = useTenant();
  const { data, error, mutate } = useSWR<ActivosPagina>(`${baseActivos(tenant.tenant_id)}?page_size=100`, fetcher);
  const refrescar = useRefrescarActivos();
  const [nuevo, setNuevo] = useState(false);
  const vacio = data?.items.length === 0;

  return (
    <div className={cn("space-y-2", className)}>
      {!vacio && (
        <Campo label="Activo">
          <select value={valor} onChange={(e) => onCambio(e.target.value)} disabled={!data} className={campoClase()}>
            <option value="">{data || error ? "Seleccione…" : "Cargando…"}</option>
            {data?.items.map((a) => (
              <option key={a.id} value={a.id}>
                {a.codigo_interno} · {a.nombre}
              </option>
            ))}
          </select>
        </Campo>
      )}
      {error && !data && (
        <p role="alert" className="flex flex-wrap items-center gap-2 text-sm text-destructive">
          No se pudo cargar la lista de activos.
          <Button type="button" variant="outline" size="sm" onClick={() => void mutate()}>
            Reintentar
          </Button>
        </p>
      )}
      {vacio && (
        <div className="space-y-2 rounded-md border bg-muted/40 p-3 text-sm">
          <p className="font-medium">Esta copropiedad todavía no tiene activos registrados</p>
          <p className="text-muted-foreground">
            Primero hay que registrar el equipo o la zona (ascensor, bomba, portón, cubierta…).{" "}
            {!puedeActivos(tenant.role, "crearActivo") && "Pídale al administrador que lo registre en Mantenimiento → Activos."}
          </p>
          {puedeActivos(tenant.role, "crearActivo") && (
            <Button type="button" variant="outline" size="sm" onClick={() => setNuevo(true)}>
              <Plus className="size-4" /> Registrar activo
            </Button>
          )}
        </div>
      )}
      <ActivoFormDialog
        tenantId={tenant.tenant_id}
        abierto={nuevo}
        onCambio={setNuevo}
        onGuardado={(a) => {
          onCambio(a.id);
          void refrescar(tenant.tenant_id);
        }}
      />
    </div>
  );
}
