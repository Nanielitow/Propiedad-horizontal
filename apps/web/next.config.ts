import type { NextConfig } from "next";

// Política de seguridad de contenido (CSP). Deliberadamente acotada a lo que no puede romper la app:
//  - script-src: solo scripts propios y los de Google para el selector de Drive. Si se colara una inyección, no
//    podría cargar un script desde el servidor del atacante. 'unsafe-inline' sigue siendo necesario porque Next.js
//    incrusta scripts en cada página (quitarlo exige nonces y renderizar todo dinámico).
//  - object-src, base-uri, form-action, frame-ancestors: cierran trucos clásicos (plugins, <base> secuestrado,
//    formularios que envían a otro sitio, incrustar la app en un iframe).
//  - NO se limita connect-src ni img-src: los archivos se suben y descargan directo del almacenamiento (R2 en
//    producción, SeaweedFS en local) con URL firmadas cuyo dominio depende del despliegue.
const dev = process.env.NODE_ENV !== "production";
const csp = [
  `script-src 'self' 'unsafe-inline' ${dev ? "'unsafe-eval' " : ""}https://accounts.google.com https://apis.google.com`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  // Nadie puede incrustar la app en un iframe (clickjacking)
  { key: "X-Frame-Options", value: "DENY" },
  // El navegador no "adivina" tipos de archivo (evita ejecutar un PDF como script)
  { key: "X-Content-Type-Options", value: "nosniff" },
  // No filtrar rutas internas (/los-pinos/documents/...) a sitios externos
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // La app no usa cámara, micrófono ni ubicación
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  // Solo HTTPS durante un año (el navegador lo ignora en http://localhost). Sin includeSubDomains
  // para no forzar HTTPS en otros subdominios del dominio.
  { key: "Strict-Transport-Security", value: "max-age=31536000" },
];

const nextConfig: NextConfig = {
  // Bundle mínimo autocontenido para la imagen Docker de producción
  output: "standalone",
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
