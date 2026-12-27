// PH Gestión para Windows.
//
// La app de escritorio NO duplica la plataforma: abre app.propiedadhorizontal.app en su propia ventana. Así los datos
// siguen en el servidor (varias personas trabajan sobre la misma copropiedad), cada despliegue web llega solo a la app
// y no hay dos versiones del código que mantener. Lo que sí aporta la app: icono en el escritorio y en el menú Inicio,
// ventana propia sin pestañas ni barra de direcciones, sesión recordada, descargas con «Guardar como», pantalla clara
// cuando no hay internet y actualizaciones automáticas del propio programa.
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { app, BrowserWindow, Menu, dialog, session, shell } = require("electron");

// --url=http://localhost:3000 sirve para probar contra el entorno de desarrollo (npm run local)
const argUrl = process.argv.find((a) => a.startsWith("--url="));
const APP_URL = new URL(argUrl ? argUrl.slice(6) : "https://app.propiedadhorizontal.app");
const COLOR_FONDO = "#172437"; // azul marino del menú lateral: evita el destello blanco al abrir

// Google: inicio de sesión y selector de «Importar de Google Drive». Se abren dentro de la app (en una ventana
// emergente) porque el selector necesita comunicarse con la ventana que lo abrió.
const HOSTS_GOOGLE = ["accounts.google.com", "docs.google.com", "drive.google.com", "content.googleapis.com"];

function esDeLaApp(url) {
  try {
    return new URL(url).origin === APP_URL.origin;
  } catch {
    return false;
  }
}

function esDeGoogle(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" && HOSTS_GOOGLE.includes(u.hostname);
  } catch {
    return false;
  }
}

// Todo lo demás (WhatsApp, correos, enlaces externos) va al navegador o al programa del sistema
function abrirFuera(url) {
  try {
    const { protocol } = new URL(url);
    if (["https:", "http:", "mailto:", "tel:"].includes(protocol)) shell.openExternal(url);
  } catch {
    /* URL inválida: se ignora */
  }
}

// --- Enlaces phgestion:// («Abrir en la app» desde el navegador) ---------------------------------------------------
// El personal usa la plataforma solo desde la app; si abre un enlace en el navegador (p. ej. desde un correo), la web
// le ofrece phgestion://abrir?ruta=/los-pinos/deadlines y Windows lo entrega aquí. Solo se aceptan rutas internas.

const PROTOCOLO = "phgestion";

function rutaDesdeArgumentos(argv) {
  const enlace = argv.find((a) => a.startsWith(`${PROTOCOLO}://`));
  if (!enlace) return null;
  try {
    const ruta = new URL(enlace).searchParams.get("ruta") || "/";
    return ruta.startsWith("/") && !ruta.startsWith("//") ? ruta : "/";
  } catch {
    return "/";
  }
}

// --- Una sola instancia: abrir el acceso directo otra vez trae la ventana existente al frente -----------------------

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", (_e, argv) => {
    const v = ventanaPrincipal;
    if (!v) return;
    const ruta = rutaDesdeArgumentos(argv);
    if (ruta) v.loadURL(new URL(ruta, APP_URL).href);
    if (v.isMinimized()) v.restore();
    v.focus();
  });
}

// --- Tamaño y posición de la ventana recordados entre usos ---------------------------------------------------------

const archivoVentana = () => path.join(app.getPath("userData"), "ventana.json");

function leerEstado() {
  try {
    return JSON.parse(fs.readFileSync(archivoVentana(), "utf8"));
  } catch {
    return { width: 1366, height: 860, maximizada: true };
  }
}

function guardarEstado(v) {
  try {
    const estado = { ...v.getNormalBounds(), maximizada: v.isMaximized() };
    fs.writeFileSync(archivoVentana(), JSON.stringify(estado));
  } catch {
    /* no es grave perder el tamaño */
  }
}

// --- Reglas de seguridad para TODAS las ventanas (la principal y las emergentes) -----------------------------------

