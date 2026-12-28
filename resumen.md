# Resumen de estado — Armería Warzone

**Última actualización: 2026-12-28** (repaso final de Muse).

El contexto técnico detallado vive en **[CLAUDE.md](CLAUDE.md)**: arquitectura,
formato de los datos, trampas del scraping y cómo probarlo. Este fichero es la
bitácora: en qué punto está, qué se decidió y qué viene después.

---

## 2026-12-28 — Repaso final de Muse

La web no cambia de aspecto: solo cambian el raspador, el validador y las pruebas. Pruebas: de 222 a
251; con el código anterior fallan 24, por el motivo que toca. Además se han repetido, día a
día y arrastrando lo conservado, los 141 datos guardados en git (20-08 a 27-12-2026).

| Punto | Qué se ha hecho |
|---|---|
| 1. Media, modos enteros que faltan | Arreglado. Se comparan todas las fichas: una cortada no pisa la buena (sin correo, 7 días como mucho); si desaparecen varios modos de todas, correo ese día; si wzstats retira uno en bloque, se publica y queda en el registro. Repetidos los 141 datos: ningún correo falso, tampoco en el estreno del 06-11 ni el 09-11 |
| 1b. Configuración nueva a medias | Arreglado: se mide con la más corta que tenía el arma |
| 1c. Arma nueva que solo trae Zombies | Aceptado: no hay nada anterior que conservar, y la web pone al lado de qué modo es |
| 1d. 20 de 69 a medias no avisan ese día | Aceptado: se conserva lo bueno y avisa a los 7 días; el correo del mismo día es a partir de un tercio |
| Fallo nuestro, no visto por Muse | Arreglado: la regla «ya no trae ninguna build de los modos que seguimos», publicada esta mañana, habría mandado un correo falso al día desde el 15-11 por dos armas (VS RECON y JÄGER 45). Lo de «ninguna falsa alarma en 134 días» era falso: no se había arrastrado lo conservado de un día a otro |
| 2. Media-baja, dato anterior con tipos rotos | Arreglado: 12 casos paran sin pisar nada. Antes, nueve reventaban y tres pasaban |
| 3. Media-baja, arma sin enlace a su ficha | Arreglado: el validador lo escribe y avisa una vez a los 7 días |
| 4. Media-baja, README y los 60 días | Arreglado: dice que puede pasar y da el 26-02-2027 |
| 5. Validador y tipos | Arreglado: `max_level`, ventajas y etiquetas |
| 5. «Todas pasan» sin Node o PowerShell | Arreglado: el final dice qué se ha quedado sin mirar |
| 5. Detector de juego solo `-mwN`/`-boN` | Aceptado: no se puede adivinar otro nombre; son las dos marcas que ha usado wzstats |
| 5. Perfil ilegible se pone a cero | Aceptado: el navegador lo guarda entero o no lo guarda; solo pasa tocándolo a mano |
| 5. `comprobar.ps1` no se prueba en GitHub | Aceptado: solo se usa en este PC, y aquí sí se prueba |
| 5. `type:"default"` y menores | Aceptado: sin fallo visto. Lo primero pide un móvil real |

**Publicado el 28-12-2026** (`41732ef`; se deshace con `git revert 41732ef`), ejecución #151 en verde y
la web servida, idéntica a `main`. Raspado real a un fichero aparte: 59 de 59 armas con los mismos
accesorios, sin avisos. **Sin comprobar:** el primer raspado diario en GitHub con este código (un push no
raspa), la app en un móvil real y un WiFi de hotel.

**Visto de paso:** wzstats quitó el 09-11-2026 los accesorios propios de Resurgence Ranked. No es
un fallo del raspador; la web enseña los de otro modo y lo dice.

---

## 2026-12-28 — Reparto de la cuarta auditoría (interfaz `2026-12-28`)

**Publicado el 28-12-2026 con el sí del usuario** (fusión `86ba908`; se deshace con
`git revert -m 1 86ba908`). Run #150 en verde. Comprobado: la página, `sw.js` y los datos que sirve
la web son byte a byte los de `main`, y en un Chrome limpio sale `interfaz 2026-12-28` con armas y
sin errores. La rama `auditoria-4` se queda en local hasta ver el primer cron con este código.

Pruebas: de 126 a 222. Con el código anterior fallan 72, por el motivo que toca. Además:
raspado real a un fichero aparte (5 modos, 680 armas, 59 con accesorios idénticos a los de
ayer, sin avisos) y la web en Chrome sin ventana, viniendo de la versión publicada.

| Código | Qué se ha hecho |
|---|---|
| RE-58 alta | Arreglado: una ficha a medias no pisa la buena; si son muchas, avisa ese día. Umbrales probados contra 134 días reales: ninguna falsa alarma |
| RE-62 alta, WAR-3, WAR-4 | Arreglado: ni un error, ni la página de un WiFi, ni una red colgada pisan la copia guardada. Matiz: con https un WiFi de hotel no puede contestar por la web sin que el navegador lo corte, así que en la práctica era menos que alta |
| RE-60 | Arreglado: 404, dato ajeno, fecha futura y modos vacíos son fallo; sin mirar nada sale 1 |
| RE-61, CON-22 | **Decide el usuario**: si el cron muere no hay correo. La mitad del push está arreglada (WAR-6) |
| RE-59 | Arreglado: sin código antes que el de la build de al lado. Hoy no pasaba en ninguna ficha |
| RE-63 | Arreglado: tope de 80 a 150 fichas (nunca han pasado de 69) y aviso si se llega |
| RE-64 | Arreglado: un tier nuevo solo deja su modo con lo de ayer, y avisa |
| RE-65 | Arreglado: el detector sirve para el juego siguiente, no solo para MW4 |
| RE-66 | No se hace: decidido el 24-08-2026 (acciones oficiales, sin fijar por huella) |
| RE-67 | Arreglado: se para sin pisar nada y el README dice cómo rehacerlo desde GitHub |
| RE-68 | Arreglado: tope de 20 MB y 2 minutos por página |
| RE-69 | Arreglado: fecha mala, perfil roto y «no me deja guardar» se dicen por su nombre |
| RE-70, RE-73 | Arreglado: temporal por proceso; el servidor de pruebas avisa si el puerto está ocupado |
| RE-71 | Arreglado lo del panel. Una ventaja repetida se queda en su mejor tier, a propósito |
| RE-72 | Medio desmentido: el título ya ganaba. Ahora solo se mira el título |
| WAR-1 | Arreglado: se compara con el tamaño mayor visto. Avisa una vez por cada mitad perdida |
| WAR-2 | Arreglado: avisa una vez a los 7 días. Pasó de verdad: X52 RESONATOR, 78 días |
| WAR-5 | Arreglado: el validador exige lo que la web necesita, y la web dice qué falla |
| WAR-6 | Arreglado: un push no repite el correo de un aviso viejo |
| WAR-7 | Arreglado: con el nivel puesto, un arma de temporada dice «no sé a qué nivel» |
| WAR-8 | No se hace: avisos automáticos de GitHub serían más correos. Mirado el 28-12-2026 en osv.dev: ninguna de las 8 dependencias tiene fallos conocidos |
| Menores | Hechos los de pocas líneas. No: aviso rojo por republicar datos de más de 48 h (ya lo dice la web) ni límite de tiempo en `comprobar.ps1` (lo pone `revisar-todo.ps1`) |

