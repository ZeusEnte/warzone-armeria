"""Pruebas del scraper y del validador. Sin red y sin dependencias extra.

    python scripts/pruebas.py

Usa asserts y trozos de HTML recortados de wzstats.gg. No pretenden cubrirlo
todo: cubren lo que ya se rompio alguna vez (los dos vocabularios de categoria,
los dos disenos de ficha, el codigo de canje colgando fuera de la lista) y la
logica nueva de recuperacion, que es la que no se puede probar a mano sin
esperar a que wzstats se caiga.
"""
from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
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

print("\ndetector de Modern Warfare 4 en Warzone")
sin_mw4 = {"resurgence": {"weapons": [{"slug": "fg42"}, {"slug": "kar98k"}]}}
con_mw4 = {"resurgence": {"weapons": [{"slug": "fg42"}, {"slug": "nueva-mw4"}]}}
solo_bo7 = {"multiplayer": {"weapons": [{"slug": "arma-mw4"}]}}
conservado_mw4 = {"resurgence": {"stale": True, "weapons": [{"slug": "nueva-mw4"}]}}
comprobar("sin slugs -mw4 no dispara el aviso", sc.detectar_mw4(sin_mw4) is False)
comprobar("un slug -mw4 en un modo de Warzone dispara el aviso", sc.detectar_mw4(con_mw4) is True)
comprobar("un slug -mw4 en Black Ops 7 (no es modo de Warzone) no cuenta",
          sc.detectar_mw4(solo_bo7) is False)
comprobar("un modo conservado (stale) no dispara el aviso", sc.detectar_mw4(conservado_mw4) is False)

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


def raspar(salida: pathlib.Path, caidas=()) -> tuple[int, dict]:
    """Lanza main() sin red. "caidas" son trozos de URL que hoy no contestan."""
    def get_falso(url, session, tries=3):
        if any(c in url for c in caidas):
            raise sc.ErrorDeDescarga(f"{url}: caida de mentira")
        if "wzranked" in url:
            return "Season 5 Reloaded, 2026"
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
        salida.write_text(json.dumps(d), encoding="utf-8")

    armas = len(sana["modes"]["resurgence"]["weapons"])
    ventajas = len(sana["perks"]["resurgence"]["items"])
    engordar("resurgence", "weapons", armas * 2 + 1)
    engordar("resurgence", "items", ventajas * 2 + 1)
    codigo, corta = raspar(salida)
    texto = " | ".join(corta["warnings"])
    comprobar("una lista de armas con menos de la mitad que ayer avisa",
              f"Resurgence: la lista ha pasado de {armas * 2 + 1} a {armas} " in texto, texto)
    comprobar("y una de ventajas tambien",
              f"Ventajas de Resurgence: la lista ha pasado de {ventajas * 2 + 1} a {ventajas} " in texto, texto)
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
pedidos = [l for l in (AQUI / "requirements.txt").read_text(encoding="utf-8").splitlines()
           if l and not l.startswith("#")]
comprobar("todas las dependencias llevan version y huella",
          all(re.fullmatch(r"[\w-]+==[\w.]+ --hash=sha256:[0-9a-f]{64}", l) for l in pedidos))
comprobar("el servidor de pruebas solo escucha en este PC",
          re.search(r"^& \$python -m http\.server .*--bind 127\.0\.0\.1",
                    (AQUI / "servidor-pruebas.ps1").read_text(encoding="utf-8-sig"), re.M))

# --------------------------------------------------------------------------
# Service worker, ejecutado de verdad con un navegador de mentira.
# --------------------------------------------------------------------------

print("\nservice worker")
SW_JS = r"""
const fs = require("fs");
const almacenes = {"armeria-v1": {}, "otro-proyecto-v3": {}};
const clave = r => new URL(typeof r === "string" ? r : r.url, "https://x.test/app/").href;
const abrir = n => {
  const a = almacenes[n] = almacenes[n] || {};
  return {match: async r => a[clave(r)], put: async (r, v) => { a[clave(r)] = v; },
          add: async u => { a[clave(u)] = {de: clave(u)}; }};
};
global.caches = {
  open: async n => abrir(n), keys: async () => Object.keys(almacenes),
  delete: async n => delete almacenes[n],
  match: async r => { for (const n in almacenes) { const v = await abrir(n).match(r); if (v) return v; } },
};
const oyentes = {};
global.self = {addEventListener: (t, f) => { oyentes[t] = f; }, skipWaiting() {},
               clients: {claim() {}}, location: {origin: "https://x.test"}};
global.Response = {error: () => ({de: "error"})};
global.fetch = async () => { throw new Error("sin red"); };
(0, eval)(fs.readFileSync(process.argv[process.argv.length - 1], "utf8"));
const lanzar = async (t, ev) => { let p; ev.waitUntil = ev.respondWith = x => { p = x; }; oyentes[t](ev); return p; };
const pedir = async (ruta, mode) => {
  const r = await lanzar("fetch", {request: {method: "GET", url: "https://x.test/app/" + ruta, mode}});
  return r ? r.de : "nada";
};
(async () => {
  await lanzar("install", {});
  await lanzar("activate", {});
  console.log(JSON.stringify({
    caches: Object.keys(almacenes), datos: await pedir("data/meta.json", "cors"),
    pagina: await pedir("?x=1", "navigate"),
  }));
})();
"""
if shutil.which("node"):
    r = subprocess.run(["node", "-e", SW_JS, "--", str(RAIZ / "docs/sw.js")],
                       capture_output=True, text=True, encoding="utf-8")
    sw = json.loads(r.stdout) if r.returncode == 0 else {"caches": [], "datos": r.stderr, "pagina": ""}
    comprobar("borra su cache vieja y deja la de otros proyectos",
              "armeria-v1" not in sw["caches"] and "otro-proyecto-v3" in sw["caches"], str(sw))
    comprobar("sin red y sin datos guardados, meta.json falla en vez de devolver la pagina",
              sw["datos"] == "error", str(sw["datos"]))
    comprobar("sin red, la pagina si se abre con la guardada", sw["pagina"].endswith("index.html"))
else:
    print("  omitido  no hay Node en esta maquina")

print()
if fallos:
    print(f"{len(fallos)} prueba(s) fallida(s):")
    for f in fallos:
        print(f"  - {f}")
    sys.exit(1)
print("Todas las pruebas pasan.")
