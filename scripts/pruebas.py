"""Pruebas del scraper y del validador. Sin red y sin dependencias extra.

    python scripts/pruebas.py

Usa asserts y trozos de HTML recortados de wzstats.gg. No pretenden cubrirlo
todo: cubren lo que ya se rompio alguna vez (los dos vocabularios de categoria,
los dos disenos de ficha, el codigo de canje colgando fuera de la lista) y la
logica nueva de recuperacion, que es la que no se puede probar a mano sin
esperar a que wzstats se caiga.
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import copy
import importlib.util
import http.server
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent


def cargar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, AQUI / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = cargar("scrape")
va = cargar("validar_meta")

fallos: list = []
sin_mirar: list = []


def comprobar(titulo: str, condicion, detalle: str = "") -> None:
    if condicion:
        print(f"  ok  {titulo}")
    else:
        print(f"  FALLO  {titulo}  {detalle}")
        fallos.append(titulo)


# --------------------------------------------------------------------------
# Pagina de meta: los dos vocabularios de categoria y la fusion de duplicados.
# --------------------------------------------------------------------------

META_HTML = """
<div class="tier-list">
  <div class="loadout-container">
    <div class="loadout-content-name"><div>FG42</div></div>
    <div class="loadout-tags">
      <div class="loadout-tag"><span class="rank">#1</span>Long Range</div>
      <div class="loadout-tag">LMG</div>
    </div>
    <div class="weapon-image-rank-container"><img src="https://img.wzstats.gg/fg42.png"></div>
    <a href="/best-loadouts/fg42">ver</a>
  </div>
  <div class="loadout-container">
    <div class="loadout-content-name"><div>FG42</div></div>
    <div class="loadout-tags">
      <div class="loadout-tag"><span class="rank">#3</span>Close Range</div>
    </div>
    <a href="/best-loadouts/fg42">ver</a>
  </div>
  <div class="tier-header">A Tier</div>
  <div class="loadout-container">
    <div class="loadout-content-name"><div>M15 MOD 0</div></div>
    <div class="loadout-tags">
      <div class="loadout-tag"><span class="rank">#2</span>Assault Rifle</div>
    </div>
    <a href="/best-loadouts/m15-mod-0">ver</a>
  </div>
</div>
"""

armas = sc.parse_meta_page(META_HTML)
por_slug = {w["slug"]: w for w in armas}

print("parse_meta_page")
comprobar("fusiona las dos apariciones de la misma arma", len(armas) == 2, f"salieron {len(armas)}")
comprobar("el primer bloque sin cabecera es tier S", por_slug["fg42"]["tier"] == "S")
comprobar("la cabecera 'A Tier' cambia el tier", por_slug["m15-mod-0"]["tier"] == "A")
comprobar("conserva los dos puestos al fusionar", len(por_slug["fg42"]["positions"]) == 2)
comprobar("'Long Range' se normaliza a largo",
          por_slug["fg42"]["positions"][0]["role"] == "largo")
comprobar("'Assault Rifle' de BO7 tambien es largo",
          por_slug["m15-mod-0"]["positions"][0]["role"] == "largo")
comprobar("sin etiqueta suelta, el tipo sale de la categoria",
          por_slug["m15-mod-0"]["weapon_type"] == "Assault Rifle")
comprobar("la imagen no se pierde en la fusion",
          por_slug["fg42"]["image"].endswith("fg42.png"))
comprobar("una pagina sin tier-list devuelve lista vacia",
          sc.parse_meta_page("<div>nada</div>") == [])



def revienta(f, *a) -> str:
    """El texto del ValueError, o "" si no lo hay."""
    try:
        f(*a)
    except ValueError as exc:
        return str(exc)
    return ""


REAL = META_HTML.replace('<div class="tier-list">',
                         '<div class="tier-list"><div class="tier-header">Warzone Meta</div>')
comprobar("la primera cabecera real, 'Warzone Meta', es el tier S",
          sc.parse_meta_page(REAL)[0]["tier"] == "S")
comprobar("un tier nuevo ('B+ Tier') no se cuela en otro: el modo no se da por leido",
          "B+ Tier" in revienta(sc.parse_meta_page, REAL.replace("A Tier", "B+ Tier")))
comprobar("ni si es el primero ('S+ Tier')",
          "S+ Tier" in revienta(sc.parse_meta_page, REAL.replace("Warzone Meta", "S+ Tier")))

# --------------------------------------------------------------------------
# Ficha de arma: diseno nuevo (playstyle-card) y diseno viejo (sin tarjeta).
# --------------------------------------------------------------------------

FICHA_NUEVA = """
<div class="one-build-full-title">Best FG42 Loadout for Warzone Resurgence in Season 5</div>
<div class="playstyle-card">
  <div class="playstyle-text">Recommended</div>
  <div class="build-wrap">
    <ul class="weapon-visual-no-image-container">
      <li class="attachment-slot-no-image">
        <div class="slot-name-no-image">Optic</div>
        <div class="attachment-name-no-image">FANG HOVERPOINT ELO</div>
        <div class="level-tag">Armory</div>
      </li>
      <li class="attachment-slot-no-image prestige-slot">
        <div class="slot-name-no-image">Barrel</div>
        <div class="attachment-name-no-image">CORVUS LONG</div>
        <div class="level-tag">Level 37</div>
      </li>
    </ul>
    <div class="weapon-build-code">A16-34FIQ-XHAUL-11</div>
  </div>
</div>
<div class="one-build-full-title">Best FG42 Loadout for Zombies in Season 5</div>
<div class="playstyle-card">
  <div class="playstyle-text">Recommended</div>
  <ul class="weapon-visual-no-image-container">
    <li class="attachment-slot-no-image">
      <div class="slot-name-no-image">Optic</div>
      <div class="attachment-name-no-image">OTRA COSA</div>
    </li>
  </ul>
</div>
"""

FICHA_VIEJA = """
<div class="one-build-full-title">Best KAR98K Loadout for Warzone Battle Royale in Season 5</div>
<ul class="weapon-visual-no-image-container">
  <li class="attachment-slot-no-image">
    <div class="slot-name-no-image">Stock</div>
    <div class="attachment-name-no-image">SVT-40 STOCK</div>
  </li>
