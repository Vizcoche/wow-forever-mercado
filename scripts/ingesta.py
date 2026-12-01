#!/usr/bin/env python3
"""Ingesta de los datos del cliente (EverlookDB /downloads) a SQLite.

Carga objetos, recetas de profesion y encantamientos. Los ficheros crudos se
guardan en data/raw/ para poder reingerir sin volver a descargar.

Uso:
    python ingesta.py            # descarga si falta y carga
    python ingesta.py --local    # usa solo lo que ya hay en data/raw
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
RAW = RAIZ / "data" / "raw"
BASE = "https://everlookdb.com/downloads"
UA = "WoWForeverMercado/0.1 (uso personal)"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS objeto (
    item_id     INTEGER PRIMARY KEY,
    nombre      TEXT,
    calidad     TEXT,
    categoria   TEXT,
    tipo        TEXT,
    slot        TEXT,
    ilvl        INTEGER,
    nivel_req   INTEGER,
    binds       TEXT,
    compra      INTEGER,
    venta       INTEGER,
    apilable    INTEGER,
    icono       INTEGER,
    fuente      TEXT,
    fuente_nombres TEXT,
    instancia   TEXT,
    jefe        TEXT,
    droprate    REAL,
    quest       INTEGER,
    profesion   TEXT,
    conjunto    TEXT,
    usado_en    TEXT,
    efecto      TEXT
);
CREATE INDEX IF NOT EXISTS idx_objeto_nombre ON objeto (nombre);
CREATE INDEX IF NOT EXISTS idx_objeto_prof ON objeto (profesion);

CREATE TABLE IF NOT EXISTS receta (
    spell_id    INTEGER PRIMARY KEY,
    nombre      TEXT,
    profesion   TEXT,
    rango       TEXT,
    nivel       INTEGER,
    crea        INTEGER,
    cantidad    INTEGER,
    reactivos_ids TEXT,
    reactivos   TEXT,
    origen      TEXT,
    coste_entreno INTEGER,
    amarillo    INTEGER,
    verde       INTEGER,
    gris        INTEGER,
    herramientas TEXT,
    descripcion TEXT,
    cd_ms       INTEGER
);
CREATE TABLE IF NOT EXISTS creador (
    item_id  INTEGER NOT NULL,
    spell_id INTEGER NOT NULL,
    cd_ms    INTEGER,
    profesion TEXT,
    cantidad INTEGER,
    reactivos_ids TEXT,
    PRIMARY KEY (item_id, spell_id)
);
CREATE INDEX IF NOT EXISTS idx_receta_crea ON receta (crea);
CREATE INDEX IF NOT EXISTS idx_receta_prof ON receta (profesion, nivel);

CREATE TABLE IF NOT EXISTS encantamiento (
    spell_id    INTEGER PRIMARY KEY,
    nombre      TEXT,
    profesion   TEXT,
    slots       TEXT,
    reactivos_ids TEXT,
    reactivos   TEXT,
    origen      TEXT,
    nivel_skill INTEGER,
    objeto      TEXT,
    efecto      TEXT
);

CREATE VIEW IF NOT EXISTS precio_ultimo AS
SELECT p.* FROM precio p
WHERE p.ts = (SELECT MAX(ts) FROM precio q WHERE q.house = p.house);
"""


def descargar(nombre: str) -> Path:
    destino = RAW / f"{nombre}.json"
    if destino.exists() and destino.stat().st_size > 1000:
        return destino
    RAW.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"{BASE}/{nombre}.json", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r:
        destino.write_bytes(r.read())
    return destino


def cargar(nombre: str, local: bool) -> list[dict]:
    ruta = RAW / f"{nombre}.json"
    if not local or not ruta.exists():
        descargar(nombre)
    return json.loads(ruta.read_text(encoding="utf-8"))["data"]


