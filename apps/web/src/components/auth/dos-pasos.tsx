"use client";

import { AlertCircle, Check, Copy, Download, KeyRound, Loader2, ShieldCheck, ShieldOff } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";

// Verificación en dos pasos (TOTP): activar con una app autenticadora, códigos de respaldo y desactivar.

interface Estado {
  activa: boolean;
  obligatoria: boolean;
  codigos_restantes: number;
}
interface Iniciado {
  secreto: string;
  uri: string;
  qr_svg: string;
}

type Paso =
  | { tipo: "cargando" }
  | { tipo: "inactiva" }
  | { tipo: "escanear"; datos: Iniciado }
  | { tipo: "codigos"; codigos: string[]; nuevos: boolean }
  | { tipo: "activa"; estado: Estado }
  | { tipo: "confirmar"; accion: "codigos" | "desactivar"; estado: Estado };

function Aviso({ children }: { children: React.ReactNode }) {
  return (
    <div role="alert" className="flex gap-2 rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2.5 text-sm text-destructive">
      <AlertCircle className="mt-0.5 size-4 shrink-0" />
      {children}
    </div>
  );
}

function CampoCodigo({ id, value, onChange }: { id: string; value: string; onChange: (v: string) => void }) {
  return (
    <Input
      id={id}
      autoComplete="one-time-code"
      inputMode="numeric"
      placeholder="123456"
      maxLength={12}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="h-10 text-center font-mono text-lg tracking-[0.3em]"
    />
  );
}

