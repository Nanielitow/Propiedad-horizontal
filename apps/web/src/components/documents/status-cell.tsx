"use client";

import { AlertCircle, CheckCircle2, CircleDashed, Loader2 } from "lucide-react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { STATUS, STEP_LABEL } from "@/lib/labels";
import { avanceTranscripcion } from "@/lib/transcripcion";
import type { DocumentItem } from "@/lib/types";

// "transcribe" (audios) ocupa el lugar de "extract"/"ocr"
const STEP_ORDER = ["download", "extract", "ocr", "chunking", "embedding", "saving", "done"];
const STEP_ALIAS: Record<string, string> = { transcribe: "ocr" };

export function StatusCell({ doc }: { doc: DocumentItem }) {
  const { status, job } = doc;

  if (status === "READY") {
    return (
      <span className="inline-flex items-center gap-1.5 text-sm text-success">
        <CheckCircle2 className="size-4" /> {STATUS.READY.label}
      </span>
    );
  }

  if (status === "FAILED") {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <span className="inline-flex cursor-help items-center gap-1.5 text-sm text-destructive">
            <AlertCircle className="size-4" /> {STATUS.FAILED.label}
          </span>
        </TooltipTrigger>
        <TooltipContent className="max-w-xs">{doc.error_message ?? job?.error ?? "Error desconocido"}</TooltipContent>
      </Tooltip>
    );
  }

  if (status === "QUEUED" || status === "PROCESSING") {
    const step = job?.current_step ?? null;
    const retrying = job?.status === "RETRYING";
    const index = step ? STEP_ORDER.indexOf(STEP_ALIAS[step] ?? step) : -1;
    // En un audio casi todo el tiempo se va en transcribir: esa etapa recorre del 10 % al 85 % de la barra
    const avance = avanceTranscripcion(job);
    const percent = avance
      ? Math.round(10 + avance.fraccion * 75)
      : status === "QUEUED" || index < 0
        ? 5
        : Math.round(((index + 1) / STEP_ORDER.length) * 100);
    return (
      <div className="w-48">
        <span className="inline-flex items-center gap-1.5 text-sm text-primary">
          <Loader2 className="size-3.5 animate-spin" />
          {retrying
            ? `Reintentando (intento ${job.attempts + 1})`
            : status === "QUEUED"
              ? "En cola…"
              : (STEP_LABEL[step ?? ""] ?? "Procesando…")}
        </span>
        <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-secondary">
          <div className="h-full rounded-full bg-primary transition-all duration-700" style={{ width: `${percent}%` }} />
        </div>
        {avance && !retrying && <DetalleAvance texto={[avance.partes, avance.restante].filter(Boolean).join(" · ")} />}
      </div>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
      <CircleDashed className="size-4" /> {STATUS.UPLOADED.label}
    </span>
  );
}

function DetalleAvance({ texto }: { texto: string }) {
  const frase = texto.charAt(0).toUpperCase() + texto.slice(1);
  return (
    <p className="mt-1 truncate text-xs text-muted-foreground" title={frase}>
      {frase}
    </p>
  );
}
