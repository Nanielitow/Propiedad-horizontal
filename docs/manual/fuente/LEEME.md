# Fuente del manual de usuario

- `manual.html`: el manual (HTML + CSS de impresión). Las imágenes están en `jpg/`.
- `scripts/`: recorridos de Playwright que toman las capturas (contra la versión de producción de la web en local,
  `node .next/standalone/server.js`, con los datos de demostración restaurados) y `manual-pdf.mjs`, que genera el PDF
  en dos pasadas (la segunda escribe las páginas en el índice). Requiere `playwright` y `pdfjs-dist`.

Para actualizar: rehacer las capturas que cambiaron, editar `manual.html` y volver a generar el PDF.
Las capturas usan el conjunto de demostración Los Pinos (datos ficticios).

El PDF final vive en `apps/web/public/manual-de-usuario.pdf`: la web lo sirve y se descarga desde el menú
«Mi cuenta» → **Manual de usuario** (y desde «Mis copropiedades»). `manual-pdf.mjs` lo escribe ahí; si el script se
corre desde una copia en otra carpeta, pase la ruta de salida como primer argumento.
