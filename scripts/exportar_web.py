#!/usr/bin/env python3
"""Exporta lo que necesita web/buscar.html para pintar sin base de datos.

Corre en CI y publica en Pages junto a las páginas:
    web/bis.json      → listas BiS por spec (items ordenados, con stats y icono)
    web/precios.json  → mínimo listado por objeto (último escaneo)

Formato de bis.json:
    { "generado": "AAAA-MM-DD",
      "specs": [ { "slug": "feral-dps-druid", "clase": "druid", "spec": "Feral",
                   "activa": "…",   (afinidad: para el selector)
                   "items": { "<slot>": [ {"id":..,"nombre":"..","rarez":..,"fuente":"..",
                                           "fuente_href":"..","href_fuente":"..",
                                           "ilvl":..,"stats":{"primary_stats":{…}},
                                           "icon":.., "precio":N} ] } } ] }

El slot viene en el orden de TODOS (mismo orden que pinta la ficha). Fuente y
fuente_href se rellenan con config/fuentes.json (enlaces de Wowhead).
Iconos: everlookdb.com/i/<icon>.jpg, servidos en caliente por la página.

Uso:
    python exportar_web.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
SALIDA = RAIZ / "web"
CASA = "EU-B111-Alliance"
SEP = "\x1f"

TODOS = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands",
         "waist", "legs", "feet", "finger 1", "finger 2", "trinket 1", "trinket 2",
         "weapon", "off hand", "ranged"]

SLOT_ES = {"head": "Cabeza", "neck": "Cuello", "shoulder": "Hombros", "back": "Espalda",
           "chest": "Pecho", "wrist": "Muñeca", "hands": "Manos", "waist": "Cintura",
           "legs": "Piernas", "feet": "Pies", "finger 1": "Anillo 1",
           "finger 2": "Anillo 2", "trinket 1": "Abalorio 1", "trinket 2": "Abalorio 2",
           "weapon": "Arma principal", "off hand": "Mano izquierda", "ranged": "A distancia"}

COLOR_TXT = {"poor": "pobre", "common": "común", "uncommon": "poco común",
             "rare": "raro", "epic": "épico", "legendary": "legendario"}


def fuente_etiqueta(t: str | None, fu: str | None) -> str:
    """Etiqueta de la fuente (igual que la ficha): categoría si hay, si no el nombre."""
    t = t or ""
    fu = fu or ""
    if "Tarnished Undermine Real" in t:
        return "Moneda (Undermine)"
    m = {"Crafted": "Crafteable", "Quest": "Quest", "Quest (Alliance)": "Quest (Alianza)",
         "Quest (Horde)": "Quest (Horda)", "Reputation": "Reputación",
         "Vendor": "Vendedor"}
    if t in m:
        return m[t]
    if t:
        return t
    return fu or "?"


def main() -> None:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    # Último escaneo de la casa para el precio.
    fila = con.execute("SELECT item_id, MIN(low) AS low FROM precio WHERE house=? "
                       "AND ts=(SELECT MAX(ts) FROM precio WHERE house=?) "
                       "AND low IS NOT NULL GROUP BY item_id", (CASA, CASA)).fetchall()
    precios = {r["item_id"]: r["low"] for r in fila}

    # Enlaces de fuente.
    fuentes = {}
    f_json = RAIZ / "config" / "fuentes.json"
    if f_json.exists():
        fuentes = json.loads(f_json.read_text(encoding="utf-8"))

    # Icono por objeto (cache EverlookDB /i/<icon>.jpg nos vale en caliente, pero el
    # número se lee de data/raw/items_json o del item del juego si existe.
    icono = {}
    it_json = RAIZ / "data" / "raw" / "items.json"
    if it_json.exists():
        try:
            items = json.loads(it_json.read_text(encoding="utf-8")).get("data", [])
        except Exception:
            items = []
        for it in items:
            iid = it.get("id")
            if iid and (it.get("icon") or it.get("icon_id")):
                icono[iid] = it.get("icon") or it.get("icon_id")
    # Algunos iconos viven solo en el JSON por objeto; complementa con el cache local.
    for p in (RAIZ / "data" / "raw" / "items_json").glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            gc = d.get("game_client") or {}
            if gc.get("icon") and gc.get("id"):
                icono.setdefault(gc["id"], gc["icon"])
        except Exception:
            pass

    specs_raw = con.execute(
        "SELECT slug, clase, spec FROM bis_spec ORDER BY clase, slug").fetchall()

    specs = []
    for s in specs_raw:
        items = {}
        for slot in TODOS:
            filas = []
            for o in con.execute(
                "SELECT item_id, item_nombre, alternativa FROM bis "
                "WHERE slug=? AND tipo='pre-raid' AND slot=? ORDER BY orden",
                (s["slug"], slot)):
                b = con.execute(
                    "SELECT nombre, rareza, ilvl, bind, tipo, conjunto, stats, "
                    "fuente_tipo, fuente FROM bis_item WHERE slug=? AND item_id=?",
                    (s["slug"], o["item_id"])).fetchone()
                if not b:
                    continue
                ft = b["fuente_tipo"]; fu = b["fuente"]
                link = fuentes.get(f"{ft or ''}{SEP}{fu or ''}") or {}
                e = {
                    "id": o["item_id"],
                    "nombre": b["nombre"] or o["item_nombre"],
                    "rarez": (b["rareza"] or "common").lower(),
                    "ilvl": b["ilvl"] or 0,
                    "bind": b["bind"] or "",
                    "tipo": b["tipo"] or "",
                    "conjunto": b["conjunto"] or "",
                    "stats": json.loads(b["stats"]) if b["stats"] else {},
                    "fuente": fuente_etiqueta(ft, fu),
                    "fuente_id": (ft or ""),
                    "fuente_href": link.get("href") or "",
                    "icon": icono.get(o["item_id"], 0),
                    "precio": precios.get(o["item_id"]),
                    "alt": bool(o["alternativa"]),
                }
                filas.append(e)
            if filas:
                items[slot] = filas
        specs.append({"slug": s["slug"], "clase": s["clase"], "spec": s["spec"],
                      "items": items})

    SALIDA.mkdir(parents=True, exist_ok=True)
    bis_doc = {
        "generado": time.strftime("%Y-%m-%d"),
        "slots": TODOS,
        "slot_es": SLOT_ES,
        "rareza_es": COLOR_TXT,
        "specs": specs,
    }
    precios_doc = {"generado": time.strftime("%Y-%m-%d"), "precios": precios}

    (SALIDA / "bis.json").write_text(json.dumps(bis_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (SALIDA / "precios.json").write_text(json.dumps(precios_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    nspec = len(specs)
    nitem = sum(len(v) for s_ in specs for v in s_["items"].values())
    print(f"web/bis.json: {nspec} specs, {nitem} items | web/precios.json: {len(precios)} objetos")


if __name__ == "__main__":
    main()