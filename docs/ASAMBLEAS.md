# Módulo de Asambleas de copropietarios

La asamblea general es el máximo órgano de la copropiedad (Ley 675 de 2001). Este módulo la acompaña de principio a fin: programar y **convocar** (con el orden del día como circular), **instalar** con un padrón fijo de unidades y coeficientes, registrar **asistencia y poderes**, mostrar el **quórum en vivo**, **votar** cada punto ponderando por coeficiente (en la sala o desde el portal), calcular el **resultado según la mayoría que exige la ley** y producir el **acta**.

Estado: **módulo completo** (base de datos, reglas, API, acta, demo y pantallas). Ver §5.

---

## 1. Reglas legales que implementa

| Regla | Artículo | Cómo se aplica |
|---|---|---|
| Quórum en primera convocatoria: más de la mitad de los coeficientes | 45 | `Quorum.hay_quorum` compara el coeficiente presente con el total del padrón (50 % exacto no basta) |
| Segunda convocatoria: decide cualquier número plural de propietarios | 41 | Basta con dos unidades presentes |
| Mayoría simple: mitad más uno de los coeficientes representados | 45 | Se calcula sobre el quórum en el momento de cerrar la votación |
| Mayoría calificada: 70 % de los coeficientes del conjunto (reforma del reglamento, cuotas extraordinarias altas, cambio de destinación…) | 46 | Sobre el **total**, no sobre los presentes; no se rebaja en segunda convocatoria |
| Convocatoria con 15 días calendario de anticipación | 39 | Aviso al convocar si es con menos |
| Votación ponderada por coeficiente | 37 | El peso de cada voto lo fija el padrón (trigger), no quien vota |

No se decide sin quórum: la base y el servicio impiden abrir una votación sin él. Un propietario en mora conserva el voto; el padrón solo lo señala (informativo).

## 2. Cómo funciona

1. **Programar** la asamblea (ordinaria o extraordinaria; presencial, virtual o mixta; primera o segunda convocatoria) con su orden del día. Cada punto es informativo o de votación (mayoría simple, calificada del 70 % o elección).
2. **Convocar:** se publica una circular importante con el orden del día y el aviso de poderes, y se envía por correo.
3. **Instalar:** se fija el **padrón** (unidades activas con coeficiente, sus propietarios y quiénes de ellos tienen cuenta) y la asamblea queda en curso. Cambios posteriores en el censo no alteran el quórum.
4. **Asistencia:** recepción registra a cada propietario o apoderado (con su documento y la foto del poder). Se respeta el máximo de poderes por apoderado. En asambleas virtuales o mixtas, el propietario con cuenta se registra desde el portal. Quien se retira deja de contar.
5. **Votar:** se abre un punto a la vez. El personal registra los votos en la sala y el propietario vota desde el portal por todas sus unidades presentes. **El voto no se cambia ni se borra.**
6. **Cerrar el punto:** el resultado queda fijado con el quórum de ese momento y su explicación («Aprobado: 57,14 % de los coeficientes presentes a favor»).
7. **Cerrar la asamblea:** queda inmutable; solo se le puede enlazar el acta.

## 3. Datos (migración 0010)

`asambleas` · `asamblea_padron` (foto inmutable) · `asamblea_asistencias` (con retiro) · `asamblea_puntos` (con resultado y conclusión) · `asamblea_votos` (un voto por unidad y punto, inmutable).

Migración 0011: `asamblea_presentes()` y `asamblea_votos_punto()` (SECURITY DEFINER) devuelven solo agregados, sin datos personales. Así el residente, que por RLS solo lee sus propias asistencias y votos, ve el mismo quórum y el mismo resultado parcial que la administración. En la base administrada, el rol dueño necesita BYPASSRLS (ver la trampa de producción común a todos los módulos).

## 4. Roles

| Acción | ADMIN | AUXILIAR | CONSEJO / CONTABILIDAD | RESIDENTE |
|---|---|---|---|---|
| Programar, convocar, instalar, abrir y cerrar votaciones, cerrar | ✔ | | | |
| Registrar asistencia, poderes y votos en la sala | ✔ | ✔ | | |
| Consultar asambleas, quórum y resultados | ✔ | ✔ | ✔ | ✔ |
| Asistir y votar desde el portal (virtual o mixta) | | | | Sus unidades, si es propietario |

## 5. Estado de implementación

### Fase 1: base de datos y reglas (hecha)

- **Migración 0010** con triggers: flujo de estados, padrón que solo se arma al instalar, asistencia y votos solo con la asamblea en curso, votación solo con el punto abierto y la unidad presente, el coeficiente del voto lo pone la base, punto cerrado y asamblea cerrada inmutables, nada se borra. RLS por rol, incluido el voto del residente solo por las unidades donde figura en el padrón.
- **Código:** `app/models/asamblea.py`, `app/schemas/asambleas.py`, `app/services/asambleas/` (`dominio.py` con quórum y mayorías, `servicio.py` con los casos de uso).
- **Pruebas:** 6 unitarias (quórum en primera y segunda convocatoria, mayoría simple con empate, calificada sobre el total, elección con empate, convocatoria) y 4 de integración (332 en total, todas en verde).

### Fase 2: API, acta y demo (hecha)

