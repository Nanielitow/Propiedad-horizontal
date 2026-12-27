# PH Gestión para Windows (app de escritorio)

## Qué es

`apps/desktop` es una app de [Electron](https://www.electronjs.org/) que abre **https://app.propiedadhorizontal.app** en su
propia ventana. No copia la plataforma: los datos, la lógica y las pantallas siguen viviendo en el servidor.

Por qué así y no una app que funcione sin internet:

- Varias personas (administración, contabilidad, consejo, residentes) trabajan sobre la **misma** copropiedad al mismo
  tiempo; la información tiene que estar en un servidor de todos modos.
- Cada despliegue de la web llega a la app sin reinstalar nada. Hay un solo código que mantener.
- La app sí aporta lo que esperan los usuarios de oficina: ícono en el escritorio y en el menú Inicio, ventana propia sin
  pestañas ni barra de direcciones, sesión recordada, «Guardar como» en las descargas, pantalla clara cuando no hay
  internet y actualizaciones automáticas del propio programa.

La página web es el punto de descarga: **/descargar** (enlazada desde la portada y desde el menú del usuario). Dentro de
la app esos enlaces se ocultan, y la portada comercial se salta (abre directo en «Iniciar sesión»).

## Cómo se comporta

| Situación | Qué hace la app |
|---|---|
| Enlaces de la plataforma | Se abren dentro de la app (los PDF, en una ventana con el visor integrado) |
| WhatsApp, correo, sitios externos | Se abren en el navegador / programa del sistema |
| Google (iniciar sesión, «Importar de Google Drive») | Ventana emergente dentro de la app; el agente de usuario no dice «Electron» porque Google rechaza los navegadores incrustados |
| Descargas (Excel, PDF, manual) | Pregunta dónde guardar (empieza en «Descargas») y luego muestra el archivo en su carpeta |
| Sin internet o servidor caído | Pantalla «No hay conexión» con reintento automático cada 15 s y al volver la red |
| Abrir el acceso directo con la app ya abierta | Trae la ventana existente al frente |
| Menú | Oculto; aparece con la tecla **Alt** (Recargar, zoom, Manual, Buscar actualizaciones, Acerca de) |

Seguridad: la página no tiene acceso a Node ni a archivos del computador (`contextIsolation`, `sandbox`, sin
`nodeIntegration`). El preload solo expone `window.phEscritorio = { plataforma: "windows" }`, y a la plataforma (nada más)
se le envía la cabecera `X-PH-Escritorio: <versión>`.

## Desarrollo

```bash
cd apps/desktop
npm install
npm start          # contra producción
npm run local      # contra http://localhost:3000 (npm run web:dev en la raíz)
npm run icono      # regenera build/icon.png y src/icon.png desde build/icon.svg
npm run dist       # instalador en dist/PH-Gestion-Setup.exe (sin publicar)
```

## Publicar una versión

1. Subir `version` en `apps/desktop/package.json` (p. ej. `1.0.1`) y hacer commit.
2. Crear y subir la etiqueta:
   ```bash
   git tag escritorio-v1.0.1
   git push origin escritorio-v1.0.1
   ```
3. El flujo `.github/workflows/escritorio.yml` compila en Windows y crea la versión en GitHub Releases con
   `PH-Gestion-Setup.exe`, `.blockmap` y `latest.yml`.

El instalador tiene **nombre fijo**, por eso `…/releases/latest/download/PH-Gestion-Setup.exe` (el botón de /descargar)
siempre entrega la última versión, y las apps instaladas buscan `latest.yml` en esa misma dirección al abrir y cada 6 h.
Si el usuario elige «Más tarde», la actualización se instala al cerrar la app.

Solo hace falta publicar versión cuando cambia **la app** (`apps/desktop`). Los cambios de la web no la necesitan.

## Firma de código (pendiente, opcional)

El instalador no está firmado. Por eso Windows SmartScreen muestra «Windows protegió su PC» la primera vez (la página
/descargar explica «Más información → Ejecutar de todas formas»). El aviso disminuye a medida que más personas lo
descargan, pero solo desaparece del todo con un certificado de firma de código:

- **Azure Trusted Signing / Artifact Signing**: la opción más barata (≈ US$10/mes), pero exige validar identidad y
  revisar si está disponible para personas naturales en Colombia.
- **Certificado OV/EV de una autoridad** (Sectigo, DigiCert, SSL.com…): ≈ US$200–500/año, hoy en token físico o en la nube.

Cuando haya certificado, se configura en `build.win` de `package.json` y en el flujo de GitHub (secretos), sin tocar el
código de la app.
