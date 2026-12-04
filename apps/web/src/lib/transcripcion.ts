import type { Job } from "@/lib/types";

// El audio se transcribe en partes de 10 minutos, de a 4 en paralelo. Mientras no termina
// ninguna, el tiempo se estima con lo que suele tardar una tanda.
const SEGUNDOS_POR_TANDA = 60;
const EN_PARALELO = 4;

export interface AvanceTranscripcion {
  /** 0 a 1 */
  fraccion: number;
  /** «2 de 5 partes», o vacío si el audio es de una sola parte */
  partes: string;
  /** «faltan ~3 min», «falta < 1 min», «terminando…» */
  restante: string;
}

interface Progreso {
  hechos: number;
  total: number;
  desde: string;
}

function leer(job: Job | null | undefined): Progreso | null {
  const p = job?.current_step === "transcribe" ? (job.result?.progreso as Progreso | undefined) : undefined;
  return p && p.total > 0 && typeof p.desde === "string" ? p : null;
}

export function avanceTranscripcion(job: Job | null | undefined, ahora = Date.now()): AvanceTranscripcion | null {
  const p = leer(job);
  if (!p) return null;
  const transcurrido = Math.max(0, (ahora - Date.parse(p.desde)) / 1000);
  // Las partes van por tandas de 4 en paralelo: lo que tardó una tanda predice las que faltan
  const tandas = Math.ceil(p.total / EN_PARALELO);
  const porTanda = p.hechos > 0 ? transcurrido / Math.ceil(p.hechos / EN_PARALELO) : SEGUNDOS_POR_TANDA;
  const estimado = Math.max(porTanda * tandas, 1);
  const fraccion = Math.min(0.97, Math.max(p.hechos / p.total, transcurrido / estimado));
  const faltan = estimado - transcurrido;
  const restante =
    p.hechos >= p.total || faltan <= 0
      ? "terminando…"
      : faltan < 60
        ? "falta < 1 min"
        : `faltan ~${Math.ceil(faltan / 60)} min`;
  const partes = p.total > 1 ? `${p.hechos} de ${p.total} partes` : "";
  return { fraccion, partes, restante };
}
