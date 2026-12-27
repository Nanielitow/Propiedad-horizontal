// Genera los íconos de la app a partir de build/icon.svg (el mismo edificio de la web, sobre azul marino).
// Uso: npm run icono  → build/icon.png (512 px, del que electron-builder saca el .ico) y src/icon.png (256 px).
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { app, BrowserWindow } = require("electron");

const raiz = path.join(__dirname, "..");
const svg = fs.readFileSync(path.join(raiz, "build", "icon.svg"), "utf8");

async function renderizar(tamano) {
  const v = new BrowserWindow({ width: tamano, height: tamano, show: false, frame: false, transparent: true });
  const html = `<html><body style="margin:0;background:transparent">${svg.replace("<svg ", `<svg width="${tamano}" height="${tamano}" `)}</body></html>`;
  await v.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(html)}`);
  await new Promise((r) => setTimeout(r, 300));
  const img = await v.webContents.capturePage({ x: 0, y: 0, width: tamano, height: tamano });
  v.destroy();
  return img.resize({ width: tamano, height: tamano, quality: "best" }).toPNG();
}

// Sin esto, la app se cerraría al destruir la primera ventana
app.on("window-all-closed", () => {});

app.whenReady().then(async () => {
  try {
    fs.writeFileSync(path.join(raiz, "build", "icon.png"), await renderizar(512));
    fs.writeFileSync(path.join(raiz, "src", "icon.png"), await renderizar(256));
    console.log("Íconos generados: build/icon.png y src/icon.png");
  } catch (e) {
    console.error(e);
    process.exitCode = 1;
  }
  app.quit();
});
