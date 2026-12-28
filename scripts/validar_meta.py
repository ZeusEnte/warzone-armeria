"""Comprueba que docs/data/meta.json tiene sentido antes de publicarlo.

El scraper ya se protege del caso extremo (cero armas), pero si wzstats rediseña
la web el parser puede devolver basura *no vacia*: nombres sueltos, tiers
imposibles, armas sin accesorios. Eso se commitea y se publica sin que nadie se
entere hasta que el usuario abre la web y no entiende nada.

Uso:

    python scripts/validar_meta.py                 # valida docs/data/meta.json
    python scripts/validar_meta.py otro.json       # valida el archivo que le digas
    python scripts/validar_meta.py --avisos-fallan # los avisos tambien tumban la validacion

Sale con 0 si todo bien, 1 si hay algun error de estructura.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
POR_DEFECTO = ROOT / "docs" / "data" / "meta.json"

# Minimos por debajo de los cuales algo se ha roto seguro. Son holgados a
# proposito: no queremos que un dia flojo de wzstats tumbe la publicacion.
MODOS_MINIMOS = 3
ARMAS_MINIMAS_POR_MODO = 3
BUILDS_MINIMAS = 20
TIERS_VALIDOS = {"S", "A", "B", "C", "D", "E", "F"}
IMAGENES = "https://img.wzstats.gg/"
ROLES_VALIDOS = {"largo", "corto", "sniper", "otro"}
CLAVES_RAIZ = {"generated_at", "season", "base_game", "source", "changes", "modes", "perks", "builds"}

# Las tier lists de ventajas empiezan en META, no en S.
PERK_TIERS_VALIDOS = {"META", "A", "B", "C", "D"}
PERK_KINDS_VALIDOS = {"perk", "lethal", "tactical", "wildcard", "field_upgrade", "scorestreak"}
PERKS_MINIMAS_POR_MODO = 3


def fallos_de_forma(datos) -> list:
    """Lo que la web da por hecho al pintar: sin ello se queda a medias."""
    if not isinstance(datos, dict):
        return ["el fichero no es un objeto JSON"]
    malos: list = []

    def mirar(quien: str, cosa, campos: dict) -> bool:
        if not isinstance(cosa, dict):
            malos.append(f"{quien}: no es un objeto")
            return False
        for campo, tipo in campos.items():
            if not isinstance(cosa.get(campo), tipo):
                malos.append(f"{quien}: '{campo}' falta o no es del tipo que toca")
                return False
        return True

    raiz = {"modes": dict, "perks": dict, "builds": dict, "changes": list, "season": str}
    if "warnings" in datos:
        raiz["warnings"] = list
    if not mirar("raiz", datos, raiz):
        return malos
    if not datos["season"].strip():
        malos.append("'season' esta vacia")
    for a in datos.get("warnings", []):
        if not isinstance(a, str):
            malos.append(f"un aviso no es texto: {a!r}")
    for c in datos["changes"]:
        mirar("un cambio", c, {"mode": str, "weapon": str, "kind": str})
    for mid, modo in datos["modes"].items():
        if mirar(f"modo {mid}", modo, {"label": str, "url": str, "context": str, "weapons": list}):
            for w in modo["weapons"]:
                quien = f"modo {mid}, arma {w.get('name', '?')!r}" if isinstance(w, dict) else f"modo {mid}, un arma"
                if mirar(quien, w, {"name": str, "slug": str, "tier": str, "weapon_type": str,
                                    "positions": list, "tags": list}):
                    for p in w["positions"]:
                        mirar(f"{quien}, un puesto", p, {"range": str})
                    if not all(isinstance(t, str) for t in w["tags"]):
                        malos.append(f"{quien}: una etiqueta no es texto")
    for mid, lista in datos["perks"].items():
        if mirar(f"ventajas de {mid}", lista, {"items": list}):
            for it in lista["items"]:
                mirar(f"ventajas de {mid}, una", it, {"name": str, "slot": str, "tier": str, "kind": str})
    for slug, entrada in datos["builds"].items():
        if mirar(f"build {slug}", entrada, {"builds": list, "max_level": int}):
            for b in entrada["builds"]:
                if mirar(f"build {slug}", b, {"context": str, "label": str, "attachments": list}):
                    for a in b["attachments"]:
                        mirar(f"build {slug}, un accesorio", a, {"slot": str, "name": str, "unlock": str})
    return malos


def validar(datos: dict) -> tuple[list, list]:
    """Devuelve (errores, observaciones). Errores = no publicar."""
    errores: list = []
    notas: list = []

    faltan = CLAVES_RAIZ - set(datos) if isinstance(datos, dict) else set()
    if faltan:
        errores.append(f"faltan claves en la raiz: {', '.join(sorted(faltan))}")
        return errores, notas
    # Con la forma rota no se sigue: lo de abajo reventaria sin decir que falla.
    errores += fallos_de_forma(datos)
    if errores:
        return errores, notas

    if not str(datos.get("base_game") or "").strip():
        errores.append("'base_game' esta vacio")

    try:
        generado = datetime.fromisoformat(datos["generated_at"])
        if generado.tzinfo is None:
            generado = generado.replace(tzinfo=timezone.utc)
        horas = (datetime.now(timezone.utc) - generado).total_seconds() / 3600
        if horas < -1:
            errores.append(f"generated_at esta en el futuro ({datos['generated_at']})")
        elif horas > 48:
            notas.append(f"los datos tienen {horas / 24:.1f} dias")
    except Exception:
        errores.append(f"generated_at no es una fecha valida: {datos['generated_at']!r}")

    modos = datos.get("modes") or {}
    if len(modos) < MODOS_MINIMOS:
        errores.append(f"solo hay {len(modos)} modos, se esperaban al menos {MODOS_MINIMOS}")

    contextos = set()
    for mid, modo in modos.items():
        for campo in ("label", "url", "context", "weapons"):
            if campo not in modo:
                errores.append(f"modo {mid}: le falta '{campo}'")
        contextos.add(modo.get("context", ""))

        armas = modo.get("weapons") or []
        if len(armas) < ARMAS_MINIMAS_POR_MODO:
            errores.append(f"modo {mid}: solo {len(armas)} armas")
        if modo.get("stale"):
            notas.append(f"modo {mid}: dato conservado del {str(modo.get('stale_since'))[:10]}")

        for w in armas:
            quien = f"modo {mid}, arma {w.get('name', '?')!r}"
            if not w.get("name"):
                errores.append(f"{quien}: sin nombre")
            if not w.get("slug"):
                notas.append(f"{quien}: sin enlace a su ficha, saldra sin accesorios")
            if w.get("tier") not in TIERS_VALIDOS:
                errores.append(f"{quien}: tier invalido {w.get('tier')!r}")
            # "desde" es opcional (no se inventa cuando no hay historia), pero si
            # esta tiene que ser una fecha creible: una en el futuro haria que la
            # web dijese tonterias del tipo "entra hoy" para siempre.
            desde = w.get("desde")
            if desde is not None:
                try:
                    dia = datetime.strptime(str(desde), "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    if dia.date() > datetime.now(timezone.utc).date():
                        errores.append(f"{quien}: 'desde' esta en el futuro ({desde})")
                except ValueError:
                    errores.append(f"{quien}: 'desde' no es una fecha AAAA-MM-DD ({desde!r})")
            for p in w.get("positions") or []:
                if p.get("role") not in ROLES_VALIDOS:
                    errores.append(f"{quien}: papel invalido {p.get('role')!r}")
                puesto = p.get("rank")
                if not isinstance(puesto, int) or isinstance(puesto, bool):
                    errores.append(f"{quien}: puesto no numerico {puesto!r}")
                elif puesto < 1:
                    errores.append(f"{quien}: puesto imposible {puesto}")
            if w.get("image") and not str(w["image"]).startswith(IMAGENES):
                errores.append(f"{quien}: imagen de otro servidor {w['image']!r}")

        # Si ningun arma del modo tiene papel util, la web no puede recomendar
        # nada: se quedarian las tres tarjetas de equipamiento vacias.
        papeles = {p.get("role") for w in armas for p in (w.get("positions") or [])}
        if not papeles & {"largo", "corto", "sniper"}:
            errores.append(f"modo {mid}: ningun arma tiene papel (largo/corto/sniper)")

    # Ventajas. Una lista por modo. Que FALTEN es una nota, no un error: si
    # wzstats tumba esas paginas, la web debe publicarse igual con las armas,
    # que es lo principal. Lo que si es error es que lleguen con basura dentro.
    perks = datos.get("perks") or {}
    for mid in modos:
        if mid not in perks:
            notas.append(f"modo {mid}: sin ventajas")
    for mid, lista in perks.items():
        quien = f"ventajas de {mid}"
        if mid not in modos:
            notas.append(f"{quien}: no corresponde a ningun modo")
        if lista.get("stale"):
            notas.append(f"{quien}: dato conservado del {str(lista.get('stale_since'))[:10]}")
        items = lista.get("items") or []
        if len(items) < PERKS_MINIMAS_POR_MODO:
            notas.append(f"{quien}: solo {len(items)}")
        for it in items:
            if not it.get("name"):
                errores.append(f"{quien}: una ventaja sin nombre")
            if it.get("tier") not in PERK_TIERS_VALIDOS:
                errores.append(f"{quien}, {it.get('name', '?')!r}: tier invalido {it.get('tier')!r}")
            if not it.get("slot"):
                errores.append(f"{quien}, {it.get('name', '?')!r}: sin ranura")
            if it.get("kind") not in PERK_KINDS_VALIDOS:
                errores.append(f"{quien}, {it.get('name', '?')!r}: tipo invalido {it.get('kind')!r}")

    builds = datos.get("builds") or {}
    if len(builds) < BUILDS_MINIMAS:
        errores.append(f"solo {len(builds)} armas con accesorios, se esperaban {BUILDS_MINIMAS}+")

    conocidas = {w.get("slug") for m in modos.values() for w in m.get("weapons") or []}
    sueltas = sorted(set(builds) - conocidas)
    if sueltas:
        notas.append(f"accesorios de armas que no estan en ningun modo: {', '.join(sueltas)}")

    # Lo que se arrastra de otro dia no da error ni aviso: aqui queda escrito.
    if datos.get("season_stale_since"):
        notas.append(f"temporada conservada del {str(datos['season_stale_since'])[:10]}")
    viejas = sorted(str(b["stale_since"])[:10] for b in builds.values() if b.get("stale_since"))
    if viejas:
        notas.append(f"{len(viejas)} armas con accesorios conservados, el mas viejo del {viejas[0]}")

    # La web ensena los de otro modo y dice de cual son. No avisa: wzstats retira modos
    # al cambiar de temporada (Resurgence Ranked, desde el 09-11-2026).
    for mid, modo in modos.items():
        trae = [{b.get("context") for b in builds[w["slug"]].get("builds") or []}
                for w in modo["weapons"] if w.get("slug") in builds]
        if trae and not any(modo["context"] in t for t in trae):
            notas.append(f"modo {mid}: ninguna de sus {len(trae)} armas con accesorios los trae de ese modo")

    huerfanos = set()
    for slug, entrada in builds.items():
        lista = entrada.get("builds") or []
        if not lista:
            errores.append(f"build {slug}: sin ninguna configuracion")
        for b in lista:
            if not b.get("attachments"):
                errores.append(f"build {slug} ({b.get('label')}): sin accesorios")
            ctx = b.get("context")
            if not ctx:
                errores.append(f"build {slug} ({b.get('label')}): no dice de que modo es")
            elif ctx not in contextos:
                huerfanos.add(ctx)
    if huerfanos:
        # No es un error: wzstats publica builds de modos que no seguimos y el
        # scraper solo las guarda cuando no hay ninguna de las nuestras.
        notas.append(f"builds de contextos que no seguimos: {', '.join(sorted(huerfanos))}")

    for a in datos.get("warnings") or []:
        notas.append(f"aviso del scraper: {a}")

    return errores, notas


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Valida la estructura del meta.json generado.")
    p.add_argument("archivo", nargs="?", type=pathlib.Path, default=POR_DEFECTO)
    p.add_argument("--avisos-fallan", action="store_true",
                   help="salir con error tambien si hay observaciones (util en CI)")
    args = p.parse_args(argv)

    if not args.archivo.exists():
        print(f"ERROR: no existe {args.archivo}", file=sys.stderr)
        return 1
    try:
        datos = json.loads(args.archivo.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: {args.archivo} no es JSON valido: {exc}", file=sys.stderr)
        return 1

    errores, notas = validar(datos)

    for n in notas:
        print(f"nota: {n}")
    for e in errores:
        print(f"ERROR: {e}", file=sys.stderr)

    if errores:
        print(f"\n{len(errores)} problema(s): NO publicar este meta.json.", file=sys.stderr)
        return 1
    modos = len(datos.get("modes") or {})
    armas = sum(len(m.get("weapons") or []) for m in (datos.get("modes") or {}).values())
    ventajas = sum(len(p.get("items") or []) for p in (datos.get("perks") or {}).values())
    print(f"OK: {modos} modos, {armas} armas, {len(datos.get('builds') or {})} armas con accesorios, "
          f"{ventajas} ventajas.")
    return 1 if (notas and args.avisos_fallan) else 0


if __name__ == "__main__":
    raise SystemExit(main())