/** Panel completo. `onActivada`: p. ej. recargar el panel de la plataforma cuando era obligatoria. */
export function DosPasosPanel({ onActivada }: { onActivada?: () => void }) {
  const [paso, setPaso] = useState<Paso>({ tipo: "cargando" });
  const [clave, setClave] = useState("");
  const [codigo, setCodigo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [guardados, setGuardados] = useState(false);

  const cargar = useCallback(async () => {
    try {
      const e = await api<Estado>("/auth/dos-pasos");
      setPaso(e.activa ? { tipo: "activa", estado: e } : { tipo: "inactiva" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo consultar el estado.");
      setPaso({ tipo: "inactiva" });
    }
  }, []);

  useEffect(() => {
    void cargar();
  }, [cargar]);

  async function ejecutar(fn: () => Promise<void>) {
    setError(null);
    setEnviando(true);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ocurrió un error.");
    } finally {
      setEnviando(false);
    }
  }

  const limpiar = () => {
    setClave("");
    setCodigo("");
    setError(null);
  };

  if (paso.tipo === "cargando") {
    return (
      <div className="flex justify-center py-8">
        <Loader2 className="size-5 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (paso.tipo === "inactiva") {
    return (
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void ejecutar(async () => {
            const datos = await api<Iniciado>("/auth/dos-pasos/iniciar", { method: "POST", json: { password: clave } });
            limpiar();
            setPaso({ tipo: "escanear", datos });
          });
        }}
      >
        <p className="text-sm text-muted-foreground">
          Además de la contraseña, al ingresar se le pedirá un código de 6 dígitos que genera una app en su celular. Así,
          aunque alguien conozca su contraseña, no podrá entrar sin su teléfono.
        </p>
        <p className="text-sm text-muted-foreground">
          Necesita una app autenticadora gratuita: <strong>Google Authenticator</strong>, Microsoft Authenticator o
          similar.
        </p>
        {error && <Aviso>{error}</Aviso>}
        <div className="space-y-1.5">
          <Label htmlFor="dp-clave">Para empezar, confirme su contraseña</Label>
          <Input
            id="dp-clave"
            type="password"
            autoComplete="current-password"
            value={clave}
            onChange={(e) => setClave(e.target.value)}
            className="h-10"
          />
        </div>
        <Button type="submit" className="h-10 w-full" disabled={enviando || !clave}>
          {enviando && <Loader2 className="size-4 animate-spin" />}
          Continuar
        </Button>
      </form>
    );
  }

  if (paso.tipo === "escanear") {
    const { datos } = paso;
    const grupos = datos.secreto.match(/.{1,4}/g)?.join(" ") ?? datos.secreto;
    return (
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void ejecutar(async () => {
            const r = await api<{ codigos: string[] }>("/auth/dos-pasos/activar", {
              method: "POST",
              json: { codigo: codigo.trim() },
            });
            limpiar();
            setGuardados(false);
            setPaso({ tipo: "codigos", codigos: r.codigos, nuevos: false });
          });
        }}
      >
        <ol className="list-decimal space-y-1 pl-5 text-sm text-muted-foreground">
          <li>En la app autenticadora, toque «+» o «Agregar cuenta» y elija «Escanear código QR».</li>
          <li>Escanee este código con la cámara del celular.</li>
          <li>Escriba el código de 6 dígitos que aparece en la app para «PH Gestión».</li>
        </ol>
        <div className="flex justify-center">
          {/* SVG generado por la API (segno); como <img> no puede ejecutar nada */}
          <img
            src={`data:image/svg+xml;utf8,${encodeURIComponent(datos.qr_svg)}`}
            alt="Código QR para la app autenticadora"
            className="size-48 rounded-md border bg-white p-1"
          />
        </div>
        <details className="rounded-md border bg-muted/40 px-3 py-2 text-sm">
          <summary className="cursor-pointer text-muted-foreground">¿No puede escanear? Escriba esta clave en la app</summary>
          <p className="mt-2 font-mono text-sm break-all select-all">{grupos}</p>
          <p className="mt-1 text-xs text-muted-foreground">Tipo: basada en el tiempo (TOTP).</p>
        </details>
        {error && <Aviso>{error}</Aviso>}
        <div className="space-y-1.5">
          <Label htmlFor="dp-codigo">Código de la app</Label>
          <CampoCodigo id="dp-codigo" value={codigo} onChange={setCodigo} />
        </div>
        <Button type="submit" className="h-10 w-full" disabled={enviando || codigo.replace(/\D/g, "").length !== 6}>
          {enviando && <Loader2 className="size-4 animate-spin" />}
          Activar
        </Button>
      </form>
    );
  }

  if (paso.tipo === "codigos") {
    const texto = `Códigos de respaldo de PH Gestión\nCada código sirve una sola vez, si pierde el celular.\n\n${paso.codigos.join("\n")}\n`;
    return (
      <div className="space-y-4">
        {!paso.nuevos && (
          <div className="flex gap-2 rounded-md border border-success/30 bg-success-soft px-3 py-2.5 text-sm text-success">
            <ShieldCheck className="mt-0.5 size-4 shrink-0" />
            La verificación en dos pasos quedó activa.
          </div>
        )}
        <p className="text-sm">
          <strong>Guarde estos códigos de respaldo</strong> en un lugar seguro (por ejemplo, su gestor de contraseñas).
          Si pierde o cambia el celular, cada uno le permite entrar <strong>una sola vez</strong>. No se volverán a
          mostrar.
        </p>
        <ul className="grid grid-cols-2 gap-2 rounded-md border bg-muted/40 p-3 font-mono text-sm">
          {paso.codigos.map((c) => (
            <li key={c} className="text-center select-all">
              {c}
            </li>
          ))}
        </ul>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            className="flex-1"
            onClick={() => {
              void navigator.clipboard.writeText(texto).then(() => toast.success("Códigos copiados"));
            }}
          >
            <Copy className="size-4" />
            Copiar
          </Button>
          <Button
            type="button"
            variant="outline"
            className="flex-1"
            onClick={() => {
              const url = URL.createObjectURL(new Blob([texto], { type: "text/plain;charset=utf-8" }));
              const a = Object.assign(document.createElement("a"), { href: url, download: "codigos-respaldo-ph-gestion.txt" });
              a.click();
              URL.revokeObjectURL(url);
            }}
          >
            <Download className="size-4" />
            Descargar
          </Button>
        </div>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-0.5" checked={guardados} onChange={(e) => setGuardados(e.target.checked)} />
          Ya guardé los códigos en un lugar seguro
        </label>
        <Button
          type="button"
          className="h-10 w-full"
          disabled={!guardados}
          onClick={() => {
            if (!paso.nuevos) onActivada?.();
            setPaso({ tipo: "cargando" });
            void cargar();
          }}
        >
          <Check className="size-4" />
          Listo
        </Button>
      </div>
    );
  }

  if (paso.tipo === "confirmar") {
    const desactivar = paso.accion === "desactivar";
    return (
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void ejecutar(async () => {
            const json = { password: clave, codigo: codigo.trim() };
            if (desactivar) {
              await api("/auth/dos-pasos/desactivar", { method: "POST", json });
              limpiar();
              toast.success("Verificación en dos pasos desactivada");
              setPaso({ tipo: "inactiva" });
            } else {
              const r = await api<{ codigos: string[] }>("/auth/dos-pasos/codigos", { method: "POST", json });
              limpiar();
              setGuardados(false);
              setPaso({ tipo: "codigos", codigos: r.codigos, nuevos: true });
            }
          });
        }}
      >
        <p className="text-sm text-muted-foreground">
          {desactivar
            ? "Al desactivarla, para ingresar bastará la contraseña. Confirme con su contraseña y un código."
            : "Los códigos de respaldo anteriores dejarán de servir. Confirme con su contraseña y un código."}
        </p>
        {error && <Aviso>{error}</Aviso>}
        <div className="space-y-1.5">
          <Label htmlFor="dp-clave2">Contraseña</Label>
          <Input id="dp-clave2" type="password" autoComplete="current-password" value={clave} onChange={(e) => setClave(e.target.value)} className="h-10" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="dp-codigo2">Código de la app (o uno de respaldo)</Label>
          <CampoCodigo id="dp-codigo2" value={codigo} onChange={setCodigo} />
        </div>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            className="h-10 flex-1"
            onClick={() => {
              limpiar();
              setPaso({ tipo: "activa", estado: paso.estado });
            }}
          >
            Cancelar
          </Button>
          <Button type="submit" variant={desactivar ? "destructive" : "default"} className="h-10 flex-1" disabled={enviando || !clave || codigo.trim().length < 6}>
            {enviando && <Loader2 className="size-4 animate-spin" />}
            {desactivar ? "Desactivar" : "Generar códigos"}
          </Button>
        </div>
      </form>
    );
  }

  const { estado } = paso;
  return (
    <div className="space-y-4">
      <div className="flex gap-2 rounded-md border border-success/30 bg-success-soft px-3 py-2.5 text-sm text-success">
        <ShieldCheck className="mt-0.5 size-4 shrink-0" />
        Activa: al ingresar se le pide el código de su app autenticadora.
      </div>
      <p className="text-sm text-muted-foreground">
        Le quedan <strong className="text-foreground">{estado.codigos_restantes}</strong> códigos de respaldo sin usar.
        {estado.codigos_restantes <= 3 && " Conviene generar códigos nuevos."}
      </p>
      {estado.obligatoria && (
        <p className="text-sm text-muted-foreground">Para la cuenta del dueño de la plataforma es obligatoria.</p>
      )}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button type="button" variant="outline" className="flex-1" onClick={() => setPaso({ tipo: "confirmar", accion: "codigos", estado })}>
          <KeyRound className="size-4" />
          Códigos de respaldo nuevos
        </Button>
        {!estado.obligatoria && (
          <Button type="button" variant="destructive" className="flex-1" onClick={() => setPaso({ tipo: "confirmar", accion: "desactivar", estado })}>
            <ShieldOff className="size-4" />
            Desactivar
          </Button>
        )}
      </div>
    </div>
  );
}

export function DosPasosDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Verificación en dos pasos</DialogTitle>
          <DialogDescription>Protege su cuenta aunque alguien conozca su contraseña.</DialogDescription>
        </DialogHeader>
        {/* Se monta solo al abrir: siempre empieza desde el estado real */}
        {open && <DosPasosPanel />}
      </DialogContent>
    </Dialog>
  );
}