app.on("web-contents-created", (_e, contents) => {
  // Navegar dentro de la misma ventana: solo la plataforma (y Google en sus ventanas emergentes)
  contents.on("will-navigate", (event, url) => {
    if (esDeLaApp(url) || esDeGoogle(url) || url.startsWith("file:")) return;
    event.preventDefault();
    abrirFuera(url);
  });

  // Ventanas nuevas (target="_blank", window.open)
  contents.setWindowOpenHandler(({ url }) => {
    // Paz y salvo, PDF y demás documentos de la propia plataforma. "about:blank" es la pestaña que la app abre antes
    // de saber la dirección final del PDF (los navegadores bloquean ventanas abiertas después de esperar).
    if (esDeLaApp(url) || url === "about:blank") {
      return { action: "allow", overrideBrowserWindowOptions: opcionesVentana({ width: 1100, height: 800 }) };
    }
    if (esDeGoogle(url)) {
      return { action: "allow", overrideBrowserWindowOptions: opcionesVentana({ width: 520, height: 680 }) };
    }
    abrirFuera(url);
    return { action: "deny" };
  });
});

function opcionesVentana(extra = {}) {
  return {
    backgroundColor: COLOR_FONDO,
    autoHideMenuBar: true,
    icon: path.join(__dirname, "icon.png"),
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      spellcheck: true,
      plugins: true, // visor de PDF integrado de Chromium
    },
    ...extra,
  };
}

// --- Ventana principal ---------------------------------------------------------------------------------------------

let ventanaPrincipal = null;

function pantallaSinConexion(v, motivo) {
  const offline = path.join(__dirname, "sin-conexion.html");
  v.loadFile(offline, { query: { url: APP_URL.href, motivo: String(motivo) } });
}

function crearVentana() {
  const estado = leerEstado();
  const v = new BrowserWindow(
    opcionesVentana({
      title: "PH Gestión",
      width: estado.width,
      height: estado.height,
      x: estado.x,
      y: estado.y,
      minWidth: 900,
      minHeight: 600,
      show: false,
    }),
  );
  ventanaPrincipal = v;
  if (estado.maximizada) v.maximize();
  v.once("ready-to-show", () => v.show());
  v.on("close", () => guardarEstado(v));
  v.on("closed", () => (ventanaPrincipal = null));

  // Sin internet o servidor caído: en vez de la página de error de Chromium, una pantalla con «Reintentar»
  v.webContents.on("did-fail-load", (_e, codigo, _desc, url, esPrincipal) => {
    if (!esPrincipal || codigo === -3 /* navegación cancelada: normal */) return;
    if (esDeLaApp(url)) pantallaSinConexion(v, codigo);
  });

  // Botones «atrás» y «adelante» del mouse
  v.on("app-command", (_e, cmd) => {
    if (cmd === "browser-backward" && v.webContents.navigationHistory.canGoBack()) v.webContents.navigationHistory.goBack();
    if (cmd === "browser-forward" && v.webContents.navigationHistory.canGoForward()) v.webContents.navigationHistory.goForward();
  });

  const ruta = rutaDesdeArgumentos(process.argv);
  v.loadURL(ruta ? new URL(ruta, APP_URL).href : APP_URL.href);
  return v;
}

// --- Descargas: siempre preguntar dónde guardar, empezando en «Descargas» -----------------------------------------

function configurarDescargas() {
  session.defaultSession.on("will-download", (_e, item) => {
    item.setSaveDialogOptions({
      title: "Guardar archivo",
      defaultPath: path.join(app.getPath("downloads"), item.getFilename()),
    });
    item.once("done", (_ev, estado) => {
      if (estado === "completed") shell.showItemInFolder(item.getSavePath());
    });
  });
}

// --- Menú (oculto: se muestra con la tecla Alt) --------------------------------------------------------------------