**Sin comprobar:** el raspado con el código nuevo en GitHub (un push no raspa; lo hará el cron de
hoy, que suele correr entre las 11:54 y las 14:58 UTC), la app instalada en el móvil, y un WiFi de
hotel real.

**Los 60 días de GitHub** se cuentan desde el último commit que no sea del bot: 28-12-2026, o sea
**26-02-2027**. Cualquier commit de una persona lo vuelve a poner a cero.

---

## 2026-12-26 — Tercera auditoría de Muse

- **COD-19, confirmado:** una lista que llega a medias, pero no vacía, se publica sin avisar.
  Ahora, si trae menos de la mitad que la vez anterior, llega un correo y lo dice la web.
  **Publicado el mismo día con el sí del usuario** (`716bf8e`; se deshace con
  `git revert -m 1 716bf8e`). Pruebas: de 121 a 126.
- **SEN-11, sin poder comprobar:** GitHub no dice si los commits del bot cuentan para los
  60 días. La fecha segura se cuenta desde el último commit que no sea del bot. La guía de
  caducidades es del supervisor; se le ha pasado el texto.
- **SEN-16:** el usuario ha dicho que sí a quitar el acceso del servidor de pruebas; lo quita el
  supervisor. El script se queda.
- **Cerrado:** el cron con el workflow nuevo ha guardado datos el 25 y el 26-12, en verde.

---

## 2026-12-25 — Correo a los 7 días

- Con el sí del usuario: si la ficha de un arma o el nombre de la temporada llevan 7 días
  o más sin poder releerse, llega un correo al día y la web lo dice en cabecera.
- Pruebas: de 114 a 121. Las 3 del aviso fallan con el código anterior.
- Corregido lo que contaba con el repaso diario de la casa, que no existe desde el 23-12.
- **Por ver:** el primer cron con el workflow nuevo. Está puesto a las 06:10 UTC, pero la
  última semana ha corrido entre las 11:54 y las 14:58 UTC. Mirar que `raspar` pase por «Raspar la meta» y
  «Pasar los datos», y `build` por «Guardar cambios». Si algo falla, llega correo.

---

## 2026-12-24 — Robustez del cron (interfaz `2026-12-24`)

- El workflow se parte: `raspar` solo lee; `build` es el único que escribe en `main`.
- Dependencias con versión y huella fijas; `soupsieve` sube a 4.1.6 por un fallo conocido.
- Un modo conservado ya no pierde los accesorios de sus armas. Lo conservado por partes
  queda fechado en el JSON, sin correo.
- `meta.json` se escribe de golpe y uno roto no se pisa. Un push a `main` durante el
  raspado ya no deja el día sin publicar.
- El validador rechaza puestos imposibles e imágenes de otro servidor.
- El service worker solo borra sus cachés y no da la página en lugar de los datos.
- El servidor de pruebas escucha solo en este PC. Nueva ficha `pc/pieza.json`.
- Pruebas: de 84 a 114, con `main()` entero, el workflow y el service worker.

Raspado real a un fichero aparte: 5 modos, sin avisos. **Por ver:** el primer cron con el
workflow nuevo (25-12, 06:10 UTC); el push solo prueba la parte de publicar.

---

## 2026-12-22 — Filtro por nivel de jugador (interfaz `2026-12-22`)

El usuario quiere las mejores armas según su nivel y lo que tiene desbloqueado, a ser
posible leído del juego. Leerlo no se puede (ver `CLAUDE.md`). Hecho lo del nivel, con
la tabla oficial de Activision. Probado en local. Los crons iban bien (último 21-12).
Publicado el mismo día con el OK del usuario (commit `15ce271`; la web ya sirve `2026-12-22` y `armeria-v10`). **Abierto:** que el usuario ponga su nivel y mire el panel; no comprobado que Warzone pida los mismos niveles que la tabla. Las armas de temporada se marcan a mano.

---

## 2026-11-19 (madrugada) — «Ya es temporada nueva»: revisión autónoma

El usuario pidió poner la web al día para la temporada nueva y se fue a dormir. Se trabajó con
tope de cupo puesto por él: la ventana de 5 h hasta que quede un 1-2 % (y reprogramarse sola al
reinicio) y la semana hasta el 85 % (ahí se para y espera a que él diga «sigue»).

- **Crons del 07 al 18-11: todos en verde.** Cierra el punto 1 de los pendientes del 06-11:
  `ref: main` no rompió el cron.
- **wzstats no ha cambiado desde el 18-11.** Raspado completo de prueba a las 01:26 UTC, a un
  fichero aparte (sin tocar `meta.json`): 5 modos, validador OK, sin avisos, «Season 1, 2026» sobre
  Modern Warfare 4. Los Ranked siguen en Black Ops 7 y `/mw4/ranked/meta` sigue en 302. El
  raspador no necesitó cambios.
