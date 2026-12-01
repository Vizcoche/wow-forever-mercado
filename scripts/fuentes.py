#!/usr/bin/env python3
"""Resuelve la fuente de cada opción BiS a un enlace preciso de Wowhead.

bis_item guarda solo el NOMBRE de la fuente (p. ej. fuente_tipo='Blackrock
Spire: Upper', fuente='General Drakkisath'), no su ID. Este script consulta la
búsqueda de EverlookDB (los IDs coinciden con los de Wowhead) y guarda el
enlace en config/fuentes.json (versionado):

    clave  "fuente_tipo\\x1ffuente"
    valor  null                                  → sin enlace (crafteo, reputación, moneda…)
           {"href": "…", "tipo": "quest|npc|busqueda"}

Como el fichero se versiona, CI encuentra las claves ya resueltas y no vuelve
a pedir nada. --forzar re-resuelve todo. Fallback: si no hay coincidencia
exacta deja un enlace a la búsqueda de Wowhead con el texto que corresponda.

Uso:
    python fuentes.py            # resuelve lo que falte
    python fuentes.py --forzar   # re-resuelve todas
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
SALIDA = RAIZ / "config" / "fuentes.json"
UA = "Mozilla/5.0 (WoWForeverMercado/0.1; uso personal)"
WOWHEAD = "https://www.wowhead.com/classic"
SEP = "\x1f"

# Familias de quests: se enlazan a la página de la quest.
QUEST = {"Quest", "Quest (Alliance)", "Quest (Horde)"}
# Categorías que NO son una quest ni una ubicación con un jefe: quedan sin enlace.
META = {"Crafted", "None", "Reputation", "Honor Vendor", "Vendor", "Fishing",
        "Dungeons", "Relationship", "Comprehend Scroll",
        "World Boss (Alliance)", "World Boss (Horde)"}
CURRENCIA = "Tarnished Undermine Real"
# fuente genérica sin un jefe concreto → se enlaza la instancia/zona.
GENERICO = {"Trash drop", "Multiple Bosses", "World drop", "None", "", None}


def buscar(termino: str, kind: str) -> list[dict]:
    url = (f"https://everlookdb.com/api/v1/search?q={urllib.parse.quote(termino)}"
           f"&kind={kind}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            datos = json.loads(r.read().decode())
    except Exception:
        return []
    return datos.get("results") or datos.get("exact_matches") or []


def busqueda_wowhead(texto: str) -> str:
    return f"{WOWHEAD}/search?q={urllib.parse.quote(texto)}"


def resolver(fuente_tipo, fuente) -> dict | None:
    """Devuelve {"href","tipo"} o None (sin enlace)."""
    ft = (fuente_tipo or "").strip()
    fu = (fuente or "").strip()
    if ft in QUEST:
        nombre = fu or ft
        for r in buscar(nombre, "quest"):
            if (r.get("kind"), (r.get("name") or "").strip().lower()) == ("quest", nombre.lower()):
                return {"href": f"{WOWHEAD}/quest/{r['id']}", "tipo": "quest"}
        return {"href": busqueda_wowhead(nombre), "tipo": "busqueda"}
    if not ft or ft in META or CURRENCIA in ft:
        return None
    # Es una ubicación (instancia/zona) con un jefe nombrado → página del jefe.
    if fu not in GENERICO:
        for r in buscar(fu, "npc"):
            if (r.get("kind"), (r.get("name") or "").strip().lower()) == ("npc", fu.lower()):
                return {"href": f"{WOWHEAD}/npc/{r['id']}", "tipo": "npc"}
        return {"href": busqueda_wowhead(fu), "tipo": "busqueda"}
    # Sin jefe concreto (Trash drop…) → enlace a la búsqueda de la instancia/zona.
    return {"href": busqueda_wowhead(ft), "tipo": "busqueda"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true")
    args = ap.parse_args()

    cache = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}

    con = sqlite3.connect(DB)
    pares = con.execute(
        "SELECT DISTINCT fuente_tipo, fuente FROM bis_item").fetchall()

    nuevos = pendientes = 0
    for ft, fu in pares:
        clave = f"{ft or ''}{SEP}{fu or ''}"
        if clave in cache and not args.forzar:
            continue
        pendientes += 1
        cache[clave] = resolver(ft, fu)
        nuevos += 1
        time.sleep(0.15)

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")

    n = sum(1 for v in cache.values() if v and v.get("tipo") in ("quest", "npc"))
    print(f"pares en la BD: {len(pares)} | resueltos ahora: {pendientes} | "
          f"cache total: {len(cache)} | enlazados (quest/npc): {n}")


if __name__ == "__main__":
    main()