def _txt(v) -> str:
    """Normaliza a texto lo que en el JSON viene como str, lista, dict o numero."""
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(_txt(x) for x in v)
    if isinstance(v, dict):
        return ", ".join(f"{k}: {_txt(x)}" for k, x in v.items())
    return str(v)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="no descargar, usar data/raw")
    args = ap.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    # objeto/receta/encantamiento se regeneran enteros desde los JSON del cliente:
    # se recrean para que un cambio de columnas no deje el esquema viejo a medias.
    con.executescript("DROP TABLE IF EXISTS objeto; DROP TABLE IF EXISTS receta;"
                      " DROP TABLE IF EXISTS encantamiento; DROP TABLE IF EXISTS creador;")
    con.executescript(ESQUEMA)

    items = cargar("items", args.local)
    con.executemany(
        """INSERT INTO objeto (item_id,nombre,calidad,categoria,tipo,slot,ilvl,nivel_req,binds,
             compra,venta,apilable,icono,fuente,fuente_nombres,instancia,jefe,droprate,quest,
             profesion,conjunto,usado_en,efecto)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(item_id) DO UPDATE SET
             nombre=excluded.nombre, calidad=excluded.calidad, categoria=excluded.categoria,
             tipo=excluded.tipo, slot=excluded.slot, ilvl=excluded.ilvl,
             nivel_req=excluded.nivel_req, binds=excluded.binds, compra=excluded.compra,
             venta=excluded.venta, apilable=excluded.apilable, icono=excluded.icono,
             fuente=excluded.fuente, fuente_nombres=excluded.fuente_nombres,
             instancia=excluded.instancia, jefe=excluded.jefe, droprate=excluded.droprate,
             quest=excluded.quest, profesion=excluded.profesion, conjunto=excluded.conjunto,
             usado_en=excluded.usado_en, efecto=excluded.efecto""",
        [(
            it.get("id"), it.get("name"), it.get("quality"), it.get("category"), it.get("type"),
            it.get("slot"), it.get("ilvl"), it.get("reqlevel"), it.get("binds"),
            it.get("buy"), it.get("sell"), it.get("stack"), it.get("icon"),
            it.get("source"), _txt(it.get("source_names")), it.get("instance"), it.get("boss"),
            it.get("droprate"), it.get("reward_quest") or it.get("startquest"),
            it.get("profession"), it.get("set"),
            _txt(it.get("used_in"))[:400], _txt(it.get("effect") or it.get("description"))[:400],
        ) for it in items],
    )

    spells = cargar("spells", args.local)
    recetas = [s for s in spells if s.get("skilltype") == "profession" and s.get("creates")]
    con.executemany(
        """INSERT INTO receta (spell_id,nombre,profesion,rango,nivel,crea,cantidad,
             reactivos_ids,reactivos,origen,coste_entreno,amarillo,verde,gris,herramientas,
             descripcion,cd_ms)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(spell_id) DO UPDATE SET
             nombre=excluded.nombre, profesion=excluded.profesion, rango=excluded.rango,
             nivel=excluded.nivel, crea=excluded.crea, cantidad=excluded.cantidad,
             reactivos_ids=excluded.reactivos_ids, reactivos=excluded.reactivos,
             origen=excluded.origen, coste_entreno=excluded.coste_entreno,
             amarillo=excluded.amarillo, verde=excluded.verde, gris=excluded.gris,
             herramientas=excluded.herramientas, descripcion=excluded.descripcion,
             cd_ms=excluded.cd_ms""",
        [(
            s.get("id"), s.get("name"), s.get("skill"), s.get("rank"), s.get("skillrank"),
            s.get("creates"), s.get("yield") or 1, s.get("reagent_ids"), s.get("reagents"),
            s.get("source"), s.get("train_cost"), s.get("yellow"), s.get("green"), s.get("gray"),
            s.get("tools"), (s.get("description") or "")[:300], s.get("cooldown_ms") or 0,
        ) for s in recetas],
    )

    ench = cargar("enchants", args.local)
    con.executemany(
        """INSERT INTO encantamiento (spell_id,nombre,profesion,slots,reactivos_ids,reactivos,
             origen,nivel_skill,objeto,efecto)
           VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(spell_id) DO UPDATE SET
             nombre=excluded.nombre, profesion=excluded.profesion, slots=excluded.slots,
             reactivos_ids=excluded.reactivos_ids, reactivos=excluded.reactivos,
             origen=excluded.origen, nivel_skill=excluded.nivel_skill,
             objeto=excluded.objeto, efecto=excluded.efecto""",
        [(
            e.get("spell_id") or e.get("id"), e.get("name"), e.get("profession"),
            json.dumps(e.get("slot"), ensure_ascii=False), e.get("reagent_ids"), e.get("reagents"),
            e.get("source"), e.get("skillrank"), e.get("item"), (e.get("effect") or "")[:300],
        ) for e in ench],
    )
    # Quién crea cada objeto, con su cooldown: cubre recetas de profesión y también
    # hechizos de objeto (el Salero que refina sal tiene 71 h de espera).
    creadores = [(s.get("creates"), s.get("id"), s.get("cooldown_ms") or 0, s.get("skill"),
                  s.get("yield") or 1, s.get("reagent_ids") or "")
                 for s in spells if s.get("creates")]
    con.executemany("INSERT OR REPLACE INTO creador"
                    " (item_id, spell_id, cd_ms, profesion, cantidad, reactivos_ids)"
                    " VALUES (?,?,?,?,?,?)", creadores)
    con.commit()

    print(f"objetos: {len(items)}")
    print(f"recetas con producto: {len(recetas)}")
    print(f"encantamientos: {len(ench)}")
    print(f"hechizos que crean algo: {len(creadores)}")
    for q, t in [
        ("SELECT COUNT(*) FROM objeto", "objeto"),
        ("SELECT COUNT(*) FROM receta", "receta"),
        ("SELECT COUNT(*) FROM encantamiento", "encantamiento"),
        ("SELECT COUNT(*) FROM creador WHERE cd_ms > 0", "creador con cooldown"),
    ]:
        print(f"  {t}: {con.execute(q).fetchone()[0]}")


if __name__ == "__main__":
    main()
