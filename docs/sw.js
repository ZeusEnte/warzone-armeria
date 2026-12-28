/* Service worker de Armería.
 *
 * Objetivo: que la app instalada en el móvil siga sirviendo la última meta
 * descargada cuando no hay cobertura, sin quedarse nunca pegada a una versión
 * antigua cuando sí la hay.
 *
 * Estrategia:
 *   - HTML, JS y meta.json  -> red primero, caché como respaldo.
 *   - iconos y manifest     -> caché primero (no cambian y ahorran red).
 *
 * "Red primero" vale solo si lo que llega es nuestro: un error de GitHub o la
 * página de entrada del WiFi de un hotel (que contesta 200) no se guardan, y si
 * hay copia buena se enseña la copia.
 *
 * Al cambiar cualquier archivo de la web hay que subir VERSION: es lo que borra
 * la caché vieja y evita que un usuario se quede con la interfaz de antes.
 */
const VERSION = "armeria-v12";

// Lo mínimo para que la app arranque sin red. meta.json NO va aquí: se cachea
// solo cuando el usuario ya lo ha descargado una vez, y pesa 680 KB.
const BASICOS = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/favicon.ico",
];

// Sin la página no hay app: si falla, la instalación falla y sigue la versión
// anterior con su caché. Un icono que falte, en cambio, no importa.
const IMPRESCINDIBLES = ["./", "./index.html"];

// Con copia guardada no se espera más que esto a una red que no contesta.
const ESPERA_MS = 15000;

const DATOS = "./data/meta.json";

// Estos sí valen cacheados sin revalidar: no cambian de un día para otro.
const ES_ESTATICO = /\/(icons\/|manifest\.webmanifest$)/;

self.addEventListener("install", ev => {
  ev.waitUntil(
    caches.open(VERSION)
      .then(c => Promise.all(BASICOS.map(u =>
        fetch(u, {cache:"no-cache"}).then(async res => {
          if(!(await esNuestro(u, res))) throw new Error("no se pudo guardar " + u);
          await c.put(u, res);
        }).catch(e => { if(IMPRESCINDIBLES.includes(u)) throw e; }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", ev => {
  // caches.keys() trae las de todo zeusente.github.io, no solo las nuestras.
  ev.waitUntil((async () => {
    const viejas = (await caches.keys()).filter(k => k.startsWith("armeria-") && k !== VERSION);
    // Los datos guardados pasan a la caché nueva: si no, cada versión dejaba la
    // app sin nada que enseñar sin cobertura hasta la siguiente descarga.
    const nueva = await caches.open(VERSION);
    for(const k of viejas){
      const datos = await (await caches.open(k)).match(DATOS);
      if(datos && !(await nueva.match(DATOS)) && await esNuestro(DATOS, datos)) await nueva.put(DATOS, datos);
    }
    await Promise.all(viejas.map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", ev => {
  const req = ev.request;
  // Solo gestionamos lo nuestro: las imágenes de las armas viven en img.wzstats.gg
  // y las deja pasar el navegador como siempre.
  if(req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;

  if(ES_ESTATICO.test(new URL(req.url).pathname)){
    ev.respondWith(buscar(req).then(hit => hit || deLaRed(ev, req).then(r => r.res)));
    return;
  }
  ev.respondWith(redPrimero(ev, req));
});

// index.html solo vale de respaldo para una página: dado como meta.json parecería
// un dato roto.
async function redPrimero(ev, req){
  const guardado = await buscar(req) ||
    (req.mode === "navigate" ? await buscar("./index.html") : null);
  const red = deLaRed(ev, req);
  if(!guardado) return red.then(r => r.res, () => Response.error());
  let reloj;
  const tarde = new Promise(ok => { reloj = setTimeout(ok, ESPERA_MS, null); });
  const r = await Promise.race([red.catch(() => null), tarde]);
  clearTimeout(reloj);
  return r && r.bueno ? r.res : guardado;
}

// Descarga y, si es nuestro, guarda. waitUntil: sin él el navegador puede parar
// el service worker con la copia a medio guardar.
function deLaRed(ev, req){
  const p = fetch(req).then(async res => {
    // Una redirección la sigue el navegador; aquí no se puede mirar por dentro.
    if(res.type === "opaqueredirect") return {res, bueno: true, guardar: false};
    const bueno = await esNuestro(req.url, res);
    return {res, bueno, guardar: bueno, copia: bueno ? res.clone() : null};
  });
  ev.waitUntil(p.then(r => r.guardar ? caches.open(VERSION).then(c => c.put(req, r.copia)) : null)
                .catch(() => {}));
  return p;
}

function buscar(req){
  return caches.open(VERSION).then(c => c.match(req));
}

// Si la respuesta es de verdad de esta web, mirando lo que trae y no solo el 200.
async function esNuestro(url, res){
  if(!res || !res.ok || res.type !== "basic") return false;
  const ruta = new URL(url, self.location.href).pathname;
  try{
    if(ruta.endsWith("/data/meta.json")){
      const d = await res.clone().json();
      return !!(d && d.generated_at && d.modes && Object.keys(d.modes).length);
    }
    if(/(\/|\.html)$/.test(ruta)) return (await res.clone().text()).includes("armeria-perfil");
  }catch(e){ return false; }
  return !/text\/html/i.test(res.headers.get("content-type") || "");
}
