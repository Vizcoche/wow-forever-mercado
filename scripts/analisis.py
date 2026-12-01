#!/usr/bin/env python3
"""Analisis de mercado: cestas por raid, margenes con liquidez y movers.

Tres fuentes, todas por HTTP y sin claves:
  - precio y minimos diarios: lo que ya tiene la base (colector.py)
  - liquidez (unidades vendidas/dia estimadas): /api/v1/auctions/house/<casa>/sales
  - cestas: config/cesta_raids.json

Escribe data/analisis.json, que es lo que consume el panel.

Uso:
    python analisis.py [--casa EU-B111-Alliance]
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
SALIDA = RAIZ / "data" / "analisis.json"
CESTAS = RAIZ / "config" / "cesta_raids.json"
UA = "WoWForeverMercado/0.1 (uso personal)"


def cargar_precios(con: sqlite3.Connection, casa: str) -> tuple[int, dict[int, dict]]:
    ts = con.execute("SELECT MAX(ts) FROM precio WHERE house=?", (casa,)).fetchone()[0]
    filas = con.execute(
        "SELECT item_id, MIN(low) AS low, MIN(p10) AS p10, MIN(median) AS median,"
        " SUM(qty) AS qty, SUM(auctions) AS auctions"
        " FROM precio WHERE house=? AND ts=? AND low IS NOT NULL GROUP BY item_id",
        (casa, ts)).fetchall()
    return ts, {f[0]: {"low": f[1], "p10": f[2], "median": f[3], "qty": f[4], "auctions": f[5]}
                for f in filas}


def cargar_dias(con: sqlite3.Connection, casa: str) -> dict[int, dict[int, int]]:
    dias: dict[int, dict[int, int]] = {}
    for item_id, day, low in con.execute(
            "SELECT item_id, day, low FROM dia WHERE house=?", (casa,)):
        dias.setdefault(item_id, {})[day] = low
    return dias


def cargar_liquidez(casa: str) -> dict[int, dict]:
    """Unidades vendidas/dia estimadas por Everlook (compara escaneos horarios)."""
    url = f"https://everlookdb.com/api/v1/auctions/house/{casa}/sales?limit=2000"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read())
    ix = {c: i for i, c in enumerate(d["columns"])}
    salida = {}
    for f in d.get("rows") or []:
        salida[f[ix["id"]]] = {
            "sold": f[ix["sold_day"]],
            "through": f[ix["sell_through"]],
            "conf": f[ix["confidence"]],
        }
    return salida


def cestas(con: sqlite3.Connection, cfg: dict, precios: dict, dias: dict,
           ventas: dict) -> list[dict]:
    salida = []
    for slug, raid in cfg["raids"].items():
        items = []
        for grupo, nombres in raid["grupos"].items():
            for nombre in nombres:
                it = con.execute(
                    "SELECT item_id, nombre FROM objeto WHERE nombre=? AND categoria != 'Recipe'"
                    " LIMIT 1", (nombre,)).fetchone()
                if not it:
                    items.append({"grupo": grupo, "nombre": nombre, "no_existe": True})
                    continue
                iid = it[0]
                p, hist = precios.get(iid), dias.get(iid) or {}
                hace7 = None
                if hist:
                    tope = max(hist)
                    previos = [v for d, v in hist.items() if d <= tope - 7 and v]
                    hace7 = min(previos) if previos else None
                items.append({
                    "grupo": grupo, "nombre": it[1], "item_id": iid,
                    "ahora": p["low"] if p else None,
                    "mediana": p["median"] if p else None,
                    "hace7": hace7,
                    "cambio": round((p["low"] - hace7) / hace7 * 100, 1) if p and hace7 else None,
                    "subastas": p["auctions"] if p else 0,
                    "unidades": p["qty"] if p else 0,
                    "ventas_dia": (ventas.get(iid) or {}).get("sold"),
                    "sin_subasta": p is None,
                })
        salida.append({"slug": slug, "titulo": raid["titulo"], "nota": raid.get("nota", ""),
                       "items": items})
    return salida


def margenes(con: sqlite3.Connection, precios: dict, ventas: dict, minimo: int = 8) -> list[dict]:
    salida = []
    for spell_id, nombre, prof, nivel, crea, cant, rids in con.execute(
            "SELECT spell_id, nombre, profesion, nivel, crea, cantidad, reactivos_ids"
            " FROM receta WHERE reactivos_ids != '' AND crea > 0"):
        coste, completo = 0, True
        for trozo in (rids or "").split(","):
            if ":" not in trozo:
                continue
            iid, q = trozo.split(":", 1)
            try:
                iid, q = int(iid), int(q)
            except ValueError:
                continue
            p = precios.get(iid)
            if not p:
                completo = False
                break
            coste += p["low"] * max(q, 1)
        if not completo:
            continue
        prod = precios.get(crea)
        if not prod:
            continue
        ingreso = prod["low"] * max(cant or 1, 1)
        if ingreso < minimo:
            continue
        prod_row = con.execute("SELECT nombre, categoria FROM objeto WHERE item_id=?",
                               (crea,)).fetchone()
        # Munición y proyectiles: se venden a montones de 200 y falsean cualquier ranking
        if prod_row and prod_row[1] == "Projectile":
            continue
        vend = (ventas.get(crea) or {}).get("sold")
        beneficio = ingreso - coste
        if beneficio < 100:          # menos de 1 plata por unidad no es un negocio
            continue
        salida.append({
            "spell_id": spell_id, "receta": nombre, "profesion": prof, "skill": nivel,
            "item_id": crea, "producto": prod_row[0] if prod_row else str(crea),
            "coste": coste, "ingreso": ingreso, "beneficio": beneficio,
            "margen": round(beneficio / ingreso * 100, 1) if ingreso else 0,
            "unidades": prod["qty"], "subastas": prod["auctions"],
            "ventas_dia": vend,
            "oro_dia": round(beneficio * vend) if vend else None,
        })
    # una fila por producto: dos recetas del mismo objeto compiten entre sí
    vistos, unicos = set(), []
    salida.sort(key=lambda r: (-(r["oro_dia"] or -1), -r["beneficio"]))
    for r in salida:
        if r["item_id"] in vistos:
            continue
        vistos.add(r["item_id"])
        unicos.append(r)
    return unicos


def movers(con: sqlite3.Connection, precios: dict, dias: dict, ventas: dict,
           minimo_subastas: int = 3, minimo_cobre: int = 20000) -> list[dict]:
    """Movimientos relativos, solo con precio y liquidez suficientes."""
    salida = []
    for iid, p in precios.items():
        hist = dias.get(iid) or {}
        if len(hist) < 8 or (p["auctions"] or 0) < minimo_subastas:
            continue
        if (p["low"] or 0) < minimo_cobre:
            continue
        tope = max(hist)
        previos = [v for d, v in hist.items() if d <= tope - 7 and v]
        if not previos:
            continue
        hace7 = min(previos)
        if hace7 < minimo_cobre // 2:
            continue
        cambio = (p["low"] - hace7) / hace7 * 100
        if abs(cambio) < 15:
            continue
        nombre = con.execute("SELECT nombre FROM objeto WHERE item_id=?", (iid,)).fetchone()
        salida.append({
            "item_id": iid, "nombre": nombre[0] if nombre else str(iid),
            "ahora": p["low"], "hace7": hace7, "cambio": round(cambio, 1),
            "subastas": p["auctions"], "unidades": p["qty"],
            "ventas_dia": (ventas.get(iid) or {}).get("sold"),
        })
    salida.sort(key=lambda r: -abs(r["cambio"]))
    return salida[:40]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casa", default="EU-B111-Alliance")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    ts, precios = cargar_precios(con, args.casa)
    dias = cargar_dias(con, args.casa)
    try:
        ventas = cargar_liquidez(args.casa)
    except Exception as e:  # la liquidez es un extra: si falla, se sigue sin ella
        print(f"aviso: sin liquidez ({e})")
        ventas = {}
    cfg = json.loads(CESTAS.read_text(encoding="utf-8"))

    datos = {
        "generado": int(time.time()),
        "casa": args.casa,
        "escaneo": ts,
        "kpi": {
            "objetos": len(precios),
            "subastas": sum(p["auctions"] or 0 for p in precios.values()),
            "valor": sum((p["low"] or 0) * (p["qty"] or 0) for p in precios.values()),
            "mediana": sorted(p["low"] for p in precios.values() if p["low"])[len(precios) // 2]
            if precios else 0,
            "con_liquidez": len(ventas),
        },
        "cestas": cestas(con, cfg, precios, dias, ventas),
        "margenes": margenes(con, precios, ventas)[:60],
        "movers": movers(con, precios, dias, ventas),
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")

    k = datos["kpi"]
    print(f"{args.casa} · escaneo {time.strftime('%d-%m %H:%M', time.localtime(ts))}")
    print(f"  objetos {k['objetos']} · subastas {k['subastas']} · valor {k['valor']/1e8:.1f}k oro"
          f" · con liquidez {k['con_liquidez']}")
    for c in datos["cestas"]:
        con_precio = [i for i in c["items"] if not i.get("sin_subasta") and not i.get("no_existe")]
        print(f"  {c['titulo']:<34} {len(con_precio)}/{len(c['items'])} con subasta")
    con_dia = [m for m in datos["margenes"] if m["oro_dia"]]
    print(f"  margenes: {len(datos['margenes'])} · con oro/dia {len(con_dia)}"
          f" · mejor {con_dia[0]['producto'] if con_dia else '—'}")
    print(f"  movers ±15%: {len(datos['movers'])}")
    print(f"  escrito {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