</ul>
"""

nuevas = sc.parse_builds(FICHA_NUEVA)
viejas = sc.parse_builds(FICHA_VIEJA)

print("\nparse_builds")
comprobar("descarta los modos que no seguimos (Zombies)", len(nuevas) == 1, f"salieron {len(nuevas)}")
comprobar("saca el contexto del titulo", nuevas[0]["context"] == "Warzone Resurgence")
comprobar("saca el nombre de la variante", nuevas[0]["label"] == "Recommended")
comprobar("encuentra el codigo, que cuelga fuera de la lista",
          nuevas[0]["code"] == "A16-34FIQ-XHAUL-11")
comprobar("lee los dos accesorios, incluido el de prestigio",
          len(nuevas[0]["attachments"]) == 2)
comprobar("lee el requisito de desbloqueo",
          nuevas[0]["attachments"][1]["unlock"] == "Level 37")
comprobar("el diseno viejo sin playstyle-card tambien se lee", len(viejas) == 1)
comprobar("sin tarjeta, la variante se llama Recommended", viejas[0]["label"] == "Recommended")
comprobar("sin codigo, el campo queda vacio", viejas[0]["code"] == "")


def lista(*nombres) -> str:
    return '<ul class="weapon-visual-no-image-container">' + "".join(
        f'<li class="attachment-slot-no-image"><div class="attachment-name-no-image">{n}</div></li>'
        for n in nombres) + "</ul>"


def ficha(n: int, contexto: str = "Warzone Resurgence", temporada: str = " in Season 5") -> str:
    """Ficha de una sola build con n accesorios."""
    return (f'<div class="one-build-full-title">Best X Loadout for {contexto}{temporada}</div>'
            + lista(*[f"PIEZA {i}" for i in range(n)]))


vecinas = sc.parse_builds('<div class="one-build-full-title">Best X Loadout for Warzone Resurgence in Season 5</div>'
                          f'<div><div>{lista("A")}</div>'
                          f'<div>{lista("B")}<div class="weapon-build-code">DE-LA-B</div></div></div>')
comprobar("una build sin codigo no se queda con el de la de al lado",
          [b["code"] for b in vecinas] == ["", "DE-LA-B"], str(vecinas))
comprobar("parse_max_level lee el nivel",
          sc.parse_max_level('<div class="level-value">41</div>') == 41)
comprobar("parse_max_level devuelve 0 si no hay nada", sc.parse_max_level("<div></div>") == 0)

# --------------------------------------------------------------------------
# Cosecha de imagenes. La lista de tier solo trae las del tier S; el resto hay
# que sacarlas de las fichas de arma, que ya se descargan para los accesorios.
# Los trozos de HTML son recortes reales de wzstats.
# --------------------------------------------------------------------------

FICHA_HTML = """
<img src="https://img.wzstats.gg/kar98k-wzstats-d22486/gunFullDisplay">
<img src="https://img.wzstats.gg/kar98k/gunFullDisplay">
<img src="https://img.wzstats.gg/paranoia-warzone-bor/perksV2">
<div class="weapon-alternative-image"><img src="https://img.wzstats.gg/fg42/gunDisplayLoadouts"></div>
<div class="weapon-alternative-image"><img src="https://img.wzstats.gg/mors/gunDisplayLoadouts"></div>
"""

indice = sc.cosechar_imagenes(FICHA_HTML)
comprobar("saca la imagen del arma de la ficha",
          indice.get("kar98k") == "https://img.wzstats.gg/kar98k/gunFullDisplay")
comprobar("aprovecha las imagenes de las armas alternativas",
          indice.get("fg42") == "https://img.wzstats.gg/fg42/gunDisplayLoadouts" and "mors" in indice)
comprobar("descarta los adornos (skins) del arma",
          not any("-wzstats-" in k for k in indice))
comprobar("no confunde los iconos de ventajas con armas", "paranoia-warzone-bor" not in indice)

comprobar("quita el sufijo _versionN, que no es deducible del slug",
          sc.cosechar_imagenes(
              '<img src="https://img.wzstats.gg/m15-mod-0_version7/gunDisplayLoadouts">'
          ) == {"m15-mod-0": "https://img.wzstats.gg/m15-mod-0_version7/gunDisplayLoadouts"})

# La pequena es la que usa la web en las tarjetas: gana a la grande aunque llegue
# despues, y el orden en que aparezcan en el HTML no debe cambiar el resultado.
GRANDE = '<img src="https://img.wzstats.gg/vst/gunFullDisplay">'
PEQUENA = '<img src="https://img.wzstats.gg/vst/gunDisplayLoadouts">'
comprobar("prefiere la imagen pequena de listado",
          sc.cosechar_imagenes(GRANDE + PEQUENA)["vst"].endswith("gunDisplayLoadouts"))
comprobar("y tambien si llegan en el otro orden",
          sc.cosechar_imagenes(PEQUENA + GRANDE)["vst"].endswith("gunDisplayLoadouts"))

modos_sin_fotos = {
    "m0": {"weapons": [
        {"name": "FG42", "slug": "fg42", "image": ""},
        {"name": "JAGER 45", "slug": "j%C3%A4ger-45", "image": ""},
        {"name": "Ya tiene", "slug": "vst", "image": "https://img.wzstats.gg/vst/ya"},
        {"name": "Sin ficha", "slug": "", "image": ""},
    ]},
    "viejo": {"stale": True, "weapons": [{"name": "FG42", "slug": "fg42", "image": ""}]},
}
puestas = sc.rellenar_imagenes(modos_sin_fotos, {
    "fg42": "https://img.wzstats.gg/fg42/gunDisplayLoadouts",
    "jäger-45": "https://img.wzstats.gg/jäger-45_version5/gunDisplayLoadouts",
})
armas = modos_sin_fotos["m0"]["weapons"]
comprobar("rellena las armas que no traen imagen", puestas == 2 and armas[0]["image"].endswith("gunDisplayLoadouts"))
comprobar("casa el slug aunque venga codificado en el href", armas[1]["image"] != "")
comprobar("no pisa la imagen que ya tenia", armas[2]["image"].endswith("/ya"))
comprobar("no toca un modo conservado del dia anterior",
          modos_sin_fotos["viejo"]["weapons"][0]["image"] == "")

# --------------------------------------------------------------------------
# Antiguedad en el tier. Lo delicado aqui no es contar dias: es NO inventar
# fechas cuando no hay historia, que es lo que convertiria el dato en mentira.
# --------------------------------------------------------------------------

print("\nantiguedad en el tier")

PREVIO_AYER = {
    "generated_at": "2026-08-20T06:10:00+00:00",
    "modes": {"m0": {"weapons": [
        {"name": "FG42", "tier": "S", "desde": "2026-07-30"},
        {"name": "MPC-25", "tier": "A"},
        {"name": "VST", "tier": "B", "desde": "2026-08-01"},
    ]}},
}
hoy = {"m0": {"weapons": [
    {"name": "FG42", "tier": "S"},        # sigue igual y con fecha: se conserva
    {"name": "MPC-25", "tier": "A"},      # sigue igual pero sin fecha: la del JSON de ayer
    {"name": "VST", "tier": "S"},         # ha subido: hoy
    {"name": "NUEVA", "tier": "A"},       # no estaba: hoy
]}}
marcadas = sc.marcar_antiguedad(hoy, PREVIO_AYER, "2026-08-21")
por_nombre = {w["name"]: w for w in hoy["m0"]["weapons"]}
comprobar("conserva la fecha de la que no se ha movido", por_nombre["FG42"]["desde"] == "2026-07-30")
comprobar("sin fecha previa usa la del JSON anterior, que es lo demostrable",
          por_nombre["MPC-25"]["desde"] == "2026-08-20")
comprobar("la que cambia de tier empieza a contar hoy", por_nombre["VST"]["desde"] == "2026-08-21")
comprobar("un arma que entra hoy tiene fecha de hoy", por_nombre["NUEVA"]["desde"] == "2026-08-21")
comprobar("cuenta las que quedan marcadas", marcadas == 4)

primera_vez = {"m0": {"weapons": [{"name": "FG42", "tier": "S"}]}}
sc.marcar_antiguedad(primera_vez, {}, "2026-08-21")
comprobar("sin historia no se inventa ninguna fecha",
          "desde" not in primera_vez["m0"]["weapons"][0])

sin_fecha_previa = {"m0": {"weapons": [{"name": "FG42", "tier": "S"}]}}
sc.marcar_antiguedad(sin_fecha_previa,
                     {"modes": {"m0": {"weapons": [{"name": "FG42", "tier": "S"}]}}},
                     "2026-08-21")
comprobar("tampoco si el JSON anterior no tenia ni fecha de generacion",
          "desde" not in sin_fecha_previa["m0"]["weapons"][0])

conservado = {"m0": {"stale": True, "weapons": [{"name": "FG42", "tier": "S", "desde": "2026-07-30"}]}}
sc.marcar_antiguedad(conservado, PREVIO_AYER, "2026-08-21")
comprobar("un modo conservado no recalcula sus fechas contra si mismo",
          conservado["m0"]["weapons"][0]["desde"] == "2026-07-30")

# --------------------------------------------------------------------------
# Recuperacion cuando un modo falla, y acumulacion de cambios el mismo dia.
# --------------------------------------------------------------------------

PREVIO = {
    "generated_at": "2026-08-19T06:10:00+00:00",
    "previous_generated_at": "2026-08-18T06:10:00+00:00",
    "changes": [{"mode": "resurgence", "weapon": "FG42", "kind": "sube", "from": "A", "to": "S"}],
    "modes": {
        "resurgence": {
            "label": "Resurgence", "url": "u", "context": "Warzone Resurgence",
            "weapons": [{"name": "FG42", "slug": "fg42", "tier": "S", "positions": [],
                         "weapon_type": "LMG", "tags": [], "image": ""}],
        }
    },
    "builds": {},
}

recuperado = sc.recuperar_modo(PREVIO, {"id": "resurgence"})
print("\nrecuperacion de un modo caido")
comprobar("copia las armas del dia anterior", len(recuperado["weapons"]) == 1)
comprobar("lo marca como no fresco", recuperado["stale"] is True)
comprobar("guarda desde cuando esta viejo",
          recuperado["stale_since"] == "2026-08-19T06:10:00+00:00")
comprobar("si no hay dato anterior, no inventa nada",
          sc.recuperar_modo({}, {"id": "resurgence"}) == {})

# Un modo recuperado no debe generar diferencias contra si mismo.
comprobar("un modo conservado no ensucia el diff de cambios",
          sc.diff_modes(PREVIO, {"resurgence": recuperado}) == [])

nuevo_modo = {
    "resurgence": {
        "label": "Resurgence", "url": "u", "context": "Warzone Resurgence",
        "weapons": [{"name": "FG42", "slug": "fg42", "tier": "A", "positions": [],
                     "weapon_type": "LMG", "tags": [], "image": ""}],
    }
}
bajada = sc.diff_modes(PREVIO, nuevo_modo)
comprobar("detecta que un arma baja de tier",
          bajada == [{"mode": "resurgence", "weapon": "FG42", "kind": "baja", "from": "S", "to": "A"}],
          str(bajada))

# --------------------------------------------------------------------------
# Ventajas (perks). Recorte real de wzstats: el ".tier-content" es HERMANO del
# bloque de la cabecera, y el orden de las clases del tier cambia de un bloque
# a otro ("tier-header tier-meta" pero "tier-a tier-header").
# --------------------------------------------------------------------------

PERKS_HTML = """
<div class="tier-list">
  <div><div>
    <app-tier-header>
      <div class="tier-header tier-meta"><h2>META</h2></div>
    </app-tier-header>
    <div class="tier-content"><div>
      <div class="tierlist-card">
        <div class="tierlist-card-header">
          <img class="perk-item-img" src="https://img.wzstats.gg/sprinter-warzone-bo7/perksV2">
          <div class="tierlist-card-header-content">
            <div class="content-name">Sprinter</div>
            <div class="content-tag">Perk 2</div>
          </div>
        </div>
      </div>
      <div class="tierlist-card">
        <div class="tierlist-card-header-content">
          <div class="content-name">Ghost</div>
          <div class="content-tag">Perk 3</div>
        </div>
      </div>
    </div></div>
  </div></div>
  <div><div>
    <app-tier-header>
      <div class="tier-a tier-header"><h2>TIER A</h2></div>
    </app-tier-header>
    <div class="tier-content"><div>
      <div class="tierlist-card">
        <div class="tierlist-card-header-content">
          <div class="content-name">Quick Fix</div>
          <div class="content-tag">Perk 2</div>
        </div>
      </div>
      <div class="tierlist-card">
        <div class="tierlist-card-header-content">
          <div class="content-name">Overkill</div>
          <div class="content-tag">Speciality</div>
        </div>
      </div>
    </div></div>
  </div></div>
