"use client";

import { AlertCircle, AudioLines, Check, Copy, Download, Search, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

import type { ViewerTarget } from "./viewer-context";

/** Debe coincidir con SEGMENT_SECONDS del backend (cada "página" = un tramo). */
const SEGMENT_SECONDS = 600;
const LINE = /^\[(\d{2}):(\d{2}):(\d{2})\]\s*([^:]{1,80}):\s*(.*)$/s;

interface Line {
  id: number;
  segment: number;
  seconds: number;
  clock: string;
  speaker: string;
  text: string;
  raw: string;
}

function parse(segments: { segment: number; text: string }[]): Line[] {
  const lines: Line[] = [];
  for (const seg of segments) {
    for (const raw of seg.text.split("\n\n")) {
      const m = LINE.exec(raw.trim());
      if (!m) continue;
      const [, h, mi, s, speaker, text] = m;
      lines.push({
        id: lines.length,
        segment: seg.segment,
        seconds: Number(h) * 3600 + Number(mi) * 60 + Number(s),
        clock: Number(h) > 0 ? `${h}:${mi}:${s}` : `${mi}:${s}`,
        speaker: speaker!.trim(),
        text: text!.trim(),
        raw,
      });
    }
  }
  return lines;
}

/** Línea citada: la primera cuyo texto aparece en el fragmento del buscador; si no, el inicio del tramo. */
function findTarget(lines: Line[], target: ViewerTarget): Line | undefined {
  if (target.seconds !== undefined) {
    // Minuto exacto (p. ej. desde la redacción del acta): la última frase que empieza antes
    const s = target.seconds;
    return lines.filter((l) => l.seconds <= s).at(-1) ?? lines[0];
  }
  const quote = target.highlight?.replace(/\s+/g, " ");
  const inSegment = lines.filter((l) => l.segment === target.page);
  if (quote) {
    const hit = inSegment.find((l) => l.text.length > 8 && quote.includes(l.text.slice(0, 60)));
    if (hit) return hit;
  }
  return inSegment[0];
}

// Colores sobrios y estables por hablante (mismo hablante = mismo color)
const SPEAKER_TONES = ["text-primary", "text-emerald-700 dark:text-emerald-400", "text-amber-700 dark:text-amber-400", "text-violet-700 dark:text-violet-400", "text-rose-700 dark:text-rose-400"];

export function AudioTranscript({
  tenantId,
  target,
  url,
  onClose,
}: {
  tenantId: string;
  target: ViewerTarget & { nonce: number };
  url: string;
  onClose: () => void;
}) {
  const [lines, setLines] = useState<Line[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState<number | null>(null);
  const [cited, setCited] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [copied, setCopied] = useState(false);
  const audioRef = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    let cancelled = false;
    setLines(null);
    setError(null);
    api<{ segment: number; text: string }[]>(`/tenants/${tenantId}/documents/${target.documentId}/transcript`)
      .then((segs) => !cancelled && setLines(parse(segs)))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [tenantId, target.documentId]);

  const speakers = useMemo(() => {
    const map = new Map<string, string>();
    for (const l of lines ?? []) if (!map.has(l.speaker)) map.set(l.speaker, SPEAKER_TONES[map.size % SPEAKER_TONES.length]!);
    return map;
  }, [lines]);

  // Cita del buscador (o apertura desde la lista): ir a esa línea sin reproducir
  useEffect(() => {
    if (!lines) return;
    const hit = findTarget(lines, target);
    const exacto = target.seconds !== undefined;
    setCited(target.highlight || exacto ? (hit?.id ?? null) : null); // solo se resalta si viene de una cita
    const seconds = target.seconds ?? hit?.seconds ?? (target.page - 1) * SEGMENT_SECONDS;
    if (audioRef.current && (exacto || hit || target.page > 1)) audioRef.current.currentTime = seconds;
    if (hit) requestAnimationFrame(() => document.getElementById(`linea-${hit.id}`)?.scrollIntoView({ block: "center" }));
  }, [lines, target]);

  function seek(line: Line) {
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = line.seconds;
    void audio.play();
  }

  function onTime() {
    const t = audioRef.current?.currentTime ?? 0;
    if (!lines?.length) return;
    let idx: number | null = null;
    for (const l of lines) {
      if (l.seconds <= t) idx = l.id;
      else break;
    }
    setCurrent(idx);
  }

  async function copy() {
    if (!lines) return;
    await navigator.clipboard.writeText(lines.map((l) => `[${l.clock}] ${l.speaker}: ${l.text}`).join("\n"));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  const q = query.trim().toLowerCase();
  const visible = q ? (lines ?? []).filter((l) => l.text.toLowerCase().includes(q) || l.speaker.toLowerCase().includes(q)) : lines;

  return (
    <div className="flex h-full min-h-0 flex-col bg-muted/60">
      <div className="flex items-center gap-2 border-b bg-card px-3 py-2.5">
        <AudioLines className="size-4 shrink-0 text-primary" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium" title={target.title}>
            {target.title}
          </p>
          <p className="text-xs text-muted-foreground">
            Transcripción automática{lines ? ` · ${lines.length} intervenciones` : ""}
          </p>
        </div>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon-sm" onClick={copy} disabled={!lines?.length} aria-label="Copiar transcripción">
              {copied ? <Check /> : <Copy />}
            </Button>
          </TooltipTrigger>
          <TooltipContent>{copied ? "Copiada" : "Copiar transcripción"}</TooltipContent>
        </Tooltip>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon-sm" asChild>
              <a href={url} target="_blank" rel="noreferrer" aria-label="Descargar el audio">
                <Download />
              </a>
            </Button>
          </TooltipTrigger>
          <TooltipContent>Descargar el audio</TooltipContent>
        </Tooltip>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon-sm" onClick={onClose} aria-label="Cerrar visor">
              <X />
            </Button>
          </TooltipTrigger>
          <TooltipContent>Cerrar visor</TooltipContent>
        </Tooltip>
      </div>

      <div className="space-y-2 border-b bg-card px-3 py-2.5">
        <audio ref={audioRef} src={url} controls preload="metadata" onTimeUpdate={onTime} className="h-9 w-full" />
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar en la transcripción…"
            aria-label="Buscar en la transcripción"
            className="h-8 pl-8 text-sm"
          />
        </div>
      </div>

      <p className="border-b bg-warning-soft px-3 py-1.5 text-xs text-warning">
        Borrador generado automáticamente: puede tener errores en nombres, cifras o en quién habla. Haga clic en una
        frase para escucharla.
      </p>

      <div className="min-h-0 flex-1 overflow-auto px-3 py-3">
        {error ? (
          <div className="mx-auto mt-10 flex max-w-xs flex-col items-center text-center text-sm text-muted-foreground">
            <AlertCircle className="mb-2 size-6 text-destructive" />
            {error}
          </div>
        ) : !visible ? (
          <div className="space-y-3">
            {Array.from({ length: 6 }, (_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        ) : visible.length === 0 ? (
          <p className="mt-10 text-center text-sm text-muted-foreground">
            {q ? "Ninguna frase coincide con la búsqueda." : "La transcripción está vacía."}
          </p>
        ) : (
          <ol className="space-y-1">
            {visible.map((l) => (
              <li key={l.id} id={`linea-${l.id}`}>
                <button
                  type="button"
                  onClick={() => seek(l)}
                  className={cn(
                    "flex w-full gap-3 rounded-md px-2.5 py-2 text-left text-sm transition-colors hover:bg-card",
                    current === l.id && "bg-card shadow-sm ring-1 ring-primary/30",
                    cited === l.id && current !== l.id && "bg-warning-soft",
                  )}
                >
                  <span className="mt-0.5 w-14 shrink-0 font-mono text-xs tabular-nums text-muted-foreground">{l.clock}</span>
                  <span className="min-w-0">
                    <span className={cn("block text-xs font-semibold", speakers.get(l.speaker))}>{l.speaker}</span>
                    <span className="text-foreground/90">{l.text}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