function crearMenu() {
  const plantilla = [
    {
      label: "&Archivo",
      submenu: [{ label: "Salir", role: "quit" }],
    },
    {
      label: "&Ver",
      submenu: [
        { label: "Inicio", accelerator: "Alt+Home", click: () => ventanaPrincipal?.loadURL(APP_URL.href) },
        { label: "Recargar", role: "reload" },
        { type: "separator" },
        { label: "Acercar", role: "zoomIn" },
        { label: "Alejar", role: "zoomOut" },
        { label: "Tamaño normal", role: "resetZoom" },
        { type: "separator" },
        { label: "Pantalla completa", role: "togglefullscreen" },
      ],
    },
    {
      label: "A&yuda",
      submenu: [
        { label: "Manual de usuario", click: () => abrirFuera(new URL("/manual-de-usuario.pdf", APP_URL).href) },
        { label: "Abrir en el navegador", click: () => abrirFuera(ventanaPrincipal?.webContents.getURL() || APP_URL.href) },
        { label: "Buscar actualizaciones", click: () => buscarActualizaciones(true) },
        { type: "separator" },
        {
          label: "Acerca de PH Gestión",
          click: () =>
            dialog.showMessageBox(ventanaPrincipal, {
              type: "info",
              title: "Acerca de PH Gestión",
              message: `PH Gestión para Windows ${app.getVersion()}`,
              detail: `Conectado a ${APP_URL.host}.\nLa información se guarda en la plataforma, no en este computador.`,
            }),
        },
      ],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(plantilla));
}

// --- Actualizaciones automáticas (desde las versiones publicadas en GitHub) ----------------------------------------

let actualizador = null;

function buscarActualizaciones(manual = false) {
  if (!app.isPackaged) {
    if (manual) dialog.showMessageBox(ventanaPrincipal, { message: "Las actualizaciones solo funcionan en la versión instalada." });
    return;
  }
  if (!actualizador) {
    actualizador = require("electron-updater").autoUpdater;
    actualizador.autoInstallOnAppQuit = true; // si dicen «Más tarde», se instala al cerrar la app
    actualizador.on("update-downloaded", async ({ version }) => {
      const { response } = await dialog.showMessageBox(ventanaPrincipal, {
        type: "info",
        buttons: ["Reiniciar ahora", "Más tarde"],
        defaultId: 0,
        cancelId: 1,
        title: "Actualización lista",
        message: `Hay una nueva versión de PH Gestión (${version}).`,
        detail: "Se instalará al reiniciar la aplicación. Si elige «Más tarde», se instalará cuando la cierre.",
      });
      if (response === 0) actualizador.quitAndInstall();
    });
  }
  actualizador
    .checkForUpdates()
    .then((r) => {
      if (manual && !r?.isUpdateAvailable) {
        dialog.showMessageBox(ventanaPrincipal, { message: `Ya tiene la versión más reciente (${app.getVersion()}).` });
      } else if (manual) {
        dialog.showMessageBox(ventanaPrincipal, { message: "Se está descargando una nueva versión. Le avisaremos cuando esté lista." });
      }
    })
    .catch((err) => {
      if (manual) dialog.showMessageBox(ventanaPrincipal, { type: "warning", message: "No se pudo buscar actualizaciones.", detail: String(err?.message || err) });
    });
}

// --- Arranque ------------------------------------------------------------------------------------------------------

app.whenReady().then(() => {
  // Windows agrupa ventanas y notificaciones por este identificador (debe coincidir con build.appId)
  app.setAppUserModelId("app.propiedadhorizontal.escritorio");
  // El instalador ya registra phgestion:// (build.protocols); esto lo repara si alguien lo cambió en Windows
  if (app.isPackaged) app.setAsDefaultProtocolClient(PROTOCOLO);
  // Sin la marca "Electron" en el agente de usuario: Google rechaza iniciar sesión desde navegadores "incrustados"
  session.defaultSession.setUserAgent(session.defaultSession.getUserAgent().replace(/\s(Electron|ph-gestion-escritorio|PH Gestión)\/\S+/g, ""));
  // La plataforma reconoce la app por esta cabecera (p. ej. para abrir directo en «Iniciar sesión»). Solo se envía a
  // la plataforma, nunca a Google ni a otros sitios.
  session.defaultSession.webRequest.onBeforeSendHeaders({ urls: [`${APP_URL.origin}/*`] }, (detalles, responder) => {
    responder({ requestHeaders: { ...detalles.requestHeaders, "X-PH-Escritorio": app.getVersion() } });
  });
  configurarDescargas();
  crearMenu();
  crearVentana();
  buscarActualizaciones();
  // Para quien deja la app abierta días enteros
  setInterval(() => buscarActualizaciones(), 6 * 60 * 60 * 1000);
});

app.on("window-all-closed", () => app.quit());