</div>
"""

print("\nparse_perks")
ventajas = sc.parse_perks(PERKS_HTML)
por_ventaja = {v["name"]: v for v in ventajas}
comprobar("lee todas las ventajas de los dos bloques", len(ventajas) == 4, f"salieron {len(ventajas)}")
comprobar("el primer bloque es META, no S", por_ventaja["Sprinter"]["tier"] == "META")
comprobar("saca la ranura de la etiqueta", por_ventaja["Sprinter"]["slot"] == "Perk 2")
comprobar("el tier sale aunque las clases vengan en otro orden",
          por_ventaja["Quick Fix"]["tier"] == "A")
comprobar("la ranura 'Speciality' de BO7 tambien vale",
          por_ventaja["Overkill"]["slot"] == "Speciality")
comprobar("marca el tipo, que hoy es siempre perk",
          all(v["kind"] == "perk" for v in ventajas))
comprobar("una pagina sin tier list devuelve lista vacia", sc.parse_perks("<div>nada</div>") == [])
comprobar("un tier de ventajas nuevo no pierde su bloque en silencio",
          "PLUS" in revienta(sc.parse_perks, PERKS_HTML + '<div class="tier-header tier-plus">PLUS</div>'))
comprobar("una cabecera sin su .tier-content no revienta",
          sc.parse_perks('<div class="tier-header tier-meta">META</div>') == [])

PREVIO_PERKS = {
    "generated_at": "2026-09-07T06:10:00+00:00",
    "perks": {"resurgence": {"label": "Resurgence", "url": "u",
                             "items": [{"name": "Ghost", "slot": "Perk 3", "tier": "META", "kind": "perk"}]}},
}
rec = sc.recuperar_perks(PREVIO_PERKS, "resurgence")
comprobar("conserva las ventajas del dia anterior", len(rec["items"]) == 1)
comprobar("las marca como no frescas", rec["stale"] is True)
comprobar("guarda desde cuando estan viejas", rec["stale_since"] == "2026-09-07T06:10:00+00:00")
comprobar("sin dato anterior no inventa ventajas", sc.recuperar_perks({}, "resurgence") == {})
comprobar("un modo sin ventajas ayer tampoco",
          sc.recuperar_perks({"perks": {"resurgence": {"items": []}}}, "resurgence") == {})

# Cada modo tiene su propia tier list de ventajas: wzstats publica una distinta
# por modo y servir la misma a todos seria ensenar el dato de otro modo.
comprobar("todos los modos declaran su pagina de ventajas",
          all(m.get("perks_url") for m in sc.MODES))
comprobar("y ninguna se repite entre modos",
          len({m["perks_url"] for m in sc.MODES}) == len(sc.MODES))

print("\nun modo que cambia de pagina no genera movimientos")
_viejo = {"modes": {"multiplayer": {"url": "/bo7/meta", "weapons": [{"name": "FG42", "tier": "S"}]}}}
_mismo = {"multiplayer": {"url": "/bo7/meta", "weapons": [{"name": "VMP", "tier": "A"}]}}
_otro = {"multiplayer": {"url": "/mw4/meta", "weapons": [{"name": "M4", "tier": "S"}]}}
comprobar("misma pagina: entra y sale", len(sc.diff_modes(_viejo, _mismo)) == 2)
comprobar("otra pagina: no se compara", sc.diff_modes(_viejo, _otro) == [])

print("\ndetector de juego nuevo en Warzone")


def con_arma(modo: str, slug: str, **mas) -> dict:
    return {modo: dict(mas, weapons=[{"slug": "fg42"}, {"slug": slug}])}


comprobar("los juegos de hoy no avisan",
          sc.juegos_nuevos(con_arma("resurgence", "m4-mw4")) == []
          and sc.juegos_nuevos(con_arma("battle_royale", "knife-bo7")) == [])
comprobar("un arma del juego siguiente en Warzone avisa",
          sc.juegos_nuevos(con_arma("resurgence", "nueva-bo8")) == ["BO8"])
comprobar("en un modo que no es de Warzone no cuenta",
          sc.juegos_nuevos(con_arma("multiplayer", "nueva-bo8")) == [])
comprobar("ni en un modo conservado", sc.juegos_nuevos(con_arma("resurgence", "nueva-bo8", stale=True)) == [])

print("\ndescargas")


class SesionFalsa:
    """Una respuesta que no se acaba nunca, o una normal."""
    status_code = 200

    def __init__(self, trozos):
        self.trozos = trozos

    def get(self, url, **k):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        return iter(self.trozos)


def sin_fin():
    while True:
        yield b"x" * 1_000_000


try:
    sc.get("https://x.test", SesionFalsa(sin_fin()))
    texto = "no se corto"
except sc.ErrorDeDescarga as exc:
    texto = str(exc)
comprobar("una respuesta sin fin se corta", "demasiado grande" in texto, texto)
comprobar("y una normal llega entera, con sus acentos aunque caigan entre dos trozos",
          sc.get("https://x.test", SesionFalsa([b"J\xc3", b"\x84GER 45"])) == "J\u00c4GER 45")

print("\nacumulacion de cambios dentro del mismo dia")
fusion = sc.fusionar_cambios(PREVIO["changes"], bajada)
comprobar("suma los cambios de las dos pasadas", len(fusion) == 2)
comprobar("no repite el mismo cambio dos veces",
          len(sc.fusionar_cambios(PREVIO["changes"], PREVIO["changes"])) == 1)

# --------------------------------------------------------------------------
# Validador.
# --------------------------------------------------------------------------

BUENO = {
    "generated_at": "2026-08-20T06:10:00+00:00",
    "season": "Season 5", "base_game": "Black Ops 7", "source": "wzstats.gg", "changes": [],
    "modes": {
        f"m{i}": {
            "label": f"Modo {i}", "url": "u", "context": f"ctx{i}",
            "weapons": [
                {"name": "A", "slug": "a", "tier": "S",
                 "positions": [{"range": "Long Range", "rank": 1, "role": "largo"}],
                 "weapon_type": "AR", "tags": [], "image": ""},
                {"name": "B", "slug": "b", "tier": "A",
                 "positions": [{"range": "Close Range", "rank": 1, "role": "corto"}],
                 "weapon_type": "SMG", "tags": [], "image": ""},
                {"name": "C", "slug": "c", "tier": "B",
                 "positions": [{"range": "Sniper", "rank": 1, "role": "sniper"}],
                 "weapon_type": "Sniper", "tags": [], "image": ""},
            ],
        } for i in range(3)
    },
    "perks": {
        f"m{i}": {"label": f"Modo {i}", "url": "u", "items": [
            {"name": "Ghost", "slot": "Perk 3", "tier": "META", "kind": "perk"},
            {"name": "Sprinter", "slot": "Perk 2", "tier": "A", "kind": "perk"},
            {"name": "Tempered", "slot": "Perk 3", "tier": "B", "kind": "perk"},
        ]} for i in range(3)
    },
    "builds": {
        f"arma{i}": {"name": f"Arma {i}", "max_level": 30, "builds": [
            {"context": "ctx0", "label": "Recommended", "code": "",
             "attachments": [{"slot": "Optic", "name": "X", "unlock": ""}]}
        ]} for i in range(20)
    },
}

print("\nvalidar_meta")
errores, _ = va.validar(BUENO)
comprobar("un meta.json correcto pasa", errores == [], str(errores))

malo = copy.deepcopy(BUENO)
malo["modes"]["m0"]["weapons"][0]["tier"] = "Z"
comprobar("caza un tier imposible", any("tier invalido" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["modes"]["m0"]["weapons"] = []
comprobar("caza un modo vacio", any("solo 0 armas" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
for w in malo["modes"]["m0"]["weapons"]:
    for p in w["positions"]:
        p["role"] = "otro"
comprobar("caza un modo sin ningun papel util",
          any("ningun arma tiene papel" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["builds"]["arma0"]["builds"][0]["attachments"] = []
comprobar("caza una build sin accesorios", any("sin accesorios" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
del malo["modes"]
comprobar("caza que falte una clave de la raiz", any("faltan claves" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["base_game"] = ""
comprobar("caza un base_game vacio", any("base_game" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["perks"]["m0"]["items"][0]["tier"] = "S"
comprobar("caza un tier de ventaja que no existe (las ventajas empiezan en META)",
          any("tier invalido" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["perks"]["m0"]["items"][0]["slot"] = ""
comprobar("caza una ventaja sin ranura", any("sin ranura" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["perks"]["m0"]["items"][0]["kind"] = "gadget"
comprobar("caza un tipo de ventaja inventado", any("tipo invalido" in e for e in va.validar(malo)[0]))

# Que wzstats tumbe las paginas de ventajas no puede impedir publicar las armas,
# que es lo principal de la web.


def romper(ruta: list, valor=None) -> str:
    """Errores del validador con una sola cosa cambiada (o quitada, si valor es None)."""
    d = copy.deepcopy(BUENO)
    d["warnings"] = []
    nodo = d
    for paso in ruta[:-1]:
        nodo = nodo[paso]
    if valor is None:
        del nodo[ruta[-1]]
    else:
        nodo[ruta[-1]] = valor
    try:
        return " | ".join(va.validar(d)[0])
    except Exception as exc:
        return f"el validador revienta: {exc!r}"


ARMA0 = ["modes", "m0", "weapons", 0]
BUILD0 = ["builds", "arma0", "builds", 0]
for ruta, valor, espera in (
        (ARMA0 + ["slug"], None, "'slug'"), (ARMA0 + ["tags"], None, "'tags'"),
        (ARMA0 + ["positions"], None, "'positions'"), (ARMA0, "FG42", "un arma: no es un objeto"),
        (["modes"], [1], "'modes'"), (["warnings"], "texto", "'warnings'"),
        (["warnings"], [3], "un aviso no es texto"), (["changes"], [{"kind": "sube"}], "un cambio"),
        (["season"], " ", "'season'"), (BUILD0, "x", "build arma0: no es un objeto"),
        (BUILD0 + ["context"], "", "no dice de que modo es"),
        (BUILD0 + ["attachments"], None, "'attachments'"),
        (["perks", "m0", "items"], None, "'items'"),
        (["perks", "m0", "items", 0, "tier"], ["META"], "'tier'"),
        (["perks", "m0", "items", 0, "name"], 5, "'name'"),
        (["builds", "arma0", "max_level"], "41", "'max_level'"),
        (ARMA0 + ["tags"], [5], "una etiqueta no es texto")):
    sale = romper(ruta, valor)
    comprobar(f"caza {'.'.join(map(str, ruta))} = {valor!r}", espera in sale, sale)
sin_slug = copy.deepcopy(BUENO)
sin_slug["modes"]["m0"]["weapons"][0]["slug"] = ""
errores, notas = va.validar(sin_slug)
comprobar("un arma sin enlace a su ficha queda escrita y no bloquea",
          errores == [] and any("sin enlace a su ficha" in n and "'A'" in n for n in notas), str(notas))
ajena = copy.deepcopy(BUENO)
ajena["builds"]["a"] = ajena["builds"].pop("arma0")
comprobar("un modo cuyas armas solo traen accesorios de otro modo queda escrito",
          not any("modo m0: ninguna" in n for n in va.validar(ajena)[1])
          and any("modo m1: ninguna" in n for n in va.validar(ajena)[1]), str(va.validar(ajena)[1]))
comprobar("un fichero que no es un objeto da error y no revienta", va.validar([1])[0] != [])
MANANA = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
comprobar("caza un 'desde' de manana", "futuro" in romper(ARMA0 + ["desde"], MANANA))

sin_perks = copy.deepcopy(BUENO)
sin_perks["perks"] = {}
errores, notas = va.validar(sin_perks)
comprobar("quedarse sin ventajas avisa pero no bloquea la publicacion",
          errores == [] and any("sin ventajas" in n for n in notas), str(errores))

conservadas = copy.deepcopy(BUENO)
conservadas["perks"]["m0"]["stale"] = True
conservadas["perks"]["m0"]["stale_since"] = "2026-09-07T06:10:00+00:00"
errores, notas = va.validar(conservadas)
comprobar("unas ventajas conservadas avisan pero no bloquean",
          errores == [] and any("conservado" in n for n in notas))

malo = copy.deepcopy(BUENO)
malo["modes"]["m0"]["weapons"][0]["desde"] = "el martes"
comprobar("caza una fecha de 'desde' que no es fecha",
          any("no es una fecha" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["modes"]["m0"]["weapons"][0]["desde"] = "2099-01-01"
comprobar("caza un 'desde' en el futuro",
          any("esta en el futuro" in e for e in va.validar(malo)[0]))

bien = copy.deepcopy(BUENO)
bien["modes"]["m0"]["weapons"][0]["desde"] = "2026-08-01"
comprobar("un 'desde' correcto no molesta", va.validar(bien)[0] == [])

malo = copy.deepcopy(BUENO)
malo["modes"]["m0"]["stale"] = True
malo["modes"]["m0"]["stale_since"] = "2026-08-19T06:10:00+00:00"
errores, notas = va.validar(malo)
comprobar("un modo conservado avisa pero no bloquea",
          errores == [] and any("conservado" in n for n in notas))

for puesto in (-1, 0, True):
    malo = copy.deepcopy(BUENO)
    malo["modes"]["m0"]["weapons"][0]["positions"][0]["rank"] = puesto
    comprobar(f"caza un puesto {puesto!r}", any("puesto" in e for e in va.validar(malo)[0]))

malo = copy.deepcopy(BUENO)
malo["modes"]["m0"]["weapons"][0]["image"] = "https://otro.example/a.png"
comprobar("caza una imagen de otro servidor", any("imagen" in e for e in va.validar(malo)[0]))
comprobar("y el scraper ni la recoge",
          sc.parse_meta_page(META_HTML.replace("img.wzstats.gg", "otro.example"))[0]["image"] == "")

viejo = copy.deepcopy(BUENO)
viejo["season_stale_since"] = "2026-08-01T06:10:00+00:00"
viejo["builds"]["arma0"]["stale_since"] = "2026-08-02T06:10:00+00:00"
errores, notas = va.validar(viejo)
comprobar("lo conservado por partes queda escrito y no bloquea",
          errores == [] and any("temporada conservada del 2026-08-01" in n for n in notas)
          and any("1 armas con accesorios conservados, el mas viejo del 2026-08-02" in n for n in notas))
comprobar("dice que hay accesorios de armas que no estan en ningun modo",
          any("ningun modo" in n and "arma0" in n for n in notas))

# --------------------------------------------------------------------------
# main() entero, con wzstats de mentira. Cada modo tiene un arma propia ademas
# de las comunes: la propia es la que perdia los accesorios al caerse su modo.
# --------------------------------------------------------------------------

print("\nmain() con un modo caido")


def pagina_meta(mode_id: str) -> str:
    return META_HTML.replace("M15 MOD 0", f"SOLO {mode_id}").replace("m15-mod-0", f"solo-{mode_id}")


def raspar(salida: pathlib.Path, caidas=(), paginas=None) -> tuple[int, dict]:
    """Lanza main() sin red. "caidas" son trozos de URL que hoy no contestan;
    "paginas", trozo de URL -> lo que contesta hoy en vez de lo normal."""
    def get_falso(url, session, tries=3):
        for trozo, html in (paginas or {}).items():
            if trozo in url:
                return html
        if any(c in url for c in caidas):
            raise sc.ErrorDeDescarga(f"{url}: caida de mentira")
        if "wzranked" in url:
            return "<title>Warzone Meta (Season 5 Reloaded, 2026)</title>"
        for m in sc.MODES:
            if url == m["url"]:
                return pagina_meta(m["id"])
            if url == m["perks_url"]:
                return PERKS_HTML
        return FICHA_NUEVA

    bueno = sc.get
    sc.get = get_falso
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            codigo = sc.main(["--salida", str(salida), "--pausa", "0"])
    finally:
        sc.get = bueno
    try:
        return codigo, json.loads(salida.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return codigo, {}


def fechar(salida: pathlib.Path, cuando: str) -> None:
    d = json.loads(salida.read_text(encoding="utf-8"))
    d["generated_at"] = cuando
    salida.write_text(json.dumps(d), encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    salida = pathlib.Path(tmp) / "meta.json"
    codigo, dia1 = raspar(salida)
    comprobar("un dia bueno sale con 0 y sin avisos", codigo == 0 and dia1["warnings"] == [])
    comprobar("y no marca nada como conservado", "stale_since" not in json.dumps(dia1))
    HOY = datetime.now(timezone.utc)
    AYER = (HOY - timedelta(days=1)).isoformat(timespec="seconds")
    fechar(salida, AYER)

    codigo, dia2 = raspar(salida, caidas=["/meta/ranked/resurgence", "wzranked",
                                         "best-loadouts/solo-multiplayer_ranked"])
    comprobar("el modo caido se conserva y se avisa",
              codigo == 0 and dia2["modes"]["resurgence_ranked"].get("stale") is True
              and len(dia2["warnings"]) == 1, str(dia2.get("warnings")))
    comprobar("el modo caido conserva los accesorios de sus armas propias",
              "solo-resurgence_ranked" in dia2["builds"])
    comprobar("y dice de que dia son",
              dia2["builds"].get("solo-resurgence_ranked", {}).get("stale_since") == AYER)
    comprobar("una ficha suelta que falla tambien queda fechada",
              dia2["builds"]["solo-multiplayer_ranked"].get("stale_since") == AYER)
    comprobar("una ficha releida hoy no lleva fecha vieja", "stale_since" not in dia2["builds"]["fg42"])
    comprobar("la temporada conservada queda fechada",
              dia2["season"] == dia1["season"] and dia2.get("season_stale_since") == AYER)
    fechar(salida, "2026-08-20T06:10:00+00:00")
    _, dia3 = raspar(salida, caidas=["/meta/ranked/resurgence", "wzranked"])
    comprobar("al segundo dia siguen los accesorios y la fecha es la primera",
              dia3["builds"].get("solo-resurgence_ranked", {}).get("stale_since") == AYER
              and dia3.get("season_stale_since") == AYER)
    _, dia4 = raspar(salida)
    comprobar("cuando todo vuelve, se quitan las marcas", "stale_since" not in json.dumps(dia4))

    # A los 7 dias sin poder releer algo, correo. Por dias de calendario: el cron
    # no corre siempre a la misma hora.
    a_medias = ["wzranked", "best-loadouts/solo-multiplayer_ranked"]
    fechar(salida, f"{(HOY - timedelta(days=6)).date()}T00:00:00+00:00")
    _, seis = raspar(salida, caidas=a_medias)
    comprobar("con 6 dias sin releer una ficha y la temporada, aun no se avisa",
              seis["warnings"] == [] and "season_stale_since" in seis, str(seis["warnings"]))
    raspar(salida)
    hace7 = str((HOY - timedelta(days=7)).date())
    fechar(salida, f"{hace7}T23:59:00+00:00")
    codigo, siete = raspar(salida, caidas=a_medias)
    texto = " | ".join(siete["warnings"])
    comprobar("con 7 dias avisa de la ficha, con su nombre y su fecha",
              f"SOLO multiplayer_ranked (dato del {hace7})" in texto, texto)
    comprobar("y de la temporada", f"temporada no se puede releer desde el {hace7}" in texto, texto)
    comprobar("un aviso por cada cosa, sin impedir que se guarde",
              codigo == 0 and len(siete["warnings"]) == 2, texto)
    _, sana = raspar(salida)
    comprobar("al releerse, el aviso desaparece", sana["warnings"] == [], str(sana["warnings"]))

    # Una lista a medias no esta vacia. Se engorda la de ayer en vez de recortar la
    # de hoy: lo de hoy contra el doble justo, y contra una mas.
    def engordar(modo: str, clave: str, cuantas: int, url: str = "") -> None:
        d = json.loads(salida.read_text(encoding="utf-8"))
        bloque = d["modes" if clave == "weapons" else "perks"][modo]
        base = bloque[clave][0]
        bloque[clave] = [dict(base, name=f"X{i}", slug=f"x{i}") for i in range(cuantas)]
        bloque["url"] = url or bloque["url"]
        bloque.pop("referencia", None)
        salida.write_text(json.dumps(d), encoding="utf-8")

    armas = len(sana["modes"]["resurgence"]["weapons"])
    ventajas = len(sana["perks"]["resurgence"]["items"])
    engordar("resurgence", "weapons", armas * 2 + 1)
    engordar("resurgence", "items", ventajas * 2 + 1)
    codigo, corta = raspar(salida)
    texto = " | ".join(corta["warnings"])
    comprobar("una lista de armas con menos de la mitad que ayer avisa",
              f"Resurgence: la lista ha bajado de {armas * 2 + 1} a {armas}," in texto, texto)
    comprobar("y una de ventajas tambien",
              f"Ventajas de Resurgence: la lista ha bajado de {ventajas * 2 + 1} a {ventajas}," in texto, texto)
    comprobar("se publica igual y solo avisa de esas dos",
              codigo == 0 and len(corta["warnings"]) == 2
              and len(corta["modes"]["resurgence"]["weapons"]) == armas, texto)
    engordar("resurgence", "weapons", armas * 2)
    engordar("resurgence", "items", ventajas * 2)
    _, mitad = raspar(salida)
    comprobar("con la mitad justa no avisa", mitad["warnings"] == [], str(mitad["warnings"]))
    engordar("multiplayer", "weapons", armas * 9, url="https://wzstats.gg/otro-juego")
    engordar("multiplayer", "items", ventajas * 9, url="https://wzstats.gg/otro-juego")
    _, otro = raspar(salida)
    comprobar("si el modo cambia de pagina, el tamano no se compara",
              otro["warnings"] == [], str(otro["warnings"]))

    # Encogiendo un poco cada dia nunca falta la mitad respecto a ayer.
    def con_armas(n: int) -> str:
        molde = META_HTML[META_HTML.index('<div class="loadout-container">'):META_HTML.index("</div>\n  <div class=\"loadout-container\">")] + "</div>"
        return '<div class="tier-list"><div class="tier-header">B Tier</div>' + "".join(
            molde.replace("FG42", f"ARMA {i}").replace("fg42", f"arma-{i}") for i in range(n)) + "</div>"

    encoge = pathlib.Path(tmp) / "encoge.json"
    dichos = []
    for n in (100, 60, 36, 22, 22, 13):
        _, d = raspar(encoge, paginas={"/warzone/meta/resurgence": con_armas(n)})
        dichos.append(" ".join(a for a in d["warnings"] if a.startswith("Resurgence:")))
        comprobar(f"   (la lista de mentira trae {n})", len(d["modes"]["resurgence"]["weapons"]) == n)
    comprobar("una lista que encoge poco a poco avisa al perder la mitad, una vez, y otra vez a la siguiente mitad",
              [bool(x) for x in dichos] == [False, False, True, False, False, True]
              and "de 100 a 36" in dichos[2] and "de 36 a 13" in dichos[5], str(dichos))
    encoge.unlink()

    # Fichas a medias: no vienen vacias, asi que pisaban la buena con codigo 0.
    medias = pathlib.Path(tmp) / "medias.json"
    enteras = {"best-loadouts/": ficha(5)}
    UNA = "best-loadouts/fg42"
    for que, html in (("con 1 accesorio de 5", ficha(1)),
                      ("con el titulo cambiado", ficha(5, temporada="")),
                      ("con el modo renombrado", ficha(5, "Warzone Resurrection"))):
        _, d = raspar(medias, paginas=enteras)
        comprobar(f"   (dia bueno, sin avisos, antes de la ficha {que})", d["warnings"] == [])
        fechar(medias, AYER)
        _, d = raspar(medias, paginas={UNA: html, **enteras})
        b = d["builds"]["fg42"]
        comprobar(f"una ficha {que} no pisa la buena, que queda fechada",
                  len(b["builds"][0]["attachments"]) == 5 and b["builds"][0]["context"] == "Warzone Resurgence"
                  and b.get("stale_since") == AYER, str(b))
        _, d = raspar(medias, paginas={"best-loadouts/": html})
        comprobar(f"y si vienen todas {que}, avisa el mismo dia",
                  any("no se pudieron leer los accesorios" in a for a in d["warnings"]), str(d["warnings"]))
        medias.unlink()
    raspar(medias, paginas=enteras)
    _, d = raspar(medias, paginas={UNA: ficha(3), **enteras})
    comprobar("un cambio normal de accesorios se publica", len(d["builds"]["fg42"]["builds"][0]["attachments"]) == 3)

    # Modos enteros que desaparecen de las fichas. wzstats los retira de verdad al cambiar
    # de temporada (06-11 y 09-11-2026): eso no puede avisar. Una ficha cortada, si.
    BR, RES, MP = "Warzone Battle Royale", "Warzone Resurgence", "Modern Warfare 4 Multiplayer"

    def modos(*contextos) -> str:
        return "".join(ficha(5, c) for c in contextos)

    def contextos(d: dict, slug: str) -> list:
        return [b["context"] for b in d["builds"][slug]["builds"]]

    tres = {"best-loadouts/": modos(BR, RES, MP)}
    raspar(medias, paginas=tres)
    fechar(medias, AYER)
    _, d = raspar(medias, paginas={UNA: modos(BR), **tres})
    comprobar("una ficha que pierde modos que las demas conservan no pisa la buena, y no avisa",
              contextos(d, "fg42") == [BR, RES, MP] and d["builds"]["fg42"].get("stale_since") == AYER
              and d["warnings"] == [], str((contextos(d, "fg42"), d["warnings"])))
    comprobar("las demas fichas se publican", "stale_since" not in d["builds"]["solo-resurgence"])
    d["builds"]["fg42"]["stale_since"] = f"{hace7}T00:00:00+00:00"
    medias.write_text(json.dumps(d), encoding="utf-8")
    _, d = raspar(medias, paginas={UNA: modos(BR), **tres})
    comprobar("a los 7 dias se da por cierto que wzstats lo ha quitado, sin correo",
              contextos(d, "fg42") == [BR] and d["warnings"] == [], str((contextos(d, "fg42"), d["warnings"])))
    medias.unlink()

    raspar(medias, paginas=tres)
    fechar(medias, AYER)
    _, d = raspar(medias, paginas={"best-loadouts/": modos(BR)})
    comprobar("si varios modos desaparecen de todas las fichas a la vez, se conservan y avisa ese dia",
              contextos(d, "fg42") == [BR, RES, MP]
              and any("no se pudieron leer los accesorios" in a for a in d["warnings"]),
              str((contextos(d, "fg42"), d["warnings"])))
    medias.unlink()

    raspar(medias, paginas=tres)
    fechar(medias, AYER)
    _, d = raspar(medias, paginas={"best-loadouts/": modos(BR, MP)})
    comprobar("si wzstats retira un modo de todas (09-11-2026), se publica y no avisa",
              contextos(d, "fg42") == [BR, MP] and d["warnings"] == [], str(d["warnings"]))
    medias.unlink()

    _, d = raspar(medias, paginas=tres)
    del d["builds"]["solo-battle_royale"]  # hoy es un arma recien salida
    medias.write_text(json.dumps(d), encoding="utf-8")
    fechar(medias, AYER)
    _, d = raspar(medias, paginas={"solo-battle_royale": modos(BR, RES), "best-loadouts/": modos(MP)})
    comprobar("si solo las armas nuevas traen ya unos modos (06-11-2026), se publica y no avisa",
              contextos(d, "fg42") == [MP] and d["warnings"] == [], str((contextos(d, "fg42"), d["warnings"])))
    medias.unlink()

    solo_zombies = modos("Black Ops 7 Zombies Zombies")
    raspar(medias, paginas={UNA: modos(RES), **tres})
    fechar(medias, AYER)
    sin_resurgence = {"best-loadouts/": modos(BR, MP)}
    for dia in range(9):
        _, d = raspar(medias, paginas={UNA: solo_zombies, **sin_resurgence})
        if d["warnings"]:
            break
        fechar(medias, (HOY - timedelta(days=1)).isoformat(timespec="seconds"))
        if d["builds"]["fg42"].get("stale_since"):
            d["builds"]["fg42"]["stale_since"] = f"{hace7}T00:00:00+00:00"
            medias.write_text(json.dumps(d), encoding="utf-8")
    comprobar("un arma que se queda sin modos nuestros porque los retiran (VS RECON) no manda correos",
              d["warnings"] == [] and contextos(d, "fg42") == ["Black Ops 7 Zombies Zombies"], str(d["warnings"]))
    medias.unlink()

    raspar(medias, paginas=enteras)
    fechar(medias, AYER)
    nueva_mala = ficha(5) + lista("SUELTA").replace("<ul", '<div class="playstyle-card"><div class="playstyle-text">NUEVA</div><ul') + "</div>"
    _, d = raspar(medias, paginas={UNA: nueva_mala, **enteras})
    comprobar("una configuracion nueva que llega con 1 accesorio de 5 no se publica",
              [b["label"] for b in d["builds"]["fg42"]["builds"]] == ["Recommended"]
              and d["builds"]["fg42"].get("stale_since") == AYER, str(d["builds"]["fg42"]))
    medias.unlink()

    # Sin enlace a su ficha no hay slug: ni accesorios, ni apunte, ni aviso nunca.
    raspar(medias, paginas=enteras)
    sin_enlace = {"/warzone/meta/resurgence": pagina_meta("resurgence").replace(
        '<a href="/best-loadouts/solo-resurgence">ver</a>', ""), **enteras}
    _, d = raspar(medias, paginas=sin_enlace)
    apunte = d.get("sin_accesorios", {}).get("solo resurgence")
    comprobar("un arma buena sin enlace a su ficha queda apuntada", bool(apunte) and d["warnings"] == [],
              str(d.get("sin_accesorios")))
    d["sin_accesorios"] = {"solo resurgence": {"desde": hace7}}
    medias.write_text(json.dumps(d), encoding="utf-8")
    _, d = raspar(medias, paginas=sin_enlace)
    comprobar("y a los 7 dias avisa", any("SOLO resurgence" in a for a in d["warnings"]), str(d["warnings"]))
    _, d = raspar(medias, paginas=sin_enlace)
    comprobar("una sola vez", d["warnings"] == [], str(d["warnings"]))
    medias.unlink()

    # Un tier nuevo solo se lleva por delante su modo, no los cinco.
    raspar(medias, paginas=enteras)
    codigo, d = raspar(medias, paginas={"/meta/ranked/resurgence": META_HTML.replace("A Tier", "B+ Tier")})
    comprobar("un tier que no conocemos deja ese modo con lo de ayer, avisa y publica los demas",
              codigo == 0 and d["modes"]["resurgence_ranked"].get("stale") is True
              and [m for m in d["modes"].values() if m.get("stale")] == [d["modes"]["resurgence_ranked"]]
              and any("Resurgence Ranked" in a for a in d["warnings"]), str(d["warnings"]))
    medias.unlink()

    # Un arma que nunca se ha podido leer: sin nada que conservar, no habia ni fecha.
    nunca = pathlib.Path(tmp) / "nunca.json"
    _, d = raspar(nunca, caidas=[UNA])
    comprobar("un arma sin accesorios desde el primer dia queda apuntada, sin avisar aun",
              "fg42" in d.get("sin_accesorios", {}) and d["warnings"] == [], str(d["warnings"]))
    d.setdefault("sin_accesorios", {}).setdefault("fg42", {})["desde"] = hace7
    nunca.write_text(json.dumps(d), encoding="utf-8")
    _, d = raspar(nunca, caidas=[UNA])
    comprobar("a los 7 dias avisa con su nombre",
              any("nunca" in a and "FG42" in a and hace7 in a for a in d["warnings"]), str(d["warnings"]))
    _, d = raspar(nunca, caidas=[UNA])
    comprobar("y al octavo ya no: hay armas que no llevan", d["warnings"] == [], str(d["warnings"]))
    _, d = raspar(nunca)
    comprobar("cuando se lee, se borra el apunte", "sin_accesorios" not in d and "fg42" in d["builds"])
    nunca.unlink()

    tope, sc.BUILD_BUDGET = sc.BUILD_BUDGET, 3
    try:
        _, d = raspar(nunca)
    finally:
        sc.BUILD_BUDGET = tope
    comprobar("si hay mas armas buenas que fichas se abren, lo dice",
              any("solo se leen los accesorios de 3" in a for a in d["warnings"]), str(d["warnings"]))
    _, d = raspar(nunca, paginas={"wzranked": "<title>Warzone Meta</title><p>Season 2, 2024</p>"})
    comprobar("una temporada vieja en el texto no pasa por la de hoy",
              d["season"] == "Season 5 Reloaded, 2026" and "season_stale_since" in d, d["season"])
    nunca.unlink()

    # Un modo que falta del todo: no hay nada que conservar, asi que tiene que
    # avisar cada dia, porque el validador deja publicar con 3 modos o mas.
    vacio = pathlib.Path(tmp) / "sin-previo.json"
    for dia in ("el primer dia", "y tambien el segundo"):
        _, falta = raspar(vacio, caidas=["/meta/ranked/resurgence"])
        comprobar(f"un modo que falta avisa {dia}",
                  "resurgence_ranked" not in falta["modes"]
                  and any("Resurgence Ranked" in a for a in falta["warnings"]), str(falta["warnings"]))
    vacio.unlink()

    antes = salida.read_bytes()
    codigo, _ = raspar(salida, caidas=[m["url"] for m in sc.MODES])
    comprobar("si no se lee ningun modo, sale con 1 y no toca el fichero",
              codigo == 1 and salida.read_bytes() == antes)

    salida.write_text('{"modes": {"resur', encoding="utf-8")
    codigo, _ = raspar(salida)
    comprobar("un JSON anterior roto no se pisa",
              codigo == 1 and salida.read_text(encoding="utf-8") == '{"modes": {"resur')

    # JSON valido, pero con otra forma: antes reventaba a mitad sin decir que fichero.
    for clave, valor in (("modes", []), ("builds", {"fg42": "x"}), ("changes", "x"), ("season", 5),
                         ("modes", {"resurgence": {"weapons": [{"name": "FG42"}]}})):
        roto = json.dumps(dict(json.loads(antes), **{clave: valor}))
        salida.write_text(roto, encoding="utf-8")
        try:
            codigo, _ = raspar(salida)
        except Exception as exc:
            codigo = repr(exc)
        comprobar(f"un JSON anterior con '{clave}' de otra forma se para sin pisarlo",
                  codigo == 1 and salida.read_text(encoding="utf-8") == roto, str(codigo))

    # Y con la forma buena pero un tipo cambiado mas adentro.
    for donde, valor in ((["modes", "resurgence", "referencia"], "x"),
                         (["perks", "resurgence", "referencia"], "x"),
                         (["modes", "resurgence", "weapons", 0, "name"], ["FG42"]),
                         (["modes", "resurgence", "weapons", 0, "slug"], 5),
                         (["modes", "resurgence", "weapons", 0, "tier"], ["S"]),
                         (["modes", "resurgence", "weapons", 0, "image"], 5),
                         (["modes", "resurgence", "weapons", 0, "desde"], 20260820),
                         (["builds", "fg42", "builds", 0, "attachments"], 5),
                         (["builds", "fg42", "builds", 0, "label"], ["x"]),
                         (["builds", "fg42", "builds", 0, "context"], ["x"]),
                         (["sin_accesorios"], {"fg42": {"desde": 20260820}}),
                         (["changes"], [{"mode": ["x"]}])):
        d = json.loads(antes)
        nodo_ = d
        for paso in donde[:-1]:
            nodo_ = nodo_[paso]
        nodo_[donde[-1]] = valor
        d["generated_at"] = HOY.isoformat(timespec="seconds")
        roto = json.dumps(d)
        salida.write_text(roto, encoding="utf-8")
        try:
            codigo, _ = raspar(salida, caidas=[UNA] if donde[0] == "sin_accesorios" else ())
        except Exception as exc:
            codigo = repr(exc)
        comprobar(f"un JSON anterior con {'.'.join(map(str, donde))} = {valor!r} se para sin pisarlo",
                  codigo == 1 and salida.read_text(encoding="utf-8") == roto, str(codigo))

    salida.write_bytes(antes)
    volcar = json.dump

    def disco_lleno(*a, **k):
        raise OSError("disco lleno de mentira")

    # Se corta en mitad de la escritura, sea cual sea la forma de escribir.
    escribir = pathlib.Path.write_text

    def escribir_a_medias(self, texto, *a, **k):
        escribir(self, texto[:50], *a, **k)
        disco_lleno()

    json.dump = disco_lleno
    pathlib.Path.write_text = escribir_a_medias
    try:
        raspar(salida)
    except OSError:
        pass
    finally:
        json.dump = volcar
        pathlib.Path.write_text = escribir
    comprobar("un corte al escribir deja entero el JSON de antes", salida.read_bytes() == antes)
    comprobar("y no deja restos", [f.name for f in pathlib.Path(tmp).iterdir()] == ["meta.json"])

# --------------------------------------------------------------------------
# Workflow, dependencias y servidor de pruebas: se leen como texto.
# --------------------------------------------------------------------------

print("\nworkflow y dependencias")
flujo = (RAIZ / ".github/workflows/update-meta.yml").read_text(encoding="utf-8")
trozos = re.split(r"^  (\w+):$", flujo[flujo.index("\njobs:"):], flags=re.M)
trabajos = dict(zip(trozos[1::2], trozos[2::2]))
sin_notas = {n: re.sub(r"^\s*#.*$", "", c, flags=re.M) for n, c in trabajos.items()}
ajenos = [n for n, c in sin_notas.items() if "pip install" in c or "scrape.py" in c]
comprobar("hay un job que instala y raspa", ajenos != [])
comprobar("el job que instala y raspa no puede escribir en nada",
          all(": write" not in sin_notas[n] for n in ajenos), str(ajenos))
comprobar("ni se queda con la credencial de git",
          all("persist-credentials: false" in sin_notas[n] for n in ajenos))
comprobar("el aviso corre siempre y mira todos los jobs",
          "if: always()" in sin_notas["avisar"]
          and all(f"needs.{n}.result" in sin_notas["avisar"] for n in trabajos if n != "avisar"))
pasos_avisar = re.split(r"^      - ", sin_notas["avisar"], flags=re.M)
comprobar("un push no repite el correo de un aviso de otro dia",
          any("AVISOS" in p and "if: github.event_name != 'push'" in p for p in pasos_avisar))
comprobar("pero si el despliegue falla avisa tambien en un push",
          any("ESTADO_DEPLOY" in p and "event_name" not in p for p in pasos_avisar))
pedidos = [l for l in (AQUI / "requirements.txt").read_text(encoding="utf-8").splitlines()
           if l and not l.startswith("#")]
comprobar("todas las dependencias llevan version y huella",
          all(re.fullmatch(r"[\w-]+==[\w.]+ --hash=sha256:[0-9a-f]{64}", l) for l in pedidos))
comprobar("el servidor de pruebas solo escucha en este PC",
          re.search(r"^& \$python -m http\.server .*--bind 127\.0\.0\.1",
                    (AQUI / "servidor-pruebas.ps1").read_text(encoding="utf-8-sig"), re.M))

# --------------------------------------------------------------------------
# Service worker y pagina, ejecutados de verdad con un navegador de mentira.
# --------------------------------------------------------------------------

SIN_VENTANA = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def nodo(programa: str, fichero: pathlib.Path) -> dict:
    r = subprocess.run(["node", "-e", programa, "--", str(fichero)], capture_output=True,
                       text=True, encoding="utf-8", timeout=60, **SIN_VENTANA)
    if r.returncode or not r.stdout:
        return {"error": r.stderr[-600:] or "sin salida"}
    return json.loads(r.stdout)


SW_JS = r"""
const fs = require("fs");
const codigo = fs.readFileSync(process.argv[process.argv.length - 1], "utf8");
const BASE = "https://x.test/app/";
const META = d => JSON.stringify({generated_at: d, modes: {resurgence: {}}});
const PAGINA = "<html>armeria-perfil</html>", LOGIN = "<html>Bienvenido al WiFi del hotel</html>";
const resp = (texto, status = 200, tipo = "text/html") => {
  const r = new Response(texto, {status, headers: {"content-type": tipo}});
  const clon = r.clone.bind(r);
  Object.defineProperty(r, "type", {value: "basic"});
  r.clone = () => { const c = clon(); Object.defineProperty(c, "type", {value: "basic"}); return c; };
  return r;
};
const clave = r => new URL(typeof r === "string" ? r : r.url, BASE).href;
const buena = async u => {
  const p = new URL(clave(u)).pathname;
  if (/meta\.json$/.test(p)) return resp(META("hoy"), 200, "application/json");
  if (/(\/|\.html)$/.test(p)) return resp(PAGINA);
  return resp("icono", 200, "image/png");
};
// Un navegador nuevo por caso: almacenes propios y una red que se cambia sobre la marcha.
async function navegador(almacenes) {
  const n = {red: buena, almacenes, oyentes: {}, pendientes: []};
  const abrir = k => {
    const a = almacenes[k] = almacenes[k] || {};
    return {match: async r => a[clave(r)] && a[clave(r)].clone(),
            put: async (r, v) => { await new Promise(ok => setTimeout(ok, 5)); a[clave(r)] = v; },
            add: async u => { const r = await n.red(u); if (!r.ok) throw new Error("add"); a[clave(u)] = r; }};
  };
  const caches = {open: async k => abrir(k), keys: async () => Object.keys(almacenes),
                  delete: async k => delete almacenes[k]};
  const self = {addEventListener: (t, f) => { n.oyentes[t] = f; }, skipWaiting() {},
                clients: {claim() {}}, location: {origin: "https://x.test", href: BASE + "sw.js"}};
  // Los plazos del codigo se cumplen enseguida.
  const pronto = (f, ms, ...a) => setTimeout(f, Math.min(ms, 60), ...a);
  new Function("self", "caches", "fetch", "setTimeout", codigo)(self, caches, u => n.red(u), pronto);
  n.lanzar = async (t, ev) => {
    let p; const espera = [];
    ev.respondWith = x => { p = x; }; ev.waitUntil = x => { espera.push(x); };
    n.oyentes[t](ev);
    const r = await p;
    n.sinEspera = !espera.length;
    // Una red colgada no acaba nunca: no se la espera mas que un momento.
    await Promise.race([Promise.all(espera), new Promise(ok => setTimeout(ok, 100))]);
    return r;
  };
  n.pedir = async (ruta, mode = "cors") => {
    const r = await Promise.race([n.lanzar("fetch", {request: {method: "GET", url: BASE + ruta, mode}}),
                                  new Promise(ok => setTimeout(ok, 1000, "colgado"))]).catch(() => null);
    return r === "colgado" ? r : !r ? "nada" : r.type === "error" ? "error" : r.status + " " + await r.text();
  };
  n.instalar = async () => {
    try { await n.lanzar("install", {}); } catch (e) { return "fallo"; }
    await n.lanzar("activate", {});
    return "instalado";
  };
  return n;
}
const corta = async () => { throw new Error("sin red"); };
const cuelga = () => new Promise(() => {});
(async () => {
  const s = {};
  let n = await navegador({"armeria-v1": {}, "otro-proyecto-v3": {}});
  s.instala = await n.instalar();
  s.caches = Object.keys(n.almacenes);
  n.red = corta;
  s.sinDatos = await n.pedir("data/meta.json");
  s.sinRedPagina = await n.pedir("?x=1", "navigate");
  // Con datos y pagina buenos guardados, la red contesta cada vez una cosa mala.
  n.red = buena;
  await n.pedir("data/meta.json");
  s.guardaConEspera = !n.sinEspera;
  for (const [caso, red] of Object.entries({
    corte: corta, error404: async () => resp("no esta", 404), error500: async () => resp("roto", 500),
    portal: async () => resp(LOGIN), jsonAjeno: async () => resp("{}", 200, "application/json"), cuelga})) {
    n.red = red;
    s[caso] = [await n.pedir("data/meta.json"), await n.pedir("", "navigate")];
    n.red = corta;
    s[caso].push(await n.pedir("data/meta.json"), await n.pedir("", "navigate"));
  }
  n.red = async u => /meta/.test(clave(u)) ? resp(META("nueva"), 200, "application/json") : buena(u);
  s.frescos = await n.pedir("data/meta.json");
  n.red = async () => resp(LOGIN);
  s.icono = await (async () => {
    const m = await navegador({}); m.red = async () => resp(LOGIN); await m.pedir("icons/otro.png");
    m.red = corta; return m.pedir("icons/otro.png");
  })();
  n = await navegador({});
  n.red = async () => resp("no esta", 404);
  s.sinCopia404 = await n.pedir("data/meta.json");
  // Version nueva sobre una vieja que tenia los datos.
  const vieja = () => ({"armeria-v1": {[BASE + "data/meta.json"]: resp(META("ayer"), 200, "application/json")}});
  n = await navegador(vieja());
  s.actualiza = await n.instalar();
  n.red = corta;
  s.trasActualizar = [Object.keys(n.almacenes).includes("armeria-v1"), await n.pedir("data/meta.json")];
  n = await navegador(vieja());
  n.red = async u => /icons/.test(clave(u)) ? buena(u) : corta();
  s.aMedias = [await n.instalar(), Object.keys(n.almacenes).includes("armeria-v1")];
  n = await navegador({});
  n.red = async u => /icons/.test(clave(u)) ? corta() : buena(u);
  s.sinIcono = await n.instalar();
  console.log(JSON.stringify(s));
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
"""

PAGINA_JS = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[process.argv.length - 1], "utf8");
const codigo = /<script>([\s\S]*?)<\/script>/.exec(html)[1];
class El {
  constructor() { this.innerHTML = ""; this.textContent = ""; this.hidden = true; this.value = "";
                  this.dataset = {}; this.style = {}; this.hijos = []; this.clases = new Set();
                  this.classList = {toggle: (c, si) => { si ? this.clases.add(c) : this.clases.delete(c); }}; }
  appendChild(h) { this.hijos.push(h); }
  addEventListener() {} setAttribute() {}
  get todo() { return this.innerHTML + this.textContent + this.hijos.map(h => h.todo).join(""); }
}
// Un fallo sin capturar es la pagina a medias: se ve en lo que falta, no para las demas.
process.on("unhandledRejection", () => {});
async function abrir(datos, {perfil = null, guarda = true} = {}) {
  const els = {}, el = id => els[id] = els[id] || new El();
  const document = {getElementById: el, querySelector: el, createElement: () => new El(),
                    addEventListener() {}, querySelectorAll: () => []};
  const localStorage = {getItem: () => perfil && JSON.stringify(perfil),
                        setItem() { if (!guarda) throw new Error("lleno"); }};
  const fetch = async () => ({ok: true, status: 200, json: async () => datos});
  const window = {addEventListener() {}};
  new Function("document", "localStorage", "fetch", "window", "navigator", "location", "console", codigo)(
    document, localStorage, fetch, window, {}, {protocol: "https:"}, {error() {}});
  await new Promise(ok => setTimeout(ok, 20));
  return {error: el("error").hidden ? "" : el("error").textContent, avisos: el("avisos").innerHTML,
          ojo: el("#stamp .dot").clases.has("ojo"), equipo: el("loadout").todo, tag: el("tag").innerHTML,
          ventajas: el("perks-sub").textContent, ventajasOcultas: el("perks-panel").hidden,
          cambios: el("changes").todo};
}
const arma = (name, slug, role, mas) => Object.assign({name, slug, tier: "S", weapon_type: "SMG", tags: [],
  image: "", positions: [{range: "Close Range", rank: 1, role}]}, mas);
const datos = (mas, armas) => Object.assign({generated_at: new Date().toISOString(), season: "S1", base_game: "J",
  warnings: [], changes: [], builds: {}, perks: {resurgence: {items: [{name: "Ghost", slot: "Perk 1", tier: "META"}]}},
  modes: {resurgence: {label: "Resurgence", context: "Warzone Resurgence", url: "u",
          weapons: armas || [arma("VIEJA", "vieja", "corto")]}}}, mas);
(async () => {
  const s = {};
  s.bien = await abrir(datos());
  s.viejos = await abrir(datos({generated_at: new Date(Date.now() - 72 * 36e5).toISOString()}));
  s.futuro = await abrir(datos({generated_at: "2099-01-01T00:00:00+00:00"}));
  s.sinFecha = await abrir(datos({generated_at: "<b>ayer</b>"}));
  s.sinTags = await abrir(datos({}, [{name: "ROTA", slug: "rota", tier: "S"}]));
  s.perfilRoto = await abrir(datos(), {perfil: {tag: 5, mode: 3, style: {}, avoid: "x", playerLevel: "9"}});
  s.noGuarda = await abrir(datos({modes: {otro: datos().modes.resurgence}}), {perfil: {mode: "ninguno"}, guarda: false});
  const nivel = {perfil: {playerLevel: 5}};
  s.armaNueva = await abrir(datos({}, [arma("NUEVA", "nueva-mw4", "corto")]), nivel);
  s.armaVieja = await abrir(datos({}, [arma("VIEJA", "vieja", "corto")]), nivel);
  s.armaTabla = await abrir(datos({}, [arma("HAN", "han-86-mw4", "corto")]), nivel);
  s.sinMeta = await abrir(datos({perks: {resurgence: {items: [{name: "X", slot: "Perk 1", tier: "B"}]}}}));
  s.cambios = await abrir(datos({changes: Array.from({length: 45}, (_, i) =>
    ({mode: "resurgence", weapon: "W" + i, kind: "entra", to: "<i>"}))}));
  console.log(JSON.stringify(s));
})();
"""
print("\nservice worker")
if shutil.which("node"):
    sw = nodo(SW_JS, RAIZ / "docs/sw.js")
    comprobar("las pruebas del service worker llegan al final", "error" not in sw, str(sw))
    if "error" not in sw:
        comprobar("borra su cache vieja y deja la de otros proyectos",
                  "armeria-v1" not in sw["caches"] and "otro-proyecto-v3" in sw["caches"], str(sw["caches"]))
        comprobar("sin red y sin datos guardados, meta.json falla en vez de devolver la pagina",
                  sw["sinDatos"] == "error", sw["sinDatos"])
        comprobar("sin red, la pagina si se abre con la guardada", "armeria-perfil" in sw["sinRedPagina"])
        for caso, que in (("corte", "sin red"), ("error404", "con un 404"), ("error500", "con un 500"),
                          ("portal", "con la pagina de un WiFi que contesta 200"),
                          ("jsonAjeno", "con un JSON que no es el nuestro"),
                          ("cuelga", "con una red que no contesta")):
            datos, pagina, datos2, pagina2 = sw[caso]
            comprobar(f"{que}, salen los datos y la pagina guardados",
                      '"hoy"' in datos and "armeria-perfil" in pagina, str(sw[caso]))
            comprobar("   y lo guardado sigue siendo lo bueno",
                      '"hoy"' in datos2 and "armeria-perfil" in pagina2, str(sw[caso]))
        comprobar("con red buena gana el dato fresco", '"nueva"' in sw["frescos"], sw["frescos"])
        comprobar("un icono tampoco se guarda si llega la pagina del WiFi", sw["icono"] == "nada", sw["icono"])
        comprobar("sin copia, el error se ensena tal cual", sw["sinCopia404"].startswith("404"), sw["sinCopia404"])
        comprobar("guardar la copia va con waitUntil", sw["guardaConEspera"])
        comprobar("al cambiar de version, los datos guardados se conservan",
                  sw["actualiza"] == "instalado" and sw["trasActualizar"][0] is False
                  and '"ayer"' in sw["trasActualizar"][1], str(sw["trasActualizar"]))
        comprobar("sin la pagina no se instala, y la version vieja sigue entera",
                  sw["aMedias"] == ["fallo", True], str(sw["aMedias"]))
        comprobar("un icono que falta no impide instalar", sw["sinIcono"] == "instalado", sw["sinIcono"])

    print("\npagina")
    p = nodo(PAGINA_JS, RAIZ / "docs/index.html")
    comprobar("las pruebas de la pagina llegan al final", "error" not in p, str(p))
    if "error" not in p:
        comprobar("un dia bueno: sin avisos, punto verde y con arma",
                  p["bien"]["avisos"] == "" and p["bien"]["error"] == "" and not p["bien"]["ojo"]
                  and "VIEJA" in p["bien"]["equipo"], str(p["bien"]))
        comprobar("datos de 3 dias: lo dice y el punto deja de ser verde",
                  "3 días" in p["viejos"]["avisos"] and p["viejos"]["ojo"], str(p["viejos"]["avisos"]))
        for caso in ("futuro", "sinFecha"):
            comprobar(f"fecha mala ({caso}): dice que no sabe de cuando son",
                      "No sé de cuándo" in p[caso]["avisos"] and p[caso]["ojo"], str(p[caso]["avisos"]))
        comprobar("datos que no sabe pintar: no le echa la culpa a la conexion",
                  "han llegado" in p["sinTags"]["error"], p["sinTags"]["error"])
        comprobar("un perfil guardado con basura no rompe la pagina",
                  p["perfilRoto"]["error"] == "" and "Jugador" in p["perfilRoto"]["tag"]
                  and "VIEJA" in p["perfilRoto"]["equipo"], str(p["perfilRoto"]))
        comprobar("si el navegador no deja guardar, lo dice", "no me deja guardar" in p["noGuarda"]["avisos"])
        comprobar("un arma de temporada con el nivel puesto: dice que no sabe su nivel",
                  "No sé a qué nivel" in p["armaNueva"]["equipo"], p["armaNueva"]["equipo"])
        comprobar("y no lo dice de las que no son de MW4 ni de las que si estan en la tabla",
                  "No sé a qué nivel" not in p["armaVieja"]["equipo"] + p["armaTabla"]["equipo"])
        comprobar("sin ventajas META ni A, el panel lo explica en vez de desaparecer",
                  not p["sinMeta"]["ventajasOcultas"] and "ninguna ventaja" in p["sinMeta"]["ventajas"])
        comprobar("mas de 40 movimientos: dice cuantos faltan, y lo de fuera va escapado",
                  "5 más" in p["cambios"]["cambios"] and "<i>" not in p["cambios"]["cambios"])
else:
    sin_mirar.append("la pagina y el service worker (no hay Node)")
    print("  SIN MIRAR  el service worker y la pagina: no hay Node en esta maquina")

# --------------------------------------------------------------------------
# comprobar.ps1 contra una web de mentira en este PC. Solo en Windows, que es
# donde se usa.
# --------------------------------------------------------------------------

print("\ncomprobar.ps1")
PWSH = shutil.which("pwsh") if os.name == "nt" else None
if PWSH:
    def publicado(horas: float = 1, armas: int = 3, modos: int = 5, **mas) -> bytes:
        cuando = datetime.now(timezone.utc) - timedelta(hours=horas)
        return json.dumps(dict({
            "generated_at": cuando.isoformat(timespec="seconds"), "warnings": [],
            "modes": {f"m{i}": {"weapons": [{"name": "A"}] * armas} for i in range(modos)},
            "builds": {f"b{i}": {} for i in range(20)}}, **mas)).encode()

    CASOS = {  # ruta: (respuesta, codigo de salida, lo que tiene que decir)
        "bien": ((200, publicado()), 0, "5 modos leidos ese dia, 15 armas, 20 con accesorios"),
        "404": ((404, b"no esta"), 1, "contesta con un error"),
        "html": ((200, b"<html>login</html>"), 1, "no son los datos"),
        "nada": ((200, b""), 1, "no son los datos"),
        "viejo": ((200, publicado(horas=100)), 1, "sin actualizar"),
        "futuro": ((200, publicado(horas=-30)), 1, "en el futuro"),
        "vacios": ((200, publicado(armas=0)), 1, "con solo 0 armas"),
        "cuatro": ((200, publicado(modos=4)), 1, "solo 4 modos"),
        "aviso": ((200, publicado(warnings=["algo"])), 1, "warning en los datos"),
        "sinfichas": ((200, publicado(builds={})), 1, "armas con accesorios"),
    }

    class Web(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            codigo, cuerpo = CASOS[self.path.strip("/")][0]
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *a):
            pass

    def mirar(url: str) -> tuple[int, str]:
        r = subprocess.run([PWSH, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(AQUI / "comprobar.ps1"), "-SoloPublicado", "-Url", url],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=90, stdin=subprocess.DEVNULL, **SIN_VENTANA)
        return r.returncode, r.stdout + r.stderr

    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{web.server_port}/"
    with concurrent.futures.ThreadPoolExecutor(4) as grupo:
        salidas = dict(zip(CASOS, grupo.map(lambda c: mirar(base + c), CASOS)))
    web.shutdown()
    web.server_close()
    for caso, (_, codigo, dice) in CASOS.items():
        sale, texto = salidas[caso]
        comprobar(f"{caso}: sale {codigo} y dice por que", sale == codigo and dice in texto, texto)
    # Con la web de mentira ya cerrada: nadie contesta en ese puerto.
    sale, texto = mirar(base + "bien")
    comprobar("si no ha podido mirar nada, sale 1 y no dice que va bien",
              sale == 1 and "NO LO SE" in texto and "va bien" not in texto, texto)
else:
    sin_mirar.append("comprobar.ps1 (solo en Windows con PowerShell 7)")
    print("  SIN MIRAR  solo se prueba en Windows con PowerShell 7")

print()
if fallos:
    print(f"{len(fallos)} prueba(s) fallida(s):")
    for f in fallos:
        print(f"  - {f}")
    sys.exit(1)
print("Todas las pruebas pasan." if not sin_mirar
      else "Pasan las que se han hecho. SIN MIRAR: " + " ni ".join(sin_mirar))
