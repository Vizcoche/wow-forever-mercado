#!/usr/bin/env python3
"""BiS de las 30 specs de WoW Forever (wowtbc.gg) a SQLite.

La web es Gatsby: los datos reales estan en page-data.json, no en el HTML.
Se cachea cada spec en data/raw/bis/<slug>.json para no repetir descargas.

Uso:
    python bis.py            # descarga lo que falte y carga
    python bis.py --forzar   # vuelve a descargar todo
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
RAW = RAIZ / "data" / "raw" / "bis"
UA = "Mozilla/5.0 (WoWForeverMercado/0.1; uso personal)"

SPECS = {
    "druid": ["balance-druid", "feral-tank-druid", "feral-dps-druid", "restoration-druid"],
    "hunter": ["beast-mastery-hunter", "marksmanship-hunter", "survival-hunter", "survival-melee-hunter"],
    "mage": ["arcane-mage", "fire-mage", "frost-mage"],
    "paladin": ["holy-paladin", "protection-paladin", "retribution-paladin", "shockadin-paladin"],
    "priest": ["discipline-priest", "holy-priest", "shadow-priest"],
    "rogue": ["assassination-rogue", "combat-rogue", "subtlety-rogue"],
    "shaman": ["elemental-shaman", "enhancement-shaman", "restoration-shaman"],
    "warlock": ["affliction-warlock", "demonology-warlock", "destruction-warlock"],
    "warrior": ["arms-warrior", "fury-warrior", "protection-warrior"],
}

ESQUEMA = """
DROP TABLE IF EXISTS bis_spec;
DROP TABLE IF EXISTS bis;
DROP TABLE IF EXISTS bis_cap;
DROP TABLE IF EXISTS bis_encant;
DROP TABLE IF EXISTS bis_item;
DROP TABLE IF EXISTS encant_data;

CREATE TABLE bis_spec (
    slug     TEXT PRIMARY KEY,
    clase    TEXT,
    spec     TEXT,
    actualizado TEXT
);
CREATE TABLE bis (
    slug     TEXT, tipo TEXT, slot TEXT, orden INTEGER,
    item_id  INTEGER, item_nombre TEXT, alternativa INTEGER,
    PRIMARY KEY (slug, tipo, slot, item_id)
);
CREATE TABLE bis_cap (
    slug  TEXT, nivel INTEGER, slot TEXT, orden INTEGER, item_id INTEGER,
    PRIMARY KEY (slug, nivel, slot, item_id)
);
CREATE TABLE bis_encant (
    slug TEXT, tipo TEXT, slot TEXT, enc_id INTEGER, enc_nombre TEXT,
    PRIMARY KEY (slug, tipo, slot)
);
CREATE TABLE bis_item (
    slug TEXT, item_id INTEGER, nombre TEXT, rareza TEXT, ilvl INTEGER,
    bind TEXT, slot TEXT, tipo TEXT, conjunto TEXT,
    fuente_tipo TEXT, fuente TEXT, descubierto INTEGER, stats TEXT,
    PRIMARY KEY (slug, item_id)
);
CREATE TABLE encant_data (
    enc_id INTEGER PRIMARY KEY, nombre TEXT, slots TEXT, fuente TEXT,
    fuente_tipo TEXT, reactivos TEXT
);
"""


def bajar(slug: str, forzar: bool) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    ruta = RAW / f"{slug}.json"
    if not ruta.exists() or forzar:
        url = f"https://wowtbc.gg/page-data/warcraftforever/bis-list/{slug}/page-data.json"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=90) as r:
            ruta.write_bytes(r.read())
        time.sleep(0.3)
    return json.loads(ruta.read_text(encoding="utf-8"))["result"]["pageContext"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.executescript(ESQUEMA)

    total = {"specs": 0, "bis": 0, "caps": 0, "items": 0, "enc": 0}
    for clase, lista in SPECS.items():
        for slug in lista:
            pc = bajar(slug, args.forzar)
            bl = pc["bisList"]
            con.execute("INSERT OR REPLACE INTO bis_spec VALUES (?,?,?,?)",
                        (slug, clase, pc.get("spec") or slug, time.strftime("%Y-%m-%d")))

            for tipo, clave in (("pre-raid", "pre-raid"), ("realistic", "pre-raid-realistic")):
                for slot, items in (bl.get(clave, {}).get("gear") or {}).items():
                    for orden, it in enumerate(items):
                        con.execute("INSERT OR REPLACE INTO bis VALUES (?,?,?,?,?,?,?)",
                                    (slug, tipo, slot, orden, it.get("id"), it.get("name"),
                                     1 if it.get("alternative") else 0))
                        total["bis"] += 1

            for slot, e in (bl.get("pre-raid", {}).get("enchants") or {}).items():
                con.execute("INSERT OR REPLACE INTO bis_encant VALUES (?,?,?,?,?)",
                            (slug, "pre-raid", slot, e.get("id"), e.get("name")))
                total["enc"] += 1

            for nivel, slots in (bl.get("caps") or {}).items():
                for slot, ids in slots.items():
                    for orden, iid in enumerate(ids or []):
                        con.execute("INSERT OR REPLACE INTO bis_cap VALUES (?,?,?,?,?)",
                                    (slug, int(nivel), slot, orden, iid))
                        total["caps"] += 1

            for g in pc.get("gearData") or []:
                stats = {k: g[k] for k in ("primary_stats", "secondary_stats", "special_stats",
                                           "other_stats") if g.get(k)}
                con.execute("INSERT OR REPLACE INTO bis_item VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (slug, g.get("id"), g.get("name"), g.get("rarity"), g.get("ilvl"),
                             g.get("bind"), g.get("slot"), g.get("type"), g.get("set"),
                             g.get("source_type"), g.get("source"),
                             1 if g.get("discovered") else 0,
                             json.dumps(stats, ensure_ascii=False)))
                total["items"] += 1

            for e in pc.get("enchantsData") or []:
                con.execute("INSERT OR REPLACE INTO encant_data VALUES (?,?,?,?,?,?)",
                            (e.get("id"), e.get("name"), json.dumps(e.get("slots"), ensure_ascii=False),
                             e.get("source"), e.get("source_type"),
                             ", ".join(f"{r['name']} x{r['count']}" for r in (e.get("reagents") or []))))
            total["specs"] += 1
            print(f"  {slug:<26} gear {len(bl.get('pre-raid',{}).get('gear') or {})} slots")

    con.commit()
    print(f"\nspecs: {total['specs']} | bis: {total['bis']} | caps: {total['caps']} | items: {total['items']} | encants: {total['enc']}")
    for t in ("bis_spec", "bis", "bis_cap", "bis_encant", "bis_item", "encant_data"):
        print(f"  {t:<12} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>7} filas")


if __name__ == "__main__":
    main()
