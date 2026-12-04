"use client";

import { AlertTriangle, AudioLines, CheckCircle2, Headphones, Loader2, RotateCcw, Save, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import useSWR from "swr";

import { Campo, textareaClase } from "@/components/activos/comunes";
import { StatusCell } from "@/components/documents/status-cell";
import { UploadDialog } from "@/components/documents/upload-dialog";
import { useTenant } from "@/components/layout/tenant-context";
import { usePdfViewer } from "@/components/pdf-viewer/viewer-context";
import { campoClase, mensajeError, Seccion } from "@/components/recaudos/comunes";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, fetcher } from "@/lib/api";
import { type AsambleaDetalle, baseAsambleas } from "@/lib/asambleas";
import type { DocumentItem } from "@/lib/types";
import { cn } from "@/lib/utils";

interface PuntoRedaccion {
  punto_id: string;
  desarrollo: string;
  conclusion: string;
  inicio_segundos: number | null;
}

interface Redaccion {
  estado: "GENERANDO" | "LISTA" | "ERROR";
  error: string | null;
  grabacion_document_id: string;
  grabacion_titulo: string | null;
  puntos: PuntoRedaccion[];
  proposiciones: string | null;
  observaciones: string | null;
  avisos: string[];
  modelo: string | null;
  generada_at: string | null;
  editada_at: string | null;
  editable: boolean;
}

const reloj = (s: number) => {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
};

/** Borrador del acta redactado con IA desde la grabación (solo con la asamblea cerrada). */
export function RedaccionActa({ a, gestiona }: { a: AsambleaDetalle; gestiona: boolean }) {
  const { tenant } = useTenant();
  const clave = `${baseAsambleas(tenant.tenant_id)}/${a.id}/redaccion`;
  const { data: r, mutate, isLoading } = useSWR<Redaccion | null>(clave, fetcher, {
    refreshInterval: (d) => (d?.estado === "GENERANDO" ? 4000 : 0),
  });
  const [regenerar, setRegenerar] = useState(false);

  async function generar(grabacion: string) {
    try {
      const nueva = await api<Redaccion>(`${clave}/generar`, { method: "POST", json: { grabacion_document_id: grabacion } });
      void mutate(nueva, { revalidate: false });
      toast.success("Redactando el borrador del acta: suele tardar uno o dos minutos");
    } catch (err) {
      toast.error(mensajeError(err));
    }
  }

  const guardada = Boolean(a.acta_document_id);
  if (isLoading) return null;
  if (!r && (guardada || !gestiona)) return null; // nada que mostrar

  return (
    <Seccion
      titulo="Redacción del acta con IA"
      descripcion={
        guardada
          ? "El acta ya está en Documentos: esta redacción quedó fija."
          : "Desde la grabación de la asamblea, la IA redacta el desarrollo de cada punto. Revíselo antes de guardar el acta: las cifras de quórum y votaciones las pone el sistema."
      }
      acciones={
        r?.estado === "LISTA" &&
        r.editable && (
          <Button size="sm" variant="outline" onClick={() => setRegenerar(true)}>
            <RotateCcw className="size-4" /> Volver a generar
          </Button>
        )
      }
    >
      {!r ? (
        <ElegirGrabacion onGenerar={generar} />
      ) : r.estado === "GENERANDO" ? (
        <div className="flex items-center gap-3 px-4 py-6 text-sm">
          <Loader2 className="size-5 animate-spin text-primary" />
          <div>
            <p className="font-medium">Redactando el borrador del acta…</p>
            <p className="text-muted-foreground">
              Se está leyendo la transcripción de «{r.grabacion_titulo}». Puede salir de esta página; el borrador se guarda solo.
            </p>
          </div>
        </div>
      ) : r.estado === "ERROR" ? (
        <div className="space-y-3 px-4 py-4 text-sm">
          <p className="flex items-center gap-2 text-destructive">
            <AlertTriangle className="size-4" /> {r.error ?? "No se pudo generar el borrador"}
          </p>
          {gestiona && !guardada && (
            <Button size="sm" onClick={() => generar(r.grabacion_document_id)}>
              <RotateCcw className="size-4" /> Intentar de nuevo
            </Button>
          )}
        </div>
      ) : (
        <Editor key={`${r.generada_at}-${guardada}`} a={a} r={r} clave={clave} onGuardado={(n) => void mutate(n, { revalidate: false })} />
      )}

      <Dialog open={regenerar} onOpenChange={setRegenerar}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>¿Volver a generar el borrador?</DialogTitle>
            <DialogDescription>
              La IA redacta todo de nuevo desde la grabación y se pierden los cambios que haya hecho a mano.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRegenerar(false)}>
              Cancelar
            </Button>
            <Button
              onClick={() => {
                setRegenerar(false);
                if (r) void generar(r.grabacion_document_id);
              }}
            >
              <Sparkles className="size-4" /> Volver a generar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Seccion>
  );
}