- **Ya hay builds de Warzone para las armas de MW4** (27 de BR y 27 de Resurgence; el 06-11 no
  había). Siguen sin código de canje: es lo que publica wzstats.
- **Interfaz `2026-11-19`:** los accesorios Apex ponen «Apex» en la columna de ranura en vez de
  «—». Service worker `armeria-v9`.

**Cerrado después, el mismo 19-11:** el usuario dio el OK al panel (`interfaz 2026-11-19`) y
dejó C4 y C5 a «si merece la pena». Descartadas: sin fuente serían tablas inventadas (ver
`CLAUDE.md`, «Pendiente»). **La fase C queda cerrada.**

---

## 2026-11-06 — El correo de las 15:14 y el paso a Modern Warfare 4

**Qué fue el correo.** La temporada 1 de MW4 salió hoy y wzstats sirvió sus armas en
Warzone. El detector de la fase A hizo fallar `avisar` a las 14:14 UTC, que es para lo
que está. La web se había publicado bien un minuto antes.

**Después hubo tres relanzamientos con la cuenta ZeusEnte (14:39, 14:41 y 14:48 UTC).**
El primero solo repitió `avisar`. Los otros dos volvieron a raspar desde el commit viejo
y fallaron en «Guardar cambios», seguramente con el push rechazado: los registros piden
sesión y no se han leído. El correo no se debía a eso, pero el defecto era real.

**Arreglado:** `BASE_GAME`, `multiplayer` a `/mw4/meta`, `ref: main` en el checkout, un
modo que cambia de página no genera movimientos, texto de Apex, documentación que decía
que Run workflow no raspa. Raspado completo hecho y publicado: sin avisos, «Season 1, 2026».

**El cron no está apagado:** workflow `active`, corrió hoy, y el bot commitea casi a
diario, así que los 60 días no llegan. El aviso del Calendar se escribió el 14-09 con
«último commit 14-09» y esa premisa ya no vale.

**Para el lunes 09-11-2026, por decisión del usuario:** mirar que los crons del 07, 08 y
09-11 salieron en verde, pedirle su OK al panel y que decida C4 y C5 de la fase C.
**No comprobado:** el arreglo de `ref: main` con un relanzamiento real, ni un cron
programado con el código nuevo; el primero será el de mañana.

---

## 2026-10-26 — PC nuevo (AMD, un solo Windows)

Encargo de Configuracion-PC tras reinstalar Windows. Comprobación en verde 3/3
después de `pip install --user -r scripts\requirements.txt` (faltaba `requests`).
El cron siguió publicando sin PC (datos del 23, 24 y 25-10). La sesión de GitHub
se rehízo desde una terminal abierta desde Inicio: la que abre una sesión de
Claude hereda `GCM_INTERACTIVE=never` y no puede iniciarla (ver CLAUDE.md). El
usuario cambió la contraseña de GitHub; no se ha mirado en el registro de
seguridad.

**Queda abierto:** nada de la reinstalación. La fase C (MW4) sigue igual: la
avisa `detectar_mw4()`, y si el 15-11-2026 no ha saltado, se mira a mano.
**No comprobado:** la web a ojo en el navegador; solo el JSON publicado.

---

## 2026-10-05 — Repaso a la vuelta: tres semanas funcionando solo

Primera ventana desde el 15-09. Repaso desde Worker, sin tocar código.

### ✅ Lo que se comprobó

| Qué | Resultado |
|---|---|
| Commits del bot | 20 seguidos, del 15-09 al 04-10, ningún día perdido |
| JSON publicado | `generated_at` 2026-10-04T14:18Z, sin warnings, 5 modos, ninguno `stale`, 67 armas con accesorios |
| Temporada | pasó sola de «Season 5 Reloaded» a **«Season 6, 2026»** |
| Modern Warfare 4 | ningún slug `-mw4` todavía; normal, sale el 23-10 |
| `scripts\comprobar.ps1` | los tres pasos en verde, código 0 |
| Avisos de otros proyectos | ninguno nuevo |

**Un commit local sin subir:** `CLAUDE.md: nombres nuevos de los dos accesos directos`,
del 15-09. Solo documentación. Rebasado sobre los 20 del bot y subido (`eb36b86`).

**Puesta al día de la documentación**, que se había quedado atrás: el «Pendiente» de
`CLAUDE.md` seguía dando las fases A y B por sin confirmar (se cerraron el 10-09), y la
ficha de `_CONTRATOS` seguía diciendo que en Gamer no hay Python y que los tres pasos de
la comprobación usan Python (las dos cosas dejaron de ser ciertas el 10-09).

### ⚠️ Sigue abierto, y es del usuario

- **La contraseña de GitHub sigue sin cambiar.** Pegada en el chat el 2026-08-20 y otra
  vez hoy. El registro de seguridad de GitHub no tiene ningún cambio de contraseña.
  Cambiarla es cosa del usuario, en `github.com/settings/security`.

### ✅ Cerrado hoy

- **El correo de fallos de GitHub está activado**, mirado en
  `github.com/settings/notifications` con la sesión que el usuario abrió en Chrome:
  *Actions* → «Email (Failed workflows only)». Pendiente desde el 2026-09-14. Nunca ha
  llegado uno porque los 20 runs desde el 15-09 están en `success`; tampoco hay ningún
  correo de GitHub en el Gmail desde entonces, que cuadra.

### Lo que viene

La fase C, cuando salte el detector de MW4 (noviembre). Si el 15-11-2026 no ha saltado,
mirar wzstats a mano. Nada más que hacer hasta entonces.

---

## 2026-09-14 — Auditoría de autonomía: listo para funcionar solo desde el 16-09-2026

El usuario avisó de que a partir del **16-09-2026** el proyecto va a funcionar **sin
Claude**. Se repasó, comprobando y no suponiendo, todo lo que tiene que andar solo.

### ✅ Lo que se comprobó y está bien

