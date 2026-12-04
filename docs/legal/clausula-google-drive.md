# Borrador: cláusula de Google Drive para la política de tratamiento de datos

**Estado:** aprobada por el abogado sin cambios y publicada en `/privacidad` el 2026-12-04. Según la revisión, no es un cambio de fondo: la versión de la política (2026-11-26) se mantiene y no se pide re-aceptación.

## Por qué hace falta

Para pasar la integración con Google Drive a *En producción* con la marca verificada («PH Gestión» y logo en la
ventana de permisos de Google), Google exige que la política de privacidad publicada:

1. Explique qué datos de Google obtiene la app, para qué los usa, si los guarda y si los comparte.
2. Declare el cumplimiento de la *Google API Services User Data Policy*, incluidos los requisitos de *Limited Use*.
   Google acepta la frase en inglés o traducida. Se deja el texto en español con el nombre oficial de la política en
   inglés, como hacen muchas apps latinoamericanas.

Hechos técnicos que la cláusula describe (verificados en el código):

- Permiso pedido: solo `https://www.googleapis.com/auth/drive.file`. Da acceso únicamente a los archivos que el usuario
  elige en el selector oficial de Google, no al resto del Drive.
- El permiso (token de acceso, ~1 hora) vive en la memoria del navegador. Se envía a la API solo para descargar los
  archivos elegidos y **no se guarda** en la base de datos, en registros ni en tareas en segundo plano.
- Lo que sí se guarda: la copia del archivo (PDF, o la exportación a PDF de Documentos, Hojas de cálculo y
  Presentaciones de Google), su nombre, el identificador del archivo en Drive y su enlace, para mostrar el origen.
- La app no modifica, no borra y no crea archivos en el Drive del usuario.
- El texto del archivo importado se procesa igual que un documento subido a mano, incluido el análisis con IA (Google
  Gemini, modalidad de pago, sin entrenamiento).

## Texto propuesto

### Cambio 1: nueva sección (insertar después de la sección 8, «Seguridad y proveedores», y renumerar las siguientes)

> **9. Importación de documentos desde Google Drive**
>
> Las personas autorizadas por la administración pueden importar a la plataforma documentos que tengan en su cuenta de
> Google Drive. Para ello, PH Gestión solicita a Google únicamente el permiso de acceder a los archivos que la persona
> elija en el selector de Google (alcance «drive.file»). La plataforma no puede ver, leer ni listar el resto de los
> archivos de su Drive.
>
> - **Qué datos de Google se obtienen:** el contenido de los archivos elegidos, su nombre, su tipo, su identificador en
>   Google Drive y su enlace.
> - **Para qué se usan:** únicamente para guardar una copia del documento en la copropiedad correspondiente y ofrecer
>   sobre él las mismas funciones que sobre cualquier documento cargado (consulta, buscador y análisis con inteligencia
>   artificial, descritos en la sección 3).
> - **Qué se conserva:** la copia del documento y los datos de origen indicados. El permiso que otorga Google (token de
>   acceso) se usa solo durante la importación y no se almacena en los servidores de la plataforma.
> - **Con quién se comparten:** con nadie distinto de los proveedores listados en la sección 8, que actúan como
>   subencargados para operar el servicio. Los datos obtenidos de Google no se venden, no se usan para publicidad y no se
>   usan para desarrollar, mejorar ni entrenar modelos de inteligencia artificial de uso general.
> - **Qué no hace la plataforma:** no modifica, no borra y no crea archivos en su Google Drive.
> - **Cómo retirar el permiso:** en cualquier momento, desde https://myaccount.google.com/permissions. Retirarlo no
>   borra los documentos ya importados; para eso, siga el procedimiento de la sección 7.
>
> El uso y la transferencia a cualquier otra aplicación de la información recibida de las API de Google se ajustan a la
> [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), incluidos
> los requisitos de *Limited Use* (uso limitado).

### Cambio 2: lista de proveedores (sección 8), viñeta de Google

Texto actual:

> Google (Estados Unidos): inteligencia artificial para el buscador y el análisis de documentos, en su modalidad de
> pago, en la que Google no usa los datos para entrenar sus modelos.

Texto propuesto:

> Google (Estados Unidos): inteligencia artificial para el buscador y el análisis de documentos, en su modalidad de
> pago, en la que Google no usa los datos para entrenar sus modelos; y, cuando la persona lo elige, importación de
> documentos desde Google Drive (sección 9).

### Cambio 3 (menor): sección 2, «Qué datos se tratan»

Añadir al final de la viñeta de documentos:

> …(actas, contratos, reglamentos), con su texto, incluidos los que se importen desde Google Drive.

## Preguntas para el abogado

1. ¿Se considera un cambio «de fondo» que obligue a la re-aceptación? Técnicamente es una función opcional que
   ya existe y que solo usa la administración. Si no lo es, se puede publicar sin pedir re-aceptación a los residentes.
2. ¿Basta con mencionar la *Google API Services User Data Policy* en inglés, o conviene incluir su traducción?
3. ¿Hay que reflejarlo también en el contrato de transmisión de datos con cada copropiedad
   (`Contrato-transmision-datos-PH-Gestion.docx`)?

## Al publicarla (después de la revisión)

- Copiar el texto aprobado en `apps/web/src/app/privacidad/page.tsx`.
- Si es un cambio de fondo: subir la versión en `apps/web/src/lib/politica.ts` **y** en la API (deben coincidir) para
  que todos la vuelvan a aceptar al entrar.
- Luego, en Google Cloud (proyecto 95617103280) → Google Auth Platform → **Marca**: página principal
  `https://app.propiedadhorizontal.app`, política `https://app.propiedadhorizontal.app/privacidad`, dominio autorizado
  `propiedadhorizontal.app` (verificado en Search Console) y pedir la verificación.
