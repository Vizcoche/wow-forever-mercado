#!/usr/bin/env python3
"""Colector de la casa de subastas de WoW Forever (fuente: EverlookDB).

Solo stdlib. Escribe de forma idempotente en SQLite:
  - precio:  una fila por casa + objeto + variante + instante de escaneo
  - dia:     los minimos diarios que ya trae el compact (30 dias por objeto)
  - objeto:  id -> nombre (los nombres del cliente, en ingles)
  - casa:    etag y estado de la ultima descarga (permite 304)
  - meta:    clave/valor (version, ultima ejecucion)

Uso:
    python colector.py --casa EU-B111-Alliance
    python colector.py --casa EU-B111-Alliance --forzar
    python colector.py --listar-casas
"""
from __future__ import annotations

import argparse
import gzip
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
BASE = "https://everlookdb.com/api/v1/auctions"
UA = "WoWForeverMercado/0.1 (uso personal; +https://everlookdb.com)"
ESQUEMA = """
CREATE TABLE IF NOT EXISTS objeto (
    item_id INTEGER PRIMARY KEY,
    nombre  TEXT
);
CREATE TABLE IF NOT EXISTS precio (
    house    TEXT    NOT NULL,
    item_id  INTEGER NOT NULL,
    suffix   INTEGER NOT NULL,
    ts       INTEGER NOT NULL,
    low      INTEGER,
    p10      INTEGER,
    median   INTEGER,
    qty      INTEGER,
    auctions INTEGER,
    bid_only INTEGER,
    with_bids INTEGER,
    min_bid  INTEGER,
    PRIMARY KEY (house, item_id, suffix, ts)
);
CREATE INDEX IF NOT EXISTS idx_precio_item ON precio (house, item_id, ts);
CREATE TABLE IF NOT EXISTS dia (
    house   TEXT    NOT NULL,
    item_id INTEGER NOT NULL,
    day     INTEGER NOT NULL,
    low     INTEGER,
    PRIMARY KEY (house, item_id, day)
);
CREATE TABLE IF NOT EXISTS casa (
    key      TEXT PRIMARY KEY,
    region   TEXT,
    side     TEXT,
    realm    TEXT,
    etag     TEXT,
    snapshot INTEGER,
    filas    INTEGER,
    revisado INTEGER
);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""


def abrir() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(ESQUEMA)
    con.execute("PRAGMA journal_mode=WAL")
    return con


def descargar(casa: str, etag: str | None, forzar: bool) -> tuple[bytes | None, str | None]:
    """Devuelve (cuerpo, etag_nuevo). cuerpo None = 304 sin cambios."""
    req = urllib.request.Request(f"{BASE}/house/{casa}/compact", headers={"User-Agent": UA})
    if etag and not forzar:
        req.add_header("If-None-Match", etag)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            cuerpo = r.read()
            nuevo = r.headers.get("ETag")
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return None, etag
        raise
    if cuerpo[:2] == b"\x1f\x8b":
        cuerpo = gzip.decompress(cuerpo)
    return cuerpo, nuevo


def guardar(con: sqlite3.Connection, casa: str, d: dict) -> tuple[int, int]:
    cols = d["row_columns"]
    ix = {c: i for i, c in enumerate(cols)}

    def val(r, col):
        """Valor de una columna, o None si la fila es mas corta que la cabecera."""
        i = ix.get(col)
        return r[i] if i is not None and i < len(r) else None

    ts = int(d.get("at") or time.time())
    filas = []
    objetos = []
    for r in d.get("rows", []):
        nombre = val(r, "name")
        filas.append((
            casa, val(r, "id"), val(r, "suffix") or 0, ts,
            val(r, "low"), val(r, "p10"), val(r, "median"), val(r, "qty"), val(r, "auctions"),
            val(r, "bid_only"), val(r, "with_bids"), val(r, "min_bid"),
        ))
        if nombre:
            objetos.append((val(r, "id"), nombre))

    dias = []
    primer_dia = int(d.get("first_day") or 0)
    for fila in d.get("lows", []):
        item_id = fila[0]
        for i, valor in enumerate(fila[1:], start=primer_dia):
            if valor is not None:
                dias.append((casa, item_id, i, int(valor)))

    con.executemany(
        "INSERT INTO precio (house,item_id,suffix,ts,low,p10,median,qty,auctions,bid_only,with_bids,min_bid)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING", filas)
    con.executemany(
        "INSERT INTO dia (house,item_id,day,low) VALUES (?,?,?,?)"
        " ON CONFLICT(house,item_id,day) DO UPDATE SET low=excluded.low", dias)
    con.executemany(
        "INSERT INTO objeto (item_id,nombre) VALUES (?,?)"
        " ON CONFLICT(item_id) DO UPDATE SET nombre=excluded.nombre", objetos)
    con.execute(
        "INSERT INTO casa (key,region,side,realm,snapshot,filas,revisado) VALUES (?,?,?,?,?,?,?)"
        " ON CONFLICT(key) DO UPDATE SET region=excluded.region, side=excluded.side,"
        " realm=excluded.realm, snapshot=excluded.snapshot, filas=excluded.filas,"
        " revisado=excluded.revisado",
        (casa, d.get("region"), d.get("side"), d.get("realm"), ts, len(filas), int(time.time())))
    return len(filas), len(dias)


def listar_casas() -> None:
    req = urllib.request.Request(f"{BASE}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read())
    for h in d["houses"]:
        if h["key"].startswith("EU"):
            print(f"{h['key']:<20} {h.get('realm') or '':<14} {h.get('side') or '':<9} "
                  f"{h.get('auctions') or 0:>8} subastas  {h.get('scans') or 0} escaneos")


def main() -> int:
    ap = argparse.ArgumentParser(description="Colector AH WoW Forever (EverlookDB)")
    ap.add_argument("--casa", default="EU-B111-Alliance")
    ap.add_argument("--forzar", action="store_true", help="ignora el ETag")
    ap.add_argument("--listar-casas", action="store_true")
    args = ap.parse_args()

    if args.listar_casas:
        listar_casas()
        return 0

    con = abrir()
    previo = con.execute("SELECT etag FROM casa WHERE key=?", (args.casa,)).fetchone()
    etag = previo[0] if previo else None

    t0 = time.time()
    cuerpo, nuevo = descargar(args.casa, etag, args.forzar)
    if cuerpo is None:
        print(f"{args.casa}: sin cambios (304), {time.time()-t0:.1f}s")
        return 0

    d = json.loads(cuerpo)
    fp, fd = guardar(con, args.casa, d)
    if nuevo:
        con.execute("UPDATE casa SET etag=? WHERE key=?", (nuevo, args.casa))
    con.execute("INSERT INTO meta (k,v) VALUES ('version',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                ("0.1",))
    con.commit()

    print(f"{args.casa}: {fp} variantes, {fd} minimos diarios, "
          f"{len(cuerpo)/1e6:.1f} MB, {time.time()-t0:.1f}s")
    print(f"snapshot {d.get('at')} | {d.get('days')} dias desde {d.get('first_day')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