| Qué | Resultado |
|---|---|
| Cron de GitHub, runs #37 a #40 (11 al 14 de septiembre) | los cuatro en verde, los tres jobs cada día, `avisar` incluido |
| JSON publicado en Pages | `generated_at` 2026-09-14T12:40Z, sin warnings, 5 modos y 5 listas de ventajas, ninguno `stale`, 66 armas con accesorios |
| `scripts\comprobar.ps1` desde Worker | los tres pasos en verde, código 0 |
| Repaso de las 09:00 en Worker | corrió hoy y **Warezone sale «bien»** (falla por otros proyectos, no por este) |
| Correo de GitHub | llega a la cuenta Gmail del usuario: hay un correo de GitHub del 2026-08-20 en esa bandeja |
| Copia local | al día con `origin/main` tras `git pull --rebase` (traía los cuatro commits del bot) |

**El arreglo del 10-09 funciona en producción:** cuatro días seguidos con el job
`avisar` corriendo después del despliegue y en verde.

**Un dato que conviene saber y no es un fallo:** el cron está a las 06:10 UTC pero
GitHub lo lanzó entre las **10:40 y las 12:37 UTC** esos cuatro días. Es el retraso
normal de GitHub en horas cargadas; el margen de 3 días de la comprobación lo absorbe.

### ⚠️ Lo que NO se pudo comprobar, y le toca al usuario