// --- Paso 1: elegir (o subir) la grabación ------------------------------------------------------------

function ElegirGrabacion({ onGenerar }: { onGenerar: (id: string) => Promise<void> }) {
  const { tenant } = useTenant();
  const { data: docs, mutate } = useSWR<DocumentItem[]>(`/tenants/${tenant.tenant_id}/documents?limit=200`, fetcher, {
    // Mientras haya un audio transcribiéndose, se consulta cada pocos segundos
    refreshInterval: (d) => (d?.some((x) => x.mime_type?.startsWith("audio/") && x.status !== "READY" && x.status !== "FAILED") ? 3000 : 0),
  });
  const audios = useMemo(() => (docs ?? []).filter((d) => d.mime_type?.startsWith("audio/") && d.status !== "FAILED"), [docs]);
  const listos = audios.filter((d) => d.status === "READY");
  const enProceso = audios.filter((d) => d.status !== "READY");
  const [elegido, setElegido] = useState("");
  const [enviando, setEnviando] = useState(false);
  const valor = elegido || listos[0]?.id || "";

  return (
    <div className="space-y-4 px-4 py-4 text-sm">
      <ol className="list-decimal space-y-1 pl-5 text-muted-foreground">
        <li>Suba la grabación de la asamblea (mp3, m4a, wav…). Se transcribe sola en unos minutos.</li>
        <li>Elíjala aquí y genere el borrador.</li>
        <li>Revise y corrija el texto de cada punto; después guarde el acta en Documentos.</li>
      </ol>

      <div className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-64 flex-1 flex-col gap-1.5">
          <span className="font-medium">Grabación</span>
          {listos.length ? (
            <Select value={valor} onValueChange={setElegido}>
              <SelectTrigger className="w-full" aria-label="Grabación de la asamblea">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {listos.map((d) => (
                  <SelectItem key={d.id} value={d.id}>
                    {d.title}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : (
            <p className="rounded-md border border-dashed px-3 py-2 text-muted-foreground">
              {enProceso.length ? "Esperando a que termine la transcripción…" : "Aún no hay grabaciones subidas."}
            </p>
          )}
        </div>
        <UploadDialog onUploaded={() => void mutate()} defaultCategory="ACTAS" triggerLabel="Subir grabación" triggerVariant="outline" />
        <Button
          disabled={!valor || enviando}
          onClick={async () => {
            setEnviando(true);
            await onGenerar(valor);
            setEnviando(false);
          }}
        >
          {enviando ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />} Generar borrador
        </Button>
      </div>

      {enProceso.map((d) => (
        <div key={d.id} className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span className="text-muted-foreground">«{d.title}»</span>
          <StatusCell doc={d} />
        </div>
      ))}

      <p className="rounded-md bg-muted px-3 py-2 text-xs text-muted-foreground">
        La voz es un dato personal (Ley 1581 de 2012). Al iniciar la asamblea informe que se está grabando y para qué; por
        ejemplo: «Esta reunión se graba en audio únicamente como soporte para la elaboración del acta».
      </p>
    </div>
  );
}

// --- Paso 2: revisar y corregir ------------------------------------------------------------------------

function Editor({
  a,
  r,
  clave,
  onGuardado,
}: {
  a: AsambleaDetalle;
  r: Redaccion;
  clave: string;
  onGuardado: (r: Redaccion) => void;
}) {
  const visor = usePdfViewer();
  const [puntos, setPuntos] = useState<Record<string, PuntoRedaccion>>(() =>
    Object.fromEntries(r.puntos.map((p) => [p.punto_id, p])),
  );
  const [proposiciones, setProposiciones] = useState(r.proposiciones ?? "");
  const [observaciones, setObservaciones] = useState(r.observaciones ?? "");
  const [guardando, setGuardando] = useState(false);
  const [sucio, setSucio] = useState(false);
  const soloLectura = !r.editable;

  // Avisar antes de salir con cambios sin guardar
  useEffect(() => {
    if (!sucio) return;
    const h = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [sucio]);

  function cambiar(id: string, campo: "desarrollo" | "conclusion", valor: string) {
    setPuntos((prev) => ({
      ...prev,
      [id]: { ...(prev[id] ?? { punto_id: id, desarrollo: "", conclusion: "", inicio_segundos: null }), [campo]: valor },
    }));
    setSucio(true);
  }

  async function guardar() {
    setGuardando(true);
    try {
      const n = await api<Redaccion>(clave, {
        method: "PUT",
        json: {
          puntos: a.puntos_lista.map((p) => ({
            punto_id: p.id,
            desarrollo: puntos[p.id]?.desarrollo ?? "",
            conclusion: puntos[p.id]?.conclusion ?? "",
          })),
          proposiciones: proposiciones || null,
          observaciones: observaciones || null,
        },
      });
      setSucio(false);
      onGuardado(n);
      toast.success("Redacción guardada: ya aparece en el acta en PDF");
    } catch (err) {
      toast.error(mensajeError(err));
    } finally {
      setGuardando(false);
    }
  }

  function escuchar(segundos: number | null) {
    visor.open({
      documentId: r.grabacion_document_id,
      title: r.grabacion_titulo ?? "Grabación",
      page: segundos !== null ? Math.floor(segundos / 600) + 1 : 1,
      seconds: segundos ?? 0,
    });
  }

  return (
    <div className="space-y-4 px-4 py-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
        <button type="button" onClick={() => escuchar(null)} className="inline-flex items-center gap-1.5 hover:text-primary">
          <AudioLines className="size-3.5" /> {r.grabacion_titulo}
        </button>
        {r.editada_at ? (
          <span className="inline-flex items-center gap-1">
            <CheckCircle2 className="size-3.5 text-success" /> Revisado a mano
          </span>
        ) : (
          <span>Borrador automático sin revisar</span>
        )}
      </div>

      {r.avisos.length > 0 && (
        <div className="rounded-md border border-warning/40 bg-warning-soft px-3 py-2.5 text-sm text-warning">
          <p className="mb-1 flex items-center gap-1.5 font-medium">
            <AlertTriangle className="size-4" /> Para revisar escuchando el audio
          </p>
          <ul className="list-disc space-y-0.5 pl-5">
            {r.avisos.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
        </div>
      )}

      <ol className="space-y-5">
        {a.puntos_lista.map((p) => {
          const t = puntos[p.id];
          return (
            <li key={p.id} className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold">
                  {p.orden}. {p.titulo}
                  {p.tipo === "VOTACION" && p.aprobado !== null && (
                    <span className={cn("ml-2 text-xs font-medium", p.aprobado ? "text-success" : "text-destructive")}>
                      {p.aprobado ? "Aprobado" : "No aprobado"} (resultado oficial)
                    </span>
                  )}
                </p>
                {t?.inicio_segundos != null && (
                  <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => escuchar(t.inicio_segundos)}>
                    <Headphones className="size-3.5" /> Escuchar desde {reloj(t.inicio_segundos)}
                  </Button>
                )}
              </div>
              <Campo label="Desarrollo" ayuda="Cada línea es un párrafo en el acta.">
                <textarea
                  className={cn(textareaClase(), "min-h-28")}
                  value={t?.desarrollo ?? ""}
                  onChange={(e) => cambiar(p.id, "desarrollo", e.target.value)}
                  readOnly={soloLectura}
                  placeholder="No se encontró este punto en la grabación: redáctelo a mano."
                />
              </Campo>
              <Campo label="Conclusión">
                <Input
                  className={campoClase()}
                  value={t?.conclusion ?? ""}
                  onChange={(e) => cambiar(p.id, "conclusion", e.target.value)}
                  readOnly={soloLectura}
                  placeholder={p.tipo === "VOTACION" ? "Ej.: Se aprobó el presupuesto 2027." : "Opcional"}
                />
              </Campo>
            </li>
          );
        })}
      </ol>

      <Campo label="Proposiciones y varios" ayuda="Temas tratados fuera del orden del día.">
        <textarea
          className={textareaClase()}
          value={proposiciones}
          onChange={(e) => {
            setProposiciones(e.target.value);
            setSucio(true);
          }}
          readOnly={soloLectura}
        />
      </Campo>
      <Campo label="Otras observaciones" ayuda="Se suman a las observaciones registradas al cerrar la asamblea.">
        <textarea
          className={textareaClase()}
          value={observaciones}
          onChange={(e) => {
            setObservaciones(e.target.value);
            setSucio(true);
          }}
          readOnly={soloLectura}
        />
      </Campo>

      {!soloLectura && (
        <div className="sticky bottom-0 -mx-4 flex items-center justify-end gap-3 border-t bg-card/95 px-4 py-3 backdrop-blur">
          {sucio && <span className="text-xs text-muted-foreground">Cambios sin guardar</span>}
          <Button onClick={guardar} disabled={guardando || (!sucio && Boolean(r.editada_at))}>
            {guardando ? <Loader2 className="size-4 animate-spin" /> : <Save className="size-4" />} Guardar redacción
          </Button>
        </div>
      )}
    </div>
  );
}