- **API** (`app/api/v1/asambleas.py`): programar y editar, orden del día, convocar (circular + correo), cancelar, instalar, asistencia en sala y desde el portal, retiro, abrir/votar/cerrar cada punto (en sala o desde el portal), cerrar la asamblea. El detalle devuelve el quórum en vivo, el resultado parcial del punto en votación y el padrón (completo para el personal, solo sus unidades para el residente).
- **Acta** (`acta.py`): PDF con instalación, quórum, orden del día, resultado de cada votación (unidades y % del conjunto por opción) y su explicación legal, observaciones, lista de asistencia y firmas. **Guardarla en Documentos** la convierte en un documento de la categoría Actas visible para los copropietarios, que pasa por la ingesta: queda en el buscador con IA y en el resumidor de actas (acuerdos y tareas).
- **Demo** (`python -m app.scripts.demo asambleas`): la ordinaria de marzo de 2026 cerrada (41 de 50 unidades, 81,90 % de los coeficientes, 5 apoderados y Carlos Pérez desde el portal; estados financieros y presupuesto aprobados, cuota extraordinaria aprobada con el 75,62 % del conjunto, Plancha 1 elegida) y la ordinaria de 2027 programada y enlazada a su convocatoria. Instantánea actualizada.
- **Detalle técnico:** el JSONB no conserva el orden de las claves, así que los resultados se devuelven y se imprimen en el orden de las opciones del punto.
- **Pruebas:** 1 de API de punta a punta (333 en total, todas en verde).

### Fase 3: pantallas (hecha)

- **Asambleas** (`/asambleas`, menú «Copropiedad» para el personal y «Mi portal» para el residente): listado con estado, convocatoria y quórum; **Programar asamblea** con un orden del día típico ya cargado y editable (tipo de punto, mayoría, candidatos de una elección).
- **Sala** (`/asambleas/{id}`): se actualiza sola cada 4 segundos mientras está en curso. Muestra el **quórum en vivo** con una barra y la marca del 50 %, el **orden del día** con las acciones de cada punto (abrir y cerrar la votación, marcar un punto informativo como tratado con su conclusión), los **resultados por opción** con la línea del 70 % en las de mayoría calificada, el registro de **votos en la sala** (unidades presentes a las que les falta votar, con un botón por opción) y el **padrón** con filtro presentes/ausentes, mora informativa, registro de asistencia de propietario o apoderado y retiro. Una vez cerrada: **Acta en PDF** y **Guardar acta en Documentos**.
- **Residente:** ve la convocatoria y cómo participar, registra su asistencia (virtual o mixta), vota por todas sus unidades presentes con un botón por opción (aviso de que el voto no se cambia) y ve el resultado con su voto.
- **E2E** (Playwright, `scratchpad/e2e/asambleas.mjs`): admin, recepción y residente en el celular, de la instalación al acta guardada, sin errores.

### Fase 4: grabación y borrador del acta con IA (hecha)

1. **Grabación:** el administrador sube el audio de la asamblea en *Documentos* (mp3, m4a, wav, ogg…,
   hasta 50 MB). Se transcribe solo (`services/transcription`): ffmpeg lo parte en tramos de 10 min,
   Gemini transcribe cada tramo con marcas de tiempo y hablantes, y cada tramo queda como una
   "página" del documento. Así entra al buscador con citas, como un PDF.
2. **Borrador:** con la asamblea **cerrada**, en el detalle de la asamblea → *Redacción del acta con
   IA* → elegir la grabación → *Generar borrador* (tarea `asambleas.redactar_acta`). La IA recibe el
   orden del día, el **resultado oficial** de cada votación y la transcripción, y redacta desarrollo y
   conclusión por punto, proposiciones y varios, y avisos.
3. **Verificación (código):** los puntos que no aparecen en la grabación y los porcentajes que no
   están ni en el audio ni en el resultado oficial se señalan como avisos. Cada punto guarda el minuto
   donde empieza (*Escuchar desde…* abre el audio ahí).
4. **Revisión:** el secretario corrige el texto y guarda. El acta en PDF lo incluye; las cifras de
   quórum y votaciones siguen saliendo del sistema, nunca de la IA.
5. **Cierre:** al guardar el acta en Documentos la redacción queda fija (trigger de la migración 0014).

Datos: tabla `asamblea_redacciones` (migración 0014), una fila por asamblea; RLS: ADMIN edita,
CONSEJO lee, el residente no ve borradores. La asamblea cerrada sigue siendo inmutable: la redacción
vive aparte precisamente para no tocar quórum, asistencia ni votos.

**Datos personales (Ley 1581):** la voz es un dato personal. La pantalla recuerda avisar al inicio de
la reunión que se graba y para qué. **Pendiente para el abogado** (no se cambió la política vigente,
que exigiría nueva aceptación de todos): cláusula sugerida para la próxima versión de la política y
del contrato de transmisión de datos:

> *Grabaciones de reuniones.* Cuando la copropiedad decida grabar sus asambleas o reuniones del
> consejo, PH Gestión, como encargado, almacena el audio y su transcripción automática con la única
> finalidad de servir de soporte para la elaboración del acta. La transcripción se realiza con un
> proveedor de inteligencia artificial que no usa los datos para entrenar sus modelos. La copropiedad,
> como responsable, informa a los asistentes al inicio de la reunión que esta se graba. El audio puede
> eliminarse desde el módulo de Documentos en cualquier momento.
