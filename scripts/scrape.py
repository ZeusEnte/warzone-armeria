"""Raspa la tier list de wzstats.gg y genera docs/data/meta.json.

Se ejecuta a diario desde GitHub Actions. Una sola peticion por pagina de meta
y otra por arma del top (con pausa entre ellas) para no castigar la web origen.

Para trabajar en el parser sin lanzar los cinco modos y ochenta fichas:

    python scripts/scrape.py --modo resurgence --sin-builds --simular

Ver todas las opciones con ``--help``.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import time
from datetime import date, datetime, timezone
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data" / "meta.json"

BASE = "https://wzstats.gg"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# Modos que seguimos. El orden es el de las pestanas en la web.
# "context" es como titula wzstats la build de ese modo dentro de la ficha del
# arma ("Best FG42 Loadout for Warzone Resurgence in Season 5").
# "perks_url" es la tier list de ventajas de ESE modo. wzstats publica una por
# modo y NO son la misma lista: comprobado el 2026-09-08, Battle Royale y
# Resurgence se intercambian cuatro ventajas entre META y A, y las dos Ranked
# van por su cuenta. Servir una sola para todos seria ensenar el dato de otro
# modo, que es justo lo que la web evita en las builds.
MODES = [
    {"id": "resurgence", "label": "Resurgence", "url": BASE + "/warzone/meta/resurgence",
     "context": "Warzone Resurgence",
     "perks_url": BASE + "/warzone-2/loadouts/best-perks-tier-list/resurgence"},
    {"id": "multiplayer", "label": "Multijugador (MW4)", "url": BASE + "/mw4/meta",
     "context": "Modern Warfare 4 Multiplayer",
     "perks_url": BASE + "/mw4/loadouts/best-perks-tier-list"},
    {"id": "resurgence_ranked", "label": "Resurgence Ranked", "url": BASE + "/warzone/meta/ranked/resurgence",
     "context": "Warzone Resurgence Ranked",
     "perks_url": BASE + "/warzone-2/loadouts/best-perks-tier-list/ranked/resurgence"},
    {"id": "multiplayer_ranked", "label": "MP Ranked (BO7)", "url": BASE + "/bo7/ranked/meta",
     "context": "Black Ops 7 Ranked",
     "perks_url": BASE + "/bo7/ranked/loadouts/best-perks-tier-list"},
    {"id": "battle_royale", "label": "Battle Royale", "url": BASE + "/",
     "context": "Warzone Battle Royale",
     "perks_url": BASE + "/warzone-2/loadouts/best-perks-tier-list"},
]

# Cuantas fichas de arma abrimos para sacar los accesorios completos. Cubrimos
# todas las S y A porque la web deja pinchar cualquier arma de la tabla y hay
# que tener su build lista. Nunca han pasado de 69 (134 dias mirados): el tope solo
# esta por si wzstats cambia algo y salen cientos, y si se llega a el, se avisa.
BUILD_BUDGET = 150
REQUEST_PAUSE = 1.5

# Tope de cada descarga. La pagina mas grande pesa 2,3 MB y tarda segundos: sin esto,
# una respuesta sin fin se come la memoria o los 20 minutos del job.
MAX_BYTES = 20_000_000
MAX_SEGUNDOS = 120

# Un fallo suelto de una ficha o de la temporada no avisa; a los 7 dias, si.
DIAS_SIN_RELEER = 7

TIER_ORDER = ["S", "A", "B", "C", "D", "E", "F"]

# Juego sobre el que corre Warzone hoy. Cambiado a Modern Warfare 4 el
# 2026-11-06, el dia que salio su temporada 1 y wzstats paso a servir sus armas
# en Warzone.
BASE_GAME = "Modern Warfare 4"

# wzstats marca las armas de cada juego en el slug ("m4-mw4", "knife-bo7"). Uno que
# no este aqui es un juego nuevo: hay que revisar BASE_GAME y MODES, y anadirlo.
JUEGOS_CONOCIDOS = {"mw4", "bo7"}
JUEGO_RE = re.compile(r"-((?:mw|bo)\d+)$")

# Los modos de Warzone (no los multijugador), para el detector de juego nuevo.
WARZONE_MODE_IDS = {"resurgence", "resurgence_ranked", "battle_royale"}

# Warzone ordena sus rankings por alcance ("Long Range") y Black Ops 7 por tipo
# de arma ("Assault Rifle"). Normalizamos ambos vocabularios a tres papeles para
# que la web pueda tratar todos los modos igual.
ROLE_BY_CATEGORY = {
    "long range": "largo",
    "assault rifle": "largo",
    "lmg": "largo",
    "br": "largo",
    "battle rifle": "largo",
    "close range": "corto",
    "sniper support": "corto",
    "smg": "corto",
    "shotgun": "corto",
    "pistol": "corto",
    "sniper": "sniper",
    "marksman": "sniper",
}

WEAPON_CLASSES = {
    "assault rifle", "smg", "lmg", "sniper", "marksman", "shotgun",
    "pistol", "br", "battle rifle", "special", "launcher", "melee",
}


class ErrorDeDescarga(RuntimeError):
    """No se pudo traer una pagina despues de los reintentos."""


def aviso(mensaje: str) -> None:
    """Mensaje a stderr. Los avisos tambien acaban dentro del meta.json."""
    print(f"   {mensaje}", file=sys.stderr)


def tier_rank(tier: str) -> int:
    """Menor es mejor. Los tiers desconocidos van al final."""
    return TIER_ORDER.index(tier) if tier in TIER_ORDER else len(TIER_ORDER)


def get(url: str, session: requests.Session, tries: int = 3) -> str:
    last = None
    for attempt in range(tries):
        try:
            tope = time.monotonic() + MAX_SEGUNDOS
            # timeout=45 solo cuenta el silencio entre trozos: el tope total es aparte.
            with session.get(url, headers=HEADERS, timeout=45, stream=True) as r:
                # Un 404 o un 403 no se arreglan esperando: reintentarlos solo gasta
                # tiempo y peticiones. El 429 si, que es "vas demasiado rapido".
                if 400 <= r.status_code < 500 and r.status_code != 429:
                    raise ErrorDeDescarga(f"{url}: HTTP {r.status_code}")
                r.raise_for_status()
                cuerpo = bytearray()
                for trozo in r.iter_content(65536):
                    cuerpo += trozo
                    if len(cuerpo) > MAX_BYTES or time.monotonic() > tope:
                        raise ErrorDeDescarga(f"{url}: respuesta demasiado grande o lenta, se corta")
            # La cabecera no siempre trae charset y los nombres llevan acentos
            # (JAGER 45, etc.), asi que forzamos utf-8.
            return cuerpo.decode("utf-8", errors="replace")
        except ErrorDeDescarga:
            raise
        except Exception as exc:  # red inestable en el runner
            last = exc
            if attempt < tries - 1:
                time.sleep(2 + attempt * 3)
    raise ErrorDeDescarga(f"no se pudo descargar {url}: {last}")


def txt(node) -> str:
    if node is None:
        return ""
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def slug_from(card) -> str:
    link = card.select_one("a[href*='/best-loadouts/']")
    if not link:
        return ""
    return link["href"].rsplit("/", 1)[-1]


def imagen_buena(url: str) -> str:
    """Solo imagenes del servidor de wzstats: la web las carga en el movil tal cual."""
    return url if url.startswith("https://img.wzstats.gg/") else ""


def parse_meta_page(html: str) -> list:
    """Devuelve las armas de una pagina de meta, con su tier y su ranking.

    Una cabecera que no se entiende ("B+ Tier") es un ValueError: main() conserva
    ese modo y avisa. Seguir leyendo metia sus armas en el tier de al lado o,
    con el tier "?", el validador tumbaba la publicacion de los cinco modos.
    """
    soup = BeautifulSoup(html, "html.parser")
    tier_list = soup.select_one(".tier-list")
    if tier_list is None:
        return []

    weapons = []
    # El primer bloque no pone "S Tier" sino "Warzone Meta" (o el juego que sea).
    current = "S"
    seen_header = False

    for el in tier_list.descendants:
        if not hasattr(el, "get"):
            continue
        classes = el.get("class") or []

        if "tier-header" in classes:
            label = txt(el)
            m = re.fullmatch(r"([SABCDEF])\s*tier", label, re.I)
            if m:
                current = m.group(1).upper()
            elif seen_header or not re.search(r"\bmeta$", label, re.I):
                raise ValueError(f"cabecera de tier desconocida: {label[:40]!r}")
            seen_header = True
            continue

        if "loadout-container" not in classes:
            continue

        name = txt(el.select_one(".loadout-content-name > div"))
        if not name:
            continue

        positions, tags = [], []
        for tag in el.select(".loadout-tags .loadout-tag"):
            rank_el = tag.select_one(".rank")
            label = txt(tag)
            if rank_el:
                rank_txt = txt(rank_el)
                label = label.replace(rank_txt, "").strip()
                try:
                    rank = int(rank_txt.lstrip("#"))
                except ValueError:
                    rank = 99
                positions.append(
                    {
                        "range": label,
                        "rank": rank,
                        "role": ROLE_BY_CATEGORY.get(label.lower(), "otro"),
                    }
                )
            else:
                tags.append(label)

        # En BO7 la categoria del ranking ya es el tipo de arma y no hay etiqueta
        # suelta, asi que la reutilizamos para no dejar el tipo vacio.
        weapon_type = tags[0] if tags else ""
        if not weapon_type:
            weapon_type = next(
                (p["range"] for p in positions if p["range"].lower() in WEAPON_CLASSES), ""
            )

        img = el.select_one(".weapon-image-rank-container img")
        weapons.append(
            {
                "name": name,
                "slug": slug_from(el),
                "tier": current,
                "positions": positions,
                "weapon_type": weapon_type,
                "tags": tags,
                "image": imagen_buena(img["src"] if img is not None and img.has_attr("src") else ""),
            }
        )

    # La misma arma aparece una vez por cada categoria de rango en la que entra.
    merged = {}
    for w in weapons:
        key = w["slug"] or w["name"].lower()
        prev = merged.get(key)
        if prev is None:
            merged[key] = w
            continue
        have = {(p["range"], p["rank"]) for p in prev["positions"]}
        prev["positions"] += [p for p in w["positions"] if (p["range"], p["rank"]) not in have]
        if tier_rank(w["tier"]) < tier_rank(prev["tier"]):
            prev["tier"] = w["tier"]
        # La primera aparicion puede venir sin tipo, sin imagen o sin slug (segun
        # la categoria en la que salga); completamos con lo que traigan las otras.
        for campo in ("weapon_type", "image", "slug"):
            if not prev[campo] and w[campo]:
                prev[campo] = w[campo]
        for t in w["tags"]:
            if t not in prev["tags"]:
                prev["tags"].append(t)
    return list(merged.values())


CONTEXT_RE = re.compile(r"Loadout for (.+?) in Season", re.I)
TRACKED_CONTEXTS = {m["context"] for m in MODES}


def parse_builds(html: str) -> list:
    """Saca las configuraciones (accesorios) de la ficha de un arma.

    La ficha repite las mismas builds para cada modo, precedidas de un titulo
    ".one-build-full-title". Recorremos en orden de documento para saber a que
    modo pertenece cada configuracion.

    Hay dos disenos en la web: las armas nuevas envuelven cada build en un
    ".playstyle-card" con nombre ("Recommended", "SNIPER SUPPORT"...) y las
    antiguas (KAR98K y companyia) sueltan la lista de accesorios sin tarjeta.
    Lo que tienen en comun es el "ul.weapon-visual-no-image-container", asi que
    anclamos ahi y buscamos el nombre hacia arriba si existe.
    """
    soup = BeautifulSoup(html, "html.parser")
    builds = []
    seen = set()
    context = ""

    for el in soup.descendants:
        if not hasattr(el, "get"):
            continue
        classes = el.get("class") or []

        if "one-build-full-title" in classes:
            m = CONTEXT_RE.search(txt(el))
            context = m.group(1).strip() if m else ""
            continue

        if el.name != "ul" or "weapon-visual-no-image-container" not in classes:
            continue

        card = el.find_parent(class_="playstyle-card")
        label = (txt(card.select_one(".playstyle-text")) if card else "") or "Recommended"
        attachments = []
        # .prestige-slot lleva tambien .attachment-slot-no-image, un selector basta.
        for slot in el.select(".attachment-slot-no-image"):
            att_name = txt(slot.select_one(".attachment-name-no-image"))
            if not att_name:
                continue
            attachments.append(
                {
                    "slot": txt(slot.select_one(".slot-name-no-image")),
                    "name": att_name,
                    # "Level 37", "Armory", "Prestige" o el arma que hay que
                    # subir para desbloquearlo ("Peacekeeper MK1").
                    "unlock": txt(slot.select_one(".level-tag")),
                }
            )
        if not attachments:
            continue

        # El codigo de canje vive junto a la lista, no dentro de ella. Donde ya hay
        # dos listas, el codigo puede ser el de la build de al lado: mejor ninguno.
        code = ""
        node = el
        for _ in range(4):
            node = node.parent
            if node is None or len(node.select("ul.weapon-visual-no-image-container")) > 1:
                break
            found = node.select_one(".weapon-build-code")
            if found:
                code = txt(found)
                break

        key = (context, label, tuple(a["name"] for a in attachments))
        if key in seen:
            continue
        seen.add(key)
        builds.append(
            {"context": context, "label": label, "code": code, "attachments": attachments}
        )

    # Solo guardamos las builds de los modos que seguimos: la ficha trae ademas
    # Iron Gauntlet, Zombies y Black Ops Royale, que no usamos y ocupan sitio.
    tracked = [b for b in builds if b["context"] in TRACKED_CONTEXTS]
    return tracked or builds


# Las dos variantes de imagen de arma que sirve wzstats: la pequena que usa en
# los listados y la grande de la ficha. El sufijo "_versionN" (de la 1 a la 7, y
# a veces ausente) NO es deducible del slug, asi que no se construyen URL: solo
# se recogen las que wzstats haya escrito.
IMG_RE = re.compile(
    r"https://img\.wzstats\.gg/([^/\"'\s]+)/(gunDisplayLoadouts|gunFullDisplay)")
VERSION_RE = re.compile(r"_version\d+$")


def cosechar_imagenes(html: str) -> dict:
    """Indice slug -> URL de imagen con lo que traiga una pagina cualquiera.

    La lista de tier solo trae imagen del primer bloque (el tier S): las demas
    las carga el navegador despues, asi que no estan en el HTML que recibimos y
    el 96% de las armas se quedaba sin foto.

    La ficha de arma, que ya descargamos para los accesorios, si trae varias:
    la del arma en cuestion y un bloque de "armas alternativas" con las de
    otras, que sirven para rellenar armas cuya ficha ni siquiera abrimos.

    Los adornos de la ficha (skins) van como "<slug>-wzstats-<hash>", que no
    casa con ningun slug conocido: al indexar por el segmento limpio se
    descartan solos.
    """
    encontrado: dict = {}
    for segmento, variante in IMG_RE.findall(html):
        slug = VERSION_RE.sub("", segmento)
        # Los adornos ("kar98k-wzstats-d22486") no casan con ningun slug, pero se
        # descartan aqui para no llenar el indice de entradas que no sirven.
        if not slug or "-wzstats-" in slug:
            continue
        # La pequena es la que usa la web en las tarjetas; la grande solo se
        # guarda si no hay otra cosa.
        if variante == "gunDisplayLoadouts" or slug not in encontrado:
            anterior = encontrado.get(slug, "")
            if anterior and "gunDisplayLoadouts" in anterior and variante != "gunDisplayLoadouts":
                continue
            encontrado[slug] = f"https://img.wzstats.gg/{segmento}/{variante}"
    return encontrado


def rellenar_imagenes(modes: dict, indice: dict) -> int:
    """Pone imagen a las armas que no la traigan. Devuelve cuantas se rellenaron."""
    puestas = 0
    for modo in modes.values():
        if modo.get("stale"):
            continue
        for w in modo["weapons"]:
            if w.get("image") or not w.get("slug"):
                continue
            # El href viene codificado ("j%C3%A4ger-45") y la URL de imagen no.
            url = indice.get(unquote(w["slug"])) or indice.get(w["slug"])
            if url:
                w["image"] = url
                puestas += 1
    return puestas


def parse_max_level(html: str) -> int:
    """Nivel maximo del arma, para saber hasta donde hay que subirla."""
    soup = BeautifulSoup(html, "html.parser")
    for el in soup.select(".level-value"):
        raw = txt(el)
        if raw.isdigit():
            return int(raw)
    return 0


def detect_season(session: requests.Session) -> str:
    """La temporada sale de wzranked.com, que es un servidor ajeno mas.

    Si hoy no contesta devuelve "" y main() conserva la que ya teniamos: el literal generico
    empeoraria la cabecera de la web ("Temporada actual" donde ponia "Season 5
    Reloaded, 2026") y ese dato bueno se perderia para siempre. Misma politica
    que con los modos y los accesorios.
    """
    try:
        html = get("https://wzranked.com/games/call-of-duty-warzone/meta", session)
        # Solo el titulo de la pagina: en el texto puede salir una temporada vieja.
        text = txt(BeautifulSoup(html, "html.parser").title)
        m = re.search(r"Season\s+\d+(?:\s+Reloaded)?,?\s*20\d\d", text)
        if m:
            return m.group(0)
        aviso("aviso: wzranked no traia el numero de temporada")
    except Exception as exc:
        aviso(f"aviso: no se pudo leer la temporada ({exc})")
    return ""


def ficha_a_medias(hoy: list, ayer: list) -> str:
    """Por que las builds de hoy no son de fiar, o "" si lo son.

    Una ficha leida a medias no viene vacia, asi que se publicaba callada y pisaba la
    buena. Con estas reglas no habria saltado ninguna en los 141 datos guardados
    en git (20-08 a 27-12-2026). Los modos que faltan los mira modos_perdidos().
    """
    if any(not b["context"] for b in hoy):
        return "no se entiende de que modo es cada build"
    if not ayer:
        return ""

    def tamanos(builds: list) -> dict:
        t: dict = {}
        for b in builds:
            clave = (b["context"], b["label"])
            t[clave] = min(len(b["attachments"]), t.get(clave, 99))
        return t

    antes, ahora = tamanos(ayer), tamanos(hoy)
    # Una configuracion que ayer no estaba se mide con la mas corta de ayer.
    minimo = min(antes.values())
    if (any(n * 2 < antes.get(clave, minimo) for clave, n in ahora.items())
            or max(ahora.values()) * 2 < max(antes.values())):
        return "trae menos de la mitad de los accesorios que tenia"
    return ""


def modos_perdidos(leidas: dict, anteriores: dict, hoy: date) -> tuple[set, bool, list]:
    """Fichas de hoy que han perdido modos que seguimos y no son de fiar.

    Mirando una ficha sola no se sabe si llego cortada o si wzstats quito ese modo; mirando
    todas, si. wzstats los quita en bloque al cambiar de temporada (06-11 y 09-11-2026)
    y eso ni se conserva ni avisa: no hay nada que hacer. En cambio:

    - Si otras armas que tenian ese modo lo siguen trayendo, la ficha esta cortada: se
      conserva la buena. A los DIAS_SIN_RELEER se da por cierto que lo han quitado.
    - Si varios modos desaparecen a la vez de TODAS las fichas (o todos los que habia),
      ha cambiado la web: se conservan y main() los cuenta como fallos, que es lo que avisa.

    Devuelve (slugs que conservar, si ha cambiado la web, notas para el registro).
    """
    def seguidos(builds) -> set:
        return {b["context"] for b in builds or []} & TRACKED_CONTEXTS

    perdidos: dict = {}
    siguen, hay_hoy = set(), set()
    for slug, builds in leidas.items():
        ayer, ahora = seguidos((anteriores.get(slug) or {}).get("builds")), seguidos(builds)
        hay_hoy |= ahora
        siguen |= ayer & ahora
        for modo in ayer - ahora:
            perdidos.setdefault(modo, set()).add(slug)

    idos = {m for m in perdidos if m not in hay_hoy}
    cambio = len(idos) >= 2 or bool(idos and not hay_hoy)
    conservar, notas = set(), []
    for modo, slugs in sorted(perdidos.items()):
        if cambio and modo in idos:
            conservar |= slugs
        elif modo in siguen:
            conservar |= {s for s in slugs
                          if not vencido(anteriores[s].get("stale_since") or "", hoy)}
        else:
            notas.append(f"wzstats ya no trae accesorios de {modo} para {len(slugs)} armas que los tenian")
    return conservar, cambio, notas


def pick_for_builds(modes: dict, budget: int = BUILD_BUDGET) -> list:
    """Elige que armas merecen una peticion extra: las mejores de cada modo."""
    scored = {}
    for mode in modes.values():
        for w in mode["weapons"]:
            if not w["slug"] or w["tier"] not in ("S", "A"):
                continue
            best_rank = min((p["rank"] for p in w["positions"]), default=50)
            weight = (0 if w["tier"] == "S" else 100) + best_rank
            prev = scored.get(w["slug"])
            if prev is None or weight < prev[0]:
                scored[w["slug"]] = (weight, w["name"])
    ordered = sorted(scored.items(), key=lambda kv: kv[1][0])
    return [(slug, value[1]) for slug, value in ordered[:budget]]


# Las tier lists de ventajas no usan S/A/B/C/D como las de armas: la primera se
# llama META. La clase va junto a "tier-header" y el orden de las dos varia
# ("tier-header tier-meta" pero "tier-a tier-header"), asi que se busca cual de
# las clases es de tier en vez de mirar una posicion fija.
PERK_TIERS = {"tier-meta": "META", "tier-a": "A", "tier-b": "B", "tier-c": "C", "tier-d": "D"}


def parse_perks(html: str) -> list:
    """Saca las ventajas de una tier list de wzstats.

    Estructura (comprobada el 2026-09-08 en las cinco paginas que usamos):

        .tier-list
          <app-tier-header>  .tier-header.tier-meta  ->  "META"
          .tier-content        .tierlist-card
                                 .content-name  ->  "Sprinter"
                                 .content-tag   ->  "Perk 2"

    El ".tier-content" es HERMANO del bloque de la cabecera, no descendiente,
    asi que hay que subir buscandolo igual que se hace con el codigo de canje.
    """
    soup = BeautifulSoup(html, "html.parser")
    items = []
    vistos = set()

    for cabecera in soup.select(".tier-header"):
        tier = next((PERK_TIERS[c] for c in (cabecera.get("class") or []) if c in PERK_TIERS), "")
        if not tier:
            raise ValueError(f"cabecera de tier desconocida: {txt(cabecera)[:40]!r}")

        contenido = None
        nodo = cabecera
        for _ in range(3):
            if nodo is None:
                break
            hermano = nodo.find_next_sibling(class_="tier-content")
            if hermano is not None:
                contenido = hermano
                break
            nodo = nodo.parent
        if contenido is None:
            continue

        for card in contenido.select(".tierlist-card"):
            name = txt(card.select_one(".content-name"))
            if not name:
                continue
            slot = txt(card.select_one(".content-tag"))
            if (name, slot) in vistos:
                continue
            vistos.add((name, slot))
            # "kind" queda fijo porque hoy solo raspamos paginas de ventajas.
            # Los letales, tacticos, comodines y mejoras de campo tienen cada
            # uno su propia URL (ver CLAUDE.md) y no se raspan.
            items.append({"name": name, "slot": slot, "tier": tier, "kind": "perk"})
    return items


def recuperar_perks(previo: dict, mode_id: str) -> dict:
    """Conserva las ventajas del dia anterior cuando hoy no se pueden leer.

    Misma politica que recuperar_modo(): nada que falle borra un dato bueno.
    """
    anterior = (previo.get("perks") or {}).get(mode_id)
    if not anterior or not anterior.get("items"):
        return {}
    copia = dict(anterior)
    copia["stale"] = True
    copia["stale_since"] = anterior.get("stale_since") or previo.get("generated_at", "")
    return copia


def juegos_nuevos(modes: dict) -> list:
    """Juegos que no conocemos entre las armas de los modos de Warzone.

    Un modo conservado (stale) es una copia de otro dia: no dice nada de hoy.
    """
    vistos = set()
    for mode_id in WARZONE_MODE_IDS:
        modo = modes.get(mode_id) or {}
        if modo.get("stale"):
            continue
        for w in modo.get("weapons") or []:
            m = JUEGO_RE.search(w.get("slug") or "")
            if m and m.group(1) not in JUEGOS_CONOCIDOS:
                vistos.add(m.group(1).upper())
    return sorted(vistos)


def diff_modes(old: dict, new: dict) -> list:
    """Compara la meta anterior con la nueva para poder avisar de los cambios."""
    changes = []
    for mode_id, mode in new.items():
        # Un modo que no se pudo raspar viene copiado del dia anterior: comparar
        # su copia consigo misma no dice nada, y encima taparia el diff bueno.
        if mode.get("stale"):
            continue
        prev_mode = (old.get("modes") or {}).get(mode_id)
        if not prev_mode:
            continue
        # El modo ha cambiado de pagina (de Black Ops 7 a Modern Warfare 4, por
        # ejemplo): son dos listas de juegos distintos, no movimientos del meta.
        if prev_mode.get("url") and mode.get("url") and prev_mode["url"] != mode["url"]:
            continue
        prev = {w["name"]: w for w in prev_mode["weapons"]}
        for w in mode["weapons"]:
            before = prev.pop(w["name"], None)
            if before is None:
                changes.append({"mode": mode_id, "weapon": w["name"], "kind": "entra", "to": w["tier"]})
            elif before["tier"] != w["tier"]:
                kind = "sube" if tier_rank(w["tier"]) < tier_rank(before["tier"]) else "baja"
                changes.append({
                    "mode": mode_id, "weapon": w["name"], "kind": kind,
                    "from": before["tier"], "to": w["tier"],
                })
        for name in prev:
            changes.append({"mode": mode_id, "weapon": name, "kind": "sale"})
    return changes


def marcar_antiguedad(modes: dict, previo: dict, hoy: str) -> int:
    """Anota en cada arma desde que dia lleva en el tier que tiene ahora.

    Es la pregunta que decide en que arma merece la pena gastar horas de subida
    de nivel: una S que lleva tres semanas no dice lo mismo que una que entro
    ayer y manana parchean.

    No hace falta un archivo aparte ni una descarga mas: el dato se arrastra del
    meta.json anterior, que ya se lee para calcular los cambios.

    Importa mucho **no inventar la fecha**. La primera vez que esto corre no hay
    historia, y poner "hoy" en todas seria decirle al usuario que la meta entera
    acaba de cambiar. Asi que:

    - Modo sin dato anterior: no se anota nada y la web no ensena nada.
    - El arma ya estaba ayer en este tier y traia fecha: se conserva.
    - Ya estaba ayer en este tier pero sin fecha: se anota la fecha del JSON
      anterior, que es lo unico demostrable ("al menos desde"). Se queda fija
      mientras el tier no cambie, que es justo lo que se quiere.
    - Cambio de tier, o arma nueva: hoy, que ahi si consta.

    Devuelve cuantas armas quedaron con fecha.
    """
    antes = previo.get("modes") or {}
    demostrable = (previo.get("generated_at") or "")[:10]
    marcadas = 0
    for mode_id, modo in modes.items():
        # Un modo conservado viene copiado entero del dia anterior: sus fechas ya
        # son las buenas y recalcularlas contra si mismo no aportaria nada.
        if modo.get("stale"):
            marcadas += sum(1 for w in modo["weapons"] if w.get("desde"))
            continue
        ayer = {w["name"]: w for w in (antes.get(mode_id) or {}).get("weapons") or []}
        if not ayer:
            continue
        for w in modo["weapons"]:
            anterior = ayer.get(w["name"])
            if anterior is None or anterior.get("tier") != w["tier"]:
                w["desde"] = hoy
            else:
                fecha = anterior.get("desde") or demostrable
                if not fecha:
                    continue
                w["desde"] = fecha
            marcadas += 1
    return marcadas


def fusionar_cambios(previos: list, nuevos: list) -> list:
    """Une dos listas de cambios sin repetir, conservando el orden."""
    salida, vistos = [], set()
    for c in list(previos) + list(nuevos):
        clave = (c.get("mode"), c.get("weapon"), c.get("kind"), c.get("from"), c.get("to"))
        if clave in vistos:
            continue
        vistos.add(clave)
        salida.append(c)
    return salida


class PrevioIlegible(RuntimeError):
    """El meta.json anterior existe pero no se entiende."""


def cargar_previo(ruta: pathlib.Path) -> dict:
    """Lee el JSON de la pasada anterior. Que no exista es normal; que este roto, no.

    Tratar un fichero roto como "no habia nada" lo pisaria, y con el se irian las
    fechas de entrada en el tier y los datos que se conservan cuando falla un modo.
    """
    if not ruta.exists():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PrevioIlegible(f"{ruta} existe pero no se puede leer: {exc}") from exc
    if not forma_buena(datos):
        raise PrevioIlegible(f"{ruta} es JSON pero no tiene la forma de siempre")
    return datos


def forma_buena(datos) -> bool:
    """Lo justo para poder comparar con el sin reventar a mitad del raspado."""
    def dicts(cosas) -> bool:
        return isinstance(cosas, list) and all(isinstance(c, dict) for c in cosas)

    def textos(cosa: dict, *campos) -> bool:
        return all(isinstance(cosa.get(c, ""), str) for c in campos)

    if not isinstance(datos, dict):
        return False
    if not textos(datos, "generated_at", "previous_generated_at", "season", "season_stale_since"):
        return False
    cambios = datos.get("changes") or []
    if not dicts(cambios) or not all(textos(c, *c) for c in cambios):
        return False
    for clave, lista, campos in (("modes", "weapons", ("name", "slug", "tier")),
                                 ("perks", "items", ("name",)),
                                 ("builds", "builds", ("context", "label", "attachments")),
                                 ("sin_accesorios", None, ())):
        bloque = datos.get(clave, {})
        if not isinstance(bloque, dict) or not dicts(list(bloque.values())):
            return False
        for entrada in bloque.values():
            if not (textos(entrada, "stale_since", "desde", "name")
                    and isinstance(entrada.get("referencia") or 0, int)):
                return False
            if lista and not (dicts(entrada.get(lista))
                              and all(c in x for x in entrada[lista] for c in campos)
                              and all(textos(x, "name", "slug", "tier", "image", "desde", "context", "label")
                                      and isinstance(x.get("attachments", []), list)
                                      for x in entrada[lista])):
                return False
    return True


def escribir_json(ruta: pathlib.Path, datos: dict) -> None:
    """Escribe al lado y cambia de golpe: un corte a medias no rompe el bueno."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # Con el numero de proceso: dos raspados a la vez no se pisan el temporal.
    temporal = ruta.with_name(f"{ruta.name}.{os.getpid()}.tmp")
    try:
        with open(temporal, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporal, ruta)
    finally:
        temporal.unlink(missing_ok=True)


def heredar_build(entrada: dict, previo: dict) -> dict:
    """Copia los accesorios de ayer y anota desde cuando no se han podido releer."""
    copia = dict(entrada)
    copia["stale_since"] = entrada.get("stale_since") or previo.get("generated_at", "")
    return copia


def aviso_por_corta(que: str, clave: str, nuevo: dict, anterior: dict) -> list:
    """Aviso si una lista trae menos de la mitad que en su mejor dia.

    Una lista a medias no esta vacia, asi que pasaba por buena y se publicaba
    callada. Se publica igual: si el recorte es de verdad, conservar la vieja
    dejaria la web parada hasta que alguien tocase el codigo. Si la pagina es
    otra (cambio de juego), el tamano no se compara, como en diff_modes().

    Se compara con "referencia", el tamano mayor visto, y no con el de ayer:
    encogiendo un poco cada dia nunca se perdia la mitad de golpe. Al avisar,
    la referencia baja a lo de hoy, y por eso avisa una vez y no cada dia.
    """
    anterior = anterior or {}
    ahora = len(nuevo[clave])
    nuevo["referencia"] = ahora
    if anterior.get("url") != nuevo["url"]:
        return []
    antes = max(len(anterior.get(clave) or []), anterior.get("referencia") or 0)
    if ahora * 2 >= antes:
        nuevo["referencia"] = max(antes, ahora)
        return []
    return [f"{que}: la lista ha bajado de {antes} a {ahora}, puede estar llegando a medias"]


def apuntar_sin_accesorios(pendientes: dict, previo: dict, hoy: date) -> tuple[dict, list]:
    """Fecha las armas S y A de las que nunca se han tenido accesorios.

    No hay nada que conservar, asi que tampoco habia fecha ni aviso. Avisa UNA vez,
    a los DIAS_SIN_RELEER: hay armas que de verdad no llevan accesorios (X52
    RESONATOR estuvo asi 78 dias) y un correo diario seria mentira.
    """
    antes = previo.get("sin_accesorios") or {}
    salida, nuevas = {}, []
    for slug, nombre in pendientes.items():
        apunte = dict(antes.get(slug) or {"desde": hoy.isoformat()}, name=nombre)
        if not apunte.get("avisado") and vencido(apunte.get("desde") or "", hoy):
            apunte["avisado"] = True
            nuevas.append(f"{nombre} (desde el {apunte['desde']})")
        salida[slug] = apunte
    if not nuevas:
        return salida, []
    return salida, ["Armas de las que nunca he podido leer los accesorios: " + ", ".join(nuevas)
                    + ". Puede que no lleven; se avisa una sola vez"]


def vencido(marca: str, hoy: date) -> bool:
    """Si han pasado DIAS_SIN_RELEER dias. De calendario y no horas: el cron corre
    cada dia a una hora distinta y por horas el aviso podria irse al octavo dia."""
    try:
        return (hoy - date.fromisoformat(marca[:10])).days >= DIAS_SIN_RELEER
    except ValueError:
        return False


def avisos_por_viejo(builds: dict, temporada_desde: str, hoy: date) -> list:
    """Avisos de lo que lleva DIAS_SIN_RELEER dias o mas sin poder releerse."""
    avisos = []
    viejas = sorted((b["stale_since"][:10], b.get("name") or slug)
                    for slug, b in builds.items() if vencido(b.get("stale_since") or "", hoy))
    if viejas:
        # Sale en la cabecera de la web: con un modo entero caido serian decenas.
        texto = ", ".join(f"{nombre} (dato del {dia})" for dia, nombre in viejas[:5])
        if len(viejas) > 5:
            texto += f" y {len(viejas) - 5} mas"
        avisos.append(f"Accesorios que llevan {DIAS_SIN_RELEER} dias o mas sin poder releerse: {texto}")
    if vencido(temporada_desde, hoy):
        avisos.append(f"El nombre de la temporada no se puede releer desde el {temporada_desde[:10]}: "
                      "puede no ser la actual")
    return avisos


def parsear_argumentos(argv=None) -> argparse.Namespace:
    ids = [m["id"] for m in MODES]
    p = argparse.ArgumentParser(
        description="Raspa wzstats.gg y genera el meta.json que lee la web.",
        epilog="Ejemplo rapido para probar el parser: "
               "python scripts/scrape.py --modo resurgence --sin-builds --simular",
    )
    p.add_argument("--modo", action="append", choices=ids, metavar="ID",
                   help=f"raspar solo este modo (repetible). Validos: {', '.join(ids)}")
    p.add_argument("--sin-builds", action="store_true",
                   help="no abrir las fichas de arma: sin accesorios ni codigos, pero en segundos")
    p.add_argument("--limite-builds", type=int, default=BUILD_BUDGET, metavar="N",
                   help=f"cuantas fichas de arma abrir como maximo (por defecto {BUILD_BUDGET})")
    p.add_argument("--pausa", type=float, default=REQUEST_PAUSE, metavar="SEG",
                   help=f"pausa entre peticiones en segundos (por defecto {REQUEST_PAUSE})")
    p.add_argument("--salida", type=pathlib.Path, default=OUT, metavar="RUTA",
                   help="donde escribir el JSON (por defecto docs/data/meta.json)")
    p.add_argument("--simular", action="store_true",
                   help="hacerlo todo pero no escribir nada en disco")
    args = p.parse_args(argv)
    if args.limite_builds < 0 or args.pausa < 0:
        p.error("--limite-builds y --pausa no pueden ser negativos")
    return args


def main(argv=None) -> int:
    args = parsear_argumentos(argv)
    parcial = bool(args.modo) or args.sin_builds or args.limite_builds != BUILD_BUDGET
    # Se comparan rutas resueltas: OUT es absoluta y lo que teclea una persona no
    # lo es, asi que "--salida docs/data/meta.json" se colaba por delante de la
    # guarda justo cuando la nombraba.
    salida_es_el_bueno = args.salida.resolve() == OUT.resolve()
    # Se comprueba antes de gastar peticiones: una pasada parcial no puede pisar
    # el JSON bueno o el bot commitearia datos a medias como si fueran del dia.
    if parcial and not args.simular and salida_es_el_bueno:
        print("ERROR: una ejecucion parcial (--modo/--sin-builds/--limite-builds) no sobrescribe "
              "docs/data/meta.json. Anade --simular para probar, o --salida para otro archivo.",
              file=sys.stderr)
        return 2
    modos_pedidos = [m for m in MODES if not args.modo or m["id"] in args.modo]

    session = requests.Session()
    try:
        previo = cargar_previo(args.salida)
    except PrevioIlegible as exc:
        print(f"ERROR: {exc}. No se toca. Que hacer: README, «El meta.json guardado esta roto».",
              file=sys.stderr)
        return 1
    modes: dict = {}
    avisos: list = []
    # slug -> URL de imagen, con lo que vaya apareciendo en cualquier pagina.
    imagenes: dict = {}

    for mode in modos_pedidos:
        print(f"-> {mode['label']}: {mode['url']}")
        weapons = []
        try:
            html = get(mode["url"], session)
            weapons = parse_meta_page(html)
            imagenes.update(cosechar_imagenes(html))
        except Exception as exc:
            aviso(f"FALLO: {exc}")
        if not weapons:
            # Sin armas casi siempre significa que wzstats cambio el HTML.
            recuperado = recuperar_modo(previo, mode)
            if recuperado:
                modes[mode["id"]] = recuperado
                desde = recuperado.get("stale_since", "")[:10]
                avisos.append(f"{mode['label']}: no se pudo leer, se conserva el dato del {desde}")
                aviso(f"sin armas: se conserva el dato guardado del {desde}")
            else:
                avisos.append(f"{mode['label']}: no se pudo leer y no habia dato anterior")
                aviso("sin armas y sin dato anterior que conservar")
            continue

        print(f"   {len(weapons)} armas")
        modes[mode["id"]] = {
            "label": mode["label"],
            "url": mode["url"],
            "context": mode["context"],
            "weapons": weapons,
        }
        avisos += aviso_por_corta(mode["label"], "weapons", modes[mode["id"]],
                                  (previo.get("modes") or {}).get(mode["id"]))
        time.sleep(args.pausa)

    # Si solo se pidieron algunos modos, los demas se traen del JSON anterior
    # para no publicar una web a la que le faltan pestanas.
    for mode in MODES:
        if mode["id"] not in modes:
            heredado = recuperar_modo(previo, mode)
            if heredado:
                modes[mode["id"]] = heredado

    if not any(not m.get("stale") for m in modes.values()):
        print("ERROR: ningun modo se pudo raspar, no se sobrescribe el JSON", file=sys.stderr)
        return 1

    nuevos = juegos_nuevos(modes)
    if nuevos:
        avisos.append(f"wzstats ya sirve en Warzone armas de un juego nuevo ({', '.join(nuevos)}): "
                      "hay que poner al dia el juego y los modos en el codigo")

    builds = dict(previo.get("builds") or {}) if args.sin_builds else {}
    pendientes: dict = {}
    if args.sin_builds:
        print("-> accesorios: omitidos (--sin-builds), se conservan los del JSON anterior")
    else:
        frescos = {k: v for k, v in modes.items() if not v.get("stale")}
        candidatas = pick_for_builds(frescos or modes, 10_000)
        targets = candidatas[:args.limite_builds]
        if not parcial and len(candidatas) > len(targets):
            avisos.append(f"Hay {len(candidatas)} armas en S y A y solo se leen los accesorios de "
                          f"{len(targets)}: las demas salen sin ellos")
        # Partimos de los accesorios que ya teniamos para estas mismas armas: si
        # hoy falla la ficha de una, se queda la de ayer en vez de desaparecer.
        # Solo las de la lista de hoy, para que el JSON no crezca sin control con
        # armas que ya no estan en la meta.
        anteriores = previo.get("builds") or {}
        for slug, _ in targets:
            if slug in anteriores:
                builds[slug] = heredar_build(anteriores[slug], previo)
        # Un modo conservado sigue ensenando sus armas, pero no entra en la lista
        # de hoy: sin esto se quedaba sin accesorios justo el dia que fallaba.
        for modo in modes.values():
            if not modo.get("stale"):
                continue
            for w in modo["weapons"]:
                if w["slug"] in anteriores and w["slug"] not in builds:
                    builds[w["slug"]] = heredar_build(anteriores[w["slug"]], previo)

        print(f"-> accesorios de {len(targets)} armas")
        fallos = 0
        leidas: dict = {}
        for slug, name in targets:
            try:
                page = get(f"{BASE}/best-loadouts/{slug}", session)
                found = parse_builds(page)
                # La ficha es la unica fuente de imagenes que no se cargan por
                # javascript, y ya la tenemos descargada: no cuesta una peticion.
                imagenes.update(cosechar_imagenes(page))
            except Exception as exc:
                fallos += 1
                aviso(f"{slug}: {exc}")
                continue
            pega = ficha_a_medias(found, (anteriores.get(slug) or {}).get("builds") or [])
            if pega:
                fallos += 1
                aviso(f"{slug}: {pega}, no se usa la ficha de hoy")
            elif found:
                builds[slug] = {
                    "name": name,
                    "max_level": parse_max_level(page),
                    "builds": found,
                }
                leidas[slug] = found
                print(f"   {name}: {len(found)} builds")
            else:
                fallos += 1
                aviso(f"{slug}: la ficha no traia ninguna build")
            time.sleep(args.pausa)

        cortadas, cambio, notas = modos_perdidos(leidas, anteriores, datetime.now(timezone.utc).date())
        for slug in cortadas:
            builds[slug] = heredar_build(anteriores[slug], previo)
            aviso(f"{slug}: han desaparecido modos que tenia, no se usa la ficha de hoy")
        if cambio:
            fallos += len(cortadas)
        for nota in notas:
            aviso(nota)

        pendientes = {slug: name for slug, name in targets if slug not in builds}
        # Sin enlace a la ficha no hay slug: no entra en targets y nadie lo decia.
        for modo in frescos.values():
            for w in modo["weapons"]:
                if not w["slug"] and w["tier"] in ("S", "A"):
                    pendientes[w["name"].lower()] = w["name"]
        heredados = sum(1 for b in builds.values() if b.get("stale_since"))
        if heredados:
            print(f"   {heredados} armas conservan los accesorios de la actualizacion anterior")
        # Un fallo suelto es ruido de red; que falle un tercio significa que
        # wzstats cambio el HTML de las fichas y hay que mirarlo.
        if targets and fallos >= max(3, len(targets) // 3):
            avisos.append(f"no se pudieron leer los accesorios de {fallos} de {len(targets)} armas")

    # Ventajas: una tier list por modo, porque wzstats publica una distinta para
    # cada uno (ver el comentario de MODES). Solo se piden las de los modos que
    # se han raspado hoy; las demas se heredan del JSON anterior.
    perks: dict = {}
    pedidos = {m["id"] for m in modos_pedidos}
    for mode in MODES:
        mid = mode["id"]
        fresco = mid in pedidos and not modes.get(mid, {}).get("stale")
        items = []
        if fresco:
            try:
                items = parse_perks(get(mode["perks_url"], session))
            except Exception as exc:
                aviso(f"FALLO ventajas de {mode['label']}: {exc}")
            time.sleep(args.pausa)

        if items:
            perks[mid] = {"label": mode["label"], "url": mode["perks_url"], "items": items}
            avisos += aviso_por_corta(f"Ventajas de {mode['label']}", "items", perks[mid],
                                      (previo.get("perks") or {}).get(mid))
            print(f"-> ventajas de {mode['label']}: {len(items)}")
            continue

        heredado = recuperar_perks(previo, mid)
        if heredado:
            perks[mid] = heredado
            # Si no se pidio (ejecucion parcial), heredar es lo normal y no hay
            # nada que avisar: solo es noticia cuando se pidio y fallo.
            if fresco:
                desde = heredado.get("stale_since", "")[:10]
                avisos.append(
                    f"Ventajas de {mode['label']}: no se pudieron leer, se conserva el dato del {desde}")
                aviso(f"ventajas sin leer: se conserva el dato guardado del {desde}")
        elif fresco:
            avisos.append(f"Ventajas de {mode['label']}: no se pudieron leer y no habia dato anterior")
            aviso("ventajas sin leer y sin dato anterior que conservar")

    # Las imagenes que ya conociamos ayer siguen valiendo hoy: sembrando el
    # indice con ellas, el catalogo crece dia a dia en vez de depender de que
    # hoy toque abrir la ficha de esa arma.
    for modo_previo in (previo.get("modes") or {}).values():
        for w in modo_previo.get("weapons") or []:
            if w.get("image") and w.get("slug"):
                imagenes.setdefault(unquote(w["slug"]), w["image"])
    puestas = rellenar_imagenes(modes, imagenes)
    if puestas:
        print(f"-> {puestas} armas reciben imagen del catalogo ({len(imagenes)} conocidas)")

    ahora = datetime.now(timezone.utc)
    marcadas = marcar_antiguedad(modes, previo, ahora.isoformat()[:10])
    if marcadas:
        print(f"-> {marcadas} armas con fecha de entrada en su tier")
    cambios = diff_modes(previo, modes)
    anterior_ts = previo.get("generated_at", "")
    # El workflow tambien se dispara al empujar codigo. Si hoy hay dos pasadas,
    # la segunda no debe borrar los movimientos que detecto la primera: dentro
    # del mismo dia UTC los cambios se acumulan en vez de reemplazarse.
    if anterior_ts[:10] == ahora.isoformat()[:10]:
        cambios = fusionar_cambios(previo.get("changes") or [], cambios)
        anterior_ts = previo.get("previous_generated_at", "")

    temporada = detect_season(session)
    payload = {
        "generated_at": ahora.isoformat(timespec="seconds"),
        "season": temporada or previo.get("season", "") or "Temporada actual",
        "base_game": BASE_GAME,
        "source": "wzstats.gg",
        "previous_generated_at": anterior_ts,
        "warnings": avisos,
        "changes": cambios,
        "modes": modes,
        "perks": perks,
        "builds": builds,
    }
    if args.sin_builds:
        apuntes = previo.get("sin_accesorios") or {}
    else:
        apuntes, de_apuntes = apuntar_sin_accesorios(pendientes, previo, ahora.date())
        avisos.extend(de_apuntes)
    if apuntes:
        payload["sin_accesorios"] = apuntes

    # Que la temporada sea la guardada no se nota a simple vista: se anota desde cuando.
    if not temporada:
        payload["season_stale_since"] = (
            previo.get("season_stale_since") or previo.get("generated_at", ""))
    # "avisos" es la misma lista que payload["warnings"]: de ahi salen el aviso
    # de la web y el correo del workflow.
    avisos.extend(avisos_por_viejo(builds, payload.get("season_stale_since", ""), ahora.date()))

    if args.simular:
        print(f"[simulacion] no se escribe nada. {len(modes)} modos, {len(builds)} armas con build, "
              f"{sum(len(p.get('items') or []) for p in perks.values())} ventajas, "
              f"{len(cambios)} cambios, {len(avisos)} avisos")
        return 0

    escribir_json(args.salida, payload)
    print(f"escrito {args.salida} ({args.salida.stat().st_size // 1024} KB)")
    for a in avisos:
        print(f"AVISO: {a}", file=sys.stderr)
    return 0


def recuperar_modo(previo: dict, mode: dict) -> dict:
    """Copia el bloque de un modo del JSON anterior y lo marca como no fresco.

    Sin esto, un modo que falla desaparece de la web sin avisar y quien lo
    tuviera seleccionado se encontraba la pagina en blanco.
    """
    anterior = (previo.get("modes") or {}).get(mode["id"])
    if not anterior or not anterior.get("weapons"):
        return {}
    copia = dict(anterior)
    copia["stale"] = True
    copia["stale_since"] = anterior.get("stale_since") or previo.get("generated_at", "")
    return copia


if __name__ == "__main__":
    raise SystemExit(main())
