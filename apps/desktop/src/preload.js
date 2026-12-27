// Le dice a la página que está dentro de la app de escritorio (para ocultar «Descargar para Windows», por ejemplo).
// No expone nada más: la página no tiene acceso a Node ni a archivos del computador.
"use strict";

const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("phEscritorio", { plataforma: "windows" });