**Que la cuenta de GitHub tenga activado el correo de workflows fallidos.** Es la
única alerta rápida del proyecto y **nunca se ha visto llegar**, porque en 40 runs no
ha habido ningún `failure` (el #34 fue `cancelled`, que no manda correo). El navegador
de Worker no tiene sesión abierta en GitHub, así que no se pudo mirar. Es un vistazo:
`github.com/settings/notifications` → *Actions* → que esté marcado el correo para
*failed workflows only*. GitHub lo trae activado por defecto.

### 📝 Lo que se dejó escrito para operar sin Claude

Sección nueva en `README.md`, **«Qué hacer tú cuando llegue un aviso»**, con los cuatro
casos que pueden pedir una mano y cómo resolverlos desde github.com sin programar:
relanzar el workflow si `deploy` se corta, qué hacer (nada) si `avisar` falla por un
modo conservado, cómo apagar el aviso de Modern Warfare 4 cambiando una línea con el
editor web de GitHub, y qué mirar si el cron aparece deshabilitado.

**La fase C sigue siendo de noviembre y sigue necesitando a alguien.** Lo que ya no
necesita a nadie es *enterarse* (el detector avisa por cabecera y correo) ni *apagar
el aviso* (una línea). Los mapas, modos y textos nuevos se harán cuando el usuario
vuelva a abrir una ventana.

### Lo que NO se ha tocado

Ni código, ni workflow, ni datos. Solo documentación: `README.md`, esta bitácora y la
ficha de `_CONTRATOS`. El push de `.md` no dispara el workflow.

---

## 2026-09-10 — Verificación desde Gamer: fases A y B cerradas, y dos cosas rotas

Primera sesión desde el **Windows Gamer**, que es justo lo que faltaba para cerrar
las fases.

### ✅ Las fases A y B quedan cerradas

Abierta la web publicada en el navegador de Gamer y leído el DOM:

| Qué había que confirmar | Resultado |
|---|---|
| Versión de interfaz en el pie | `interfaz 2026-09-08c`, coincide con `UI_VERSION` |
| Nivel del arma en las tarjetas del día | presente en las tres («NIVEL DE ESTA ARMA (0–34)») |
| Sección «Ventajas meta por ranura» (fase B) | presente, Perk 1/2/3 con META y A |
| Cabecera con el juego base (fase A) | «Warzone · Black Ops 7 · Season 5 Reloaded, 2026» |
| Textos de desbloqueo (fase A) | «subir Dravec 45», «Armería», «Nv. 12» |

**No hay PWA instalada en Gamer**, así que no hay caché vieja que pueda engañar.

### 🔧 En Gamer no hay Python (y eso rompía el panel)

Ni instalación, ni registro, ni `py`: lo que responde a `python` es el señuelo de
0 bytes de la Microsoft Store. Por eso el acceso directo **«Panel de Warezone»**
—que lanzaba `python -m http.server 8765` sobre `docs/`— escribía su mensaje y
moría. **Arreglado con autorización del usuario**: ahora abre directamente la web
publicada, sin Python ni servidor. Probado, abre el panel en Brave.

El servidor local sigue siendo útil, pero **solo en Worker** y solo para probar
cambios antes de publicarlos. Nunca fue la forma de mirar el panel.

**Queda abierto:** `scripts\comprobar.ps1` da **falsa alarma triple en Gamer**,
porque sus tres pasos llaman a `python -B`. Salen los tres en rojo con el proyecto
perfectamente sano. El propio script ya evita ese mal con la falta de red («no
concluyente», no cuenta como fallo); le falta hacer lo mismo con la falta de Python.

### 🔴 El despliegue de hoy expiró, y no avisó nadie

Lo gordo del día. El cron de las 06:10 UTC corrió (run #34) y:

- `build` → **success**: raspó y commiteó `adbab17` (`meta: actualizacion 2026-09-10`)
- `deploy` → **cancelled**: `deploy-pages@v4` estuvo `in_progress` de 11:15:47 a
  11:25:50 — **exactamente los 10 minutos** de `timeout-minutes: 10` del job
- `avisar` → **skipped**, porque depende de `deploy`
- El despliegue de Pages figura en estado **`error`**

Resultado: **los datos de hoy están en `main` pero no publicados**. La web sirve los
de ayer (1,0 días de antigüedad; el límite son 3, así que no es urgente).

**El agujero de verdad es el silencio.** GitHub manda correo de los runs en
`failure`, no de los `cancelled`; y `avisar`, que es quien debía chillar, se saltó
por `needs: deploy`. Es el modo de fallo que este proyecto tiene escrito como el
peligroso —«la web sigue en pie con datos viejos y nadie se entera»— pero por una
vía no prevista: **no falla el raspado, falla el publicado**. La comprobación de las
09:00 tampoco lo caza hoy: juzga por antigüedad y 1 día está dentro del límite; lo
vería al tercer día.

### ✅ Arreglado ese mismo día, con las tres decisiones del usuario

**1. El workflow ya avisa cuando el despliegue falla.** `avisar` lleva ahora
`if: always()` y un primer paso que falla si `deploy` no acabó en `success`. Sin
`always()`, ese job se saltaba justo el día en que había algo que contar. Efecto
secundario aceptado: cancelar un run a mano también manda correo; se prefiere eso
al silencio.

**2. `comprobar.ps1` ya no da falsa alarma sin Python.** Los pasos 1 y 2 se omiten
diciéndolo, y el **paso 3 —el único que mira el producto de verdad— pasó a
PowerShell**, así que se comprueba igual en las dos máquinas. De paso se fue la
sonda de Python embebida en un heredoc y su fichero temporal: una pieza menos.

**3. Y esa reescritura tenía un bug, que la prueba destapó.** `ConvertFrom-Json` no
deja `generated_at` como texto: lo convierte a `[datetime]`. Al re-parsearlo con
`[datetimeoffset]::Parse()` se pasaba por texto con la cultura de la máquina
(es-ES, `dd/MM`) y se leía con la invariante (`MM/dd`): **`02/09` se interpretaba
como 9 de febrero**, y un JSON de hace 8 días daba «213 días». No se veía a simple
vista porque la fecha de ese día, `09/09`, es simétrica. **El caso peligroso es el
contrario**: una marca vieja leída como reciente, con el cron parado y sin avisar.
Arreglado, y anotado en `CLAUDE.md` porque se reintroduce solo.

**Comprobado que sabe fallar**, que es la mitad que suele faltar: siete JSON falsos
—cron parado, warning, un modo de menos, un modo `stale`, `generated_at` ilegible,
JSON sano y **una fecha reciente pero ambigua (día ≤ 12)**, que es el que caza el
bug de arriba— y los siete se comportan como deben.

### ✅ Publicado y verificado el mismo día

El push de los tres commits disparó el **run #35** (evento `push`, así que no volvió
a raspar: solo validó y publicó). **Los tres jobs en verde, `avisar` incluido** —el
que ahora corre con `if: always()`—, y la web pasó a servir los datos de hoy
(`generated_at` 2026-09-10T11:15:37Z). La comprobación declarada sale **0** desde
Gamer, con los dos pasos locales omitidos por falta de Python y el paso 3 en verde.

**Una traba que costó encontrar y conviene recordar:** el `git push` se colgaba dos
minutos y expiraba, tanto desde Claude Code como desde `!`. La causa es que **en
Gamer no hay ninguna credencial de GitHub guardada** (en Worker sí): Git Credential
Manager intentaba abrir su ventana de autenticación y nadie la atendía. Se resolvió
lanzando el push desde una **ventana de PowerShell normal**, fuera de Claude Code,
donde sí se puede responder al navegador. Queda guardada: en este PC ya no la pedirá.

### 🖥️ Y a partir de hoy, Warezone se gestiona entero desde Gamer

Petición del usuario ese mismo día. La pregunta que hizo era la buena —«¿o son
cosas que conviene hacer desde Worker porque se comparten con más proyectos?»— y
**la respuesta, comprobada y no supuesta, es que no arrastra a nadie**:

- Este proyecto es **estanco**: no depende de ningún otro y nadie depende de él.
- Su cron vive en **los servidores de GitHub**, no en ningún PC.
- **Python no se comparte por el disco `F:`**: es una instalación local de cada
  Windows. Tenerlo en los dos no le quita nada a ninguno.
- **En Gamer no corre ninguna tarea programada de la casa** (verificado): el repaso
  de las 09:00 y el respaldo de las 03:00 siguen en Worker, y ahí se quedan, porque
  esos sí sirven a todos los proyectos.

Instalado **Python 3.12.10** con winget (`--scope user`), la misma versión que usa
el robot de GitHub, para que lo que se pruebe aquí se comporte igual que allí. Más
`requests` y `beautifulsoup4`. Verificado en esta máquina:

| | |
|---|---|
| `pruebas.py` | **81 pruebas, todas pasan** |
| `validar_meta.py` | OK: 5 modos, 619 armas, 66 con accesorios, 77 ventajas |
| `comprobar.ps1` | **los tres pasos en verde**, «Warezone: bien», código 0 |
| `scrape.py --simular` | raspa wzstats: 249 armas, 15 ventajas, sin escribir nada |
| servidor de pruebas | sirve `index.html` y `meta.json` de la copia local |

**Dos accesos directos, con dos oficios distintos**, para que no se confundan:
**«Panel de Warezone»** abre la web publicada (uso diario, no necesita nada) y
**«Warezone - servidor de pruebas»** levanta el servidor local para ver un cambio
antes de subirlo. La lógica del segundo vive en `scripts\servidor-pruebas.ps1`, no
dentro del `.lnk`: así está versionada y, si algún día falta Python, lo dice a la
cara en vez de morir con el mensaje críptico de la Microsoft Store.

**Dos trampas anotadas en `CLAUDE.md` porque reaparecen:** que `python.exe` puede
ser un fichero de **0 bytes** que solo abre la Store (y `Get-Command` lo da por
bueno), y que tras instalar Python **el PATH no se recarga en las ventanas ya
abiertas** — hay que abrir una nueva o el señuelo sigue ganando.

### ❓ «¿Por qué me recomienda armas que no puedo desbloquear?»

Pregunta del usuario al final del día, con un ejemplo concreto: el **FG42**, que
viene del **pase de batalla T5 de Black Ops 7** y es **tier S en los cuatro modos**,
así que la web se lo propone constantemente.

**Se investigó en la fuente antes de decidir nada.** Las únicas etiquetas que
wzstats usa son `Level N`, `Armory`, otra arma, `Prestige` y el desafío semanal, y
**todas hablan del accesorio, ninguna del arma**. Las claves por arma del JSON
tampoco traen el origen. O sea: **el dato no existe en la fuente**, igual que ya
pasaba con «qué armas posee el jugador».

**Decisión del usuario: no se hace tabla de orígenes a mano.** Se valoró anotar las
~25 del top y se descartó por dos motivos, y el segundo pesa más que el primero:
caduca en noviembre con MW4, y sobre todo **nadie tiene el dato** — ni el modelo
(Black Ops 7 es posterior a lo que sabe) ni el usuario, que no va a mirar arma por
arma. Escribirla habría sido inventarla, y este proyecto no inventa datos.

Lo que cubre el hueco es el botón **«No la tengo»**, que ya existe y es reactivo: se
marca cuando aparece una que no tienes, sin inventario previo. El panel decía «de
momento cuento con que tienes todas», así que **no había ninguna marcada**.

**Cabo suelto para la fase C:** en el CSS de wzstats existen las clases
`unlock-battlepass` y `unlock-event`, con estilos definidos y **hoy sin usar**. Si
las estrenan con Modern Warfare 4, el dato llegaría solo y `parse_builds` lo
recogería sin tocar nada. Merece una mirada en noviembre.

---

## 2026-09-08 — Ajuste después de las fases: el nivel del arma, donde se ve

El usuario abrió su panel y **no encontró dónde poner el nivel del arma**. No era
un fallo: estaba dentro de la ficha desplegada de cada arma, en el ranking, que
es donde tenía sentido técnico pero no donde se busca. Arreglado: el campo sale
ahora **en las tarjetas de «Tu equipamiento de hoy»**, justo debajo de los
accesorios que dicen «Nv. 37», que es donde se está mirando cuando surge la
pregunta. En «A por la siguiente» no, que son armas que todavía no tiene.
`UI_VERSION` a `2026-09-08c`, `sw.js` a `armeria-v7`.

**Decidido en el mismo momento, por el usuario:** el **nivel de jugador** (el
general, distinto del nivel de cada arma) **sigue aplazado a la fase C de
noviembre**, como estaba en el plan. El motivo: para que ese número sirva hace
falta una tabla a mano de qué arma se abre a qué nivel, y esa tabla caduca con
Modern Warfare 4. No está descartado, está esperando a la tabla que sí valdrá.

---

## 2026-09-08 — Fase B ejecutada (opus · high)

La web ya dice **qué ventajas (perks) llevar**, en una sección nueva «Ventajas
meta por ranura» junto al equipamiento del día: META y A por cada ranura
(Perk 1, 2, 3 y la «Speciality» de Black Ops 7).

**El hallazgo que cambió el plan.** El plan pedía dos listas, una «de Warzone» y
otra «de BO7». Al mirar las páginas de verdad resultó que **wzstats publica una
tier list de ventajas por cada modo, y las cinco son distintas entre sí**: entre
Battle Royale y Resurgence —los dos modos que el usuario juega— cambian cuatro
ventajas de sitio (Quick Fix y Berserker son META en Resurgence y bajan a A en
Battle Royale; Scavenger y Field Medic al revés). Con dos listas, tres de los
cinco modos habrían enseñado el dato de otro modo. Así que hay **una lista por
modo**, que además encaja con cómo ya estaban definidos los modos en el scraper:
cada uno tiene su `perks_url` y el JSON guarda `perks[<id de modo>]`. Cuesta 5
peticiones más al día sobre las ~70 de siempre.

Lo hecho, con las 81 pruebas en verde, el validador OK y el JS comprobado con
esprima:

- **B1.** `parse_perks()` en `scrape.py`. Trampas nuevas anotadas en `CLAUDE.md`:
  los tiers empiezan en **META** (no en S), la clase del tier va junto a
  `tier-header` y **en orden variable**, y el `.tier-content` es **hermano** de la
  cabecera, no descendiente.
- **Comprobado lo que el plan mandaba comprobar:** las pestañas (Lethal,
  Tactical, Wildcards, Field Upgrades) **no vienen en el mismo HTML**, cada una
  es una URL propia. Hoy no se raspan; sus rutas quedan anotadas en `CLAUDE.md`
  por si algún día hacen falta, y por eso el campo `kind` existe aunque hoy valga
  siempre `"perk"`.
- **B2.** `payload["perks"]`, con `recuperar_perks()`: si una página falla se
  conserva la del día anterior con `stale`/`stale_since` y se avisa. Misma regla
  de siempre: nada que falle borra un dato bueno.
- **B3.** Invariantes en `validar_meta.py` (tiers META/A/B/C/D, ranura y tipo
  válidos) y pruebas del parser con un recorte real de HTML. **Quedarse sin
  ventajas es una nota, no un error**: un fallo ahí no puede impedir que se
  publiquen las armas, que son lo principal.
- **B4.** La sección en la web, con aviso si el dato viene del día anterior.
- **B5.** `CLAUDE.md` y `resumen.md` al día; `sw.js` a `armeria-v6` y
  `UI_VERSION` a **`2026-09-08b`** — con letra, porque es la segunda publicación
  del mismo día y desde Gamer las dos se leerían igual.

Como en la fase A, hubo que **regenerar `meta.json`** antes de commitear: el
workflow no rasca en un `push` y ahora se exige la clave `perks`. El JSON pasa de
709 a 718 KB (77 ventajas).

**Falta cerrar la fase:** verificación desde el **Windows Gamer**. Que el pie
diga «interfaz 2026-09-08b» y que aparezca la sección «Ventajas meta por ranura».

**Siguiente:** Fase C (fable · high), pero **es de noviembre de 2026**, cuando
wzstats pase Warzone a Modern Warfare 4. La avisa sola el detector de la fase A;
no hay nada que hacer hasta entonces.

---

## 2026-09-08 — Fase A ejecutada (sonnet · high)

Hecho, con `python scripts/pruebas.py` (66 pruebas, todas pasan),
`python scripts/validar_meta.py` (OK, sin avisos) y el chequeo de sintaxis del
JS con esprima, todos en verde:

- **A1.** `Week N Challenge` ya no sale como «subir Week 2 Challenge»: ahora
  «Desafío semana 2». Añadido `Apex` (accesorio de Modern Warfare 4).
- **A2.** Cada accesorio tiene un chip `.req` clicable que despliega el texto
  de «¿cómo se desbloquea?» (`UNLOCK_HELP` en `index.html`), con los textos del
  informe. Comprobado a mano en el navegador (nivel, Armería, desafío semanal,
  vacío).
- **A3.** Campo «Nivel de esta arma» en la ficha desplegada. Con el nivel
  puesto, los accesorios ya alcanzados se marcan `done` (✓) y la build dice
  «te faltan N accesorios (M niveles hasta el último)». Probado en el
  navegador: nivel 10 en la 1911 marcó Nv. 4 y Nv. 10 como hechos y calculó
  bien los que faltan.
- **A4.** `UI_VERSION = "2026-09-08"` visible en el pie, junto al sello de
  datos. `VERSION` de `sw.js` subido a `armeria-v5`.
- **A5.** Cabecera con el juego base («Warzone · Black Ops 7 · Season 5
  Reloaded, 2026»). `BASE_GAME` en `scrape.py` y `detectar_mw4()` comprueban
  si wzstats ya sirve armas de MW4 en los modos de Warzone; si es así, avisan
  en `payload["warnings"]`. **De paso se corrigió que `renderAvisos()` nunca
  leía `DATA.warnings`**: sin eso, este aviso nuevo (y cualquier otro del
  scraper que no fuera la frescura o el modo actual) no habría llegado nunca a
  la cabecera de la web. Comprobado hoy: `detectar_mw4()` no encuentra ningún
  slug `-mw4` todavía, como toca antes de noviembre.
- **A6.** `CLAUDE.md` al día (formato del JSON, `reqLabel`/`unlockHelp`, juego
  base, «Pendiente»).

**Para publicar el cambio de código hacía falta regenerar `meta.json`**: el
workflow, en un `push`, no vuelve a raspar (solo valida y despliega), y el
`meta.json` de ayer no traía `base_game`. Se lanzó `python scripts/scrape.py`
completo (619 armas, 66 con accesorios) antes de commitear, para que el `push`
no rompiera `validar_meta.py`.

**Falta cerrar la fase:** verificación desde el **Windows Gamer** (arranca en
`E:`). Cuando el usuario abra el panel publicado desde ahí, tiene que
confirmar dos cosas: que el pie dice «interfaz 2026-09-08» y que puede
desplegar la ayuda de un accesorio o poner el nivel de un arma. La fase no se
da por cerrada sin ese OK.

**Siguiente:** la fase B, hecha ese mismo día (arriba).

---

## 2026-09-08 — Informe que dio origen al plan por fases

El usuario preguntó si la web puede detectar sola su nivel y sus desbloqueos,
explicar a un novato cómo desbloquear cada cosa, recomendar ventajas por estilo, y
qué es la «zona nueva» de Warzone. La respuesta completa está en
[`documentacion/informe-2026-09-08-nivel-desbloqueos-ventajas-zodiac.md`](documentacion/informe-2026-09-08-nivel-desbloqueos-ventajas-zodiac.md).
En corto:

- **Detección automática: imposible.** Activision no publica desbloqueos por ninguna
  vía; lo viable es pedir dos números (nivel de jugador y nivel del arma) y deducir.
- **Explicar el desbloqueo: sí, el dato ya está en el JSON.** Falta texto. Dos
  etiquetas salen mal hoy («subir Week 2 Challenge») y otra saldrá mal en noviembre («Apex»).
- **Ventajas: raspables de wzstats** (tres tier lists, misma estructura que las de
  armas). La parte «por estilo» sería tabla a mano.
- **La zona nueva es Zodiac** (Resurgence, solo en la beta de MW4 del 28-08 al 01-09).
  **Modern Warfare 4 sale el 23-10-2026 y en noviembre Warzone cambia de juego base:**
  todo lo hecho a mano sobre Black Ops 7 caduca entonces. Recomendación: hacer ahora
  solo lo que no caduca (textos, dos números, cabecera con el juego base) y el resto
  después de noviembre.

**No se ha tocado código.** El usuario aprobó el planteamiento ese mismo día y pidió
ejecutarlo **por fases, decidiendo modelo y potencia antes de cada una**. El plan, con lo que
hace cada fase y con qué modelo, está en
[`documentacion/plan-2026-09-08-fases.md`](documentacion/plan-2026-09-08-fases.md):

- **Fase A** (sonnet · high): textos de desbloqueo, etiquetas, nivel del arma, versión visible,
  juego base en cabecera y el detector del cambio a MW4. Es la siguiente.
- **Fase B** (opus · high): ventajas raspadas de wzstats.
- **Fase C** (fable · high): **noviembre de 2026**, cuando wzstats pase Warzone a Modern
  Warfare 4. La avisa sola el detector de la fase A.

**Verificación desde Gamer:** el usuario usa el panel desde el Windows Gamer (`E:`), no desde
este. Cada fase se cierra cuando él la ve allí. Comprobado hoy: lo publicado es byte a byte lo
del repositorio, y el service worker carga red primero, así que Gamer ve lo publicado al abrir.

---

## ✅ Subido y publicado

**Ya no queda nada pendiente de subir.** Las dos auditorías están en GitHub y la
web publicada las sirve. Verificado el 2026-08-21 desde fuera, sin fiarse del
repositorio local:

| Comprobación | Resultado |
|---|---|
| `git status -sb` | `main...origin/main`, sin commits por delante ni por detrás |
| HEAD remoto | `825e0bf`, el mismo que el local |
| La web en vivo | enseña la sección **«Comparar dos armas»**, que no existía antes |
| `data/meta.json` publicado | `generated_at` **2026-08-21T10:11:31Z**, temporada `Season 5 Reloaded, 2026` conservada, y los campos nuevos `imagen` y `desde` presentes |

El robot hizo su actualización diaria (`c24e394`) mientras la auditoría estaba en
curso y se juntó con ella antes del push: se conservó el `meta.json` local, tres
horas más nuevo y con las imágenes y la antigüedad, y los movimientos del meta de
ambos se unieron (resultaron ser los mismos 20).

**Lo que sigue sin verse:** la ejecución del **cron** con los tres trabajos
encadenados (`build` → `deploy` → `avisar`). El push solo despliega, no raspa, así
que el workflow completo no se estrena hasta las **06:10 UTC**. Conviene mirar la
pestaña *Actions* de GitHub esa mañana. Aquí no se puede comprobar: `gh` no está
instalado.

---

## Estado actual

Publicado y funcionando en https://zeusente.github.io/warzone-armeria/
Se actualiza solo cada mañana a las 06:10 UTC.

Qué hace la web **con los cambios ya commiteados**:

- recomienda tres armas (corta, larga, francotirador) por modo, estilo y mando o
  teclado, con los accesorios exactos, el requisito de desbloqueo y el código de
  canje;
- deja **buscar cualquier arma** del modo, no solo las 20 mejores;
- **compara dos armas** lado a lado y dice cuál te conviene y por qué;
- dice **cuánto lleva cada arma en su tier** («3 semanas en S»);
- enseña **la foto** de todas las armas del top, no solo de las diez primeras;
- deja marcar las que no tienes («todavía no», no un descarte) y ordena las que
  faltan por lo que aportarían;
- **funciona sin cobertura** una vez instalada en el móvil;
- avisa cuando los datos son viejos o cuando un modo viene del día anterior.

## Qué se hizo en las dos auditorías

**Primera vuelta, 2026-08-20** —
[informe](documentacion/auditoria-2026-08-20.md). Se arreglaron tres formas de
mentir o morir de la web (página en blanco si el modo guardado desaparecía, botón
«copiar» que decía "copiado" sin copiar, modo caído que desaparecía en silencio)
y se añadieron: modo sin conexión, buscador de armas, modo de prueba en el
scraper, validador del JSON y 35 pruebas automáticas.

**Segunda vuelta, 2026-08-21** —
[informe](documentacion/auditoria-2026-08-21.md). Empezó comprobando que lo
anterior fuera cierto (lo era) y siguió mirando **los datos generados**, que es
donde estaba lo gordo: de 615 armas solo 27 tenían foto. Se arreglaron siete
cosas más —entre ellas que compartir el enlace por WhatsApp no funcionaba y que
un fallo de wzranked empeoraba la cabecera de la web— y se añadieron las tres
capacidades nuevas: fotos, antigüedad en el tier y comparador. Las pruebas
pasaron de 35 a 57.

## Decisiones tomadas (y por qué)

- **`docs/` no se renombró.** El estándar de proyectos reserva `docs/` para
  documentación, pero aquí es la raíz que publica GitHub Pages. La documentación
  vive en `documentacion/`. Renombrarla obligaría a tocar el workflow.
- **El gamertag salió del código.** El repo y la web son públicos; el valor por
  defecto es genérico y el de cada uno se guarda en su navegador. El anterior
  sigue en el historial de git: se decidió no reescribir la historia por eso.
- **Un push ya no vuelve a raspar wzstats**, solo republica.
- **Nada que falle borra un dato bueno.** Vale para los modos, para los
  accesorios, para las imágenes y —desde hoy— para el nombre de la temporada: si
  la fuente no contesta, se conserva lo de ayer y se avisa.
- **Las fechas no se inventan.** La antigüedad en el tier solo se escribe cuando
  se puede demostrar; si no hay historia, la web no enseña nada en vez de decir
  que toda la meta acaba de cambiar.
- **No se construyen URL de imagen** a partir del nombre del arma: el sufijo de
  versión no es deducible. Solo se guardan las que wzstats publica.
- **Sin dependencias nuevas.** Las pruebas usan `assert` y no `pytest`;
  `requirements.txt` sigue siendo `requests` + `beautifulsoup4`.

## Próximos pasos sugeridos

1. **Vigilar la primera ejecución del cron** (06:10 UTC), que es lo único de las
   dos auditorías que todavía no se ha visto funcionar de verdad.
2. **Historial largo de la meta.** Hoy se sabe desde cuándo lleva un arma en su
   tier, pero no por dónde ha pasado. Un `docs/data/historico.json` con un
   registro por día permitiría enseñar la curva («lleva tres semanas cayendo»).
   Empezar por volcar en `scrape.py` un registro diario de tier por arma.
3. **Plan de desbloqueo.** La web ya sabe el requisito de cada accesorio
   (`Nv. 37`, `Armería`, `subir X`). Juntarlos en una lista de tareas —«para
   montar tu equipamiento de hoy te falta subir el AN-94 a nivel 37»— convertiría
   el dato en algo accionable dentro del juego.

## Fuera del proyecto, sin confirmar

- La contraseña de GitHub que se pegó en texto plano en el chat el 2026-08-20.
  **No está en ningún archivo del repositorio** (verificado otra vez hoy), pero
  conviene cambiarla si no se hizo ya.

## Cuarentena

`_CUARENTENA/` tiene cinco cosas para borrar cuando quieras, listadas en
[`_CUARENTENA/INDICE.md`](_CUARENTENA/INDICE.md). Ninguna hace falta. La carpeta
está en `.gitignore`: no se sube ni se publica.

---

## Cómo retomar esto en una ventana nueva

Abrir Claude Code en `F:\COMPARTIDO\Claude\Warezone`.

**Las fases A y B están hechas. La C es de noviembre de 2026** y la avisa sola el
detector (correo del workflow y cabecera de la web). Cuando
salte, o si el 15-11-2026 no ha saltado:

```
/model fable
/effort high
```

> Lee CLAUDE.md, resumen.md y documentacion/plan-2026-09-08-fases.md de esta carpeta y
> ejecuta la fase C del plan. Primera línea: modelo y potencia que tocan para esta fase; si no
> son los que hay, para y pídemelos antes de tocar nada.

Para solo mirar en qué punto está, sin ejecutar nada:

> Lee `CLAUDE.md` y `resumen.md` de esta carpeta y dime en qué punto está el
> proyecto y qué queda pendiente.
