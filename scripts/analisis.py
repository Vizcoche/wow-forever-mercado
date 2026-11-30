#!/usr/bin/env python3
"""Analisis de mercado: cestas, margenes de receta y movers.

Escribe data/analisis.json, que es lo que consume el panel. Todo se calcula con
la ultima foto de precios guardada por colector.py y con los 30 dias de minimos
diarios; no se inventa nada.

Uso:
    python analisis.py [--casa EU-B111-Alliance] [--cesta hyjal-summit]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
SALIDA = RAIZ / "data" / "analisis.json"
CESTAS = RAIZ / "config" / "cesta_raid.json"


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


def cesta(con: sqlite3.Connection, cfg: dict, precios: dict, dias: dict) -> list[dict]:
    salida = []
    for grupo, nombres in cfg["grupos"].items():
        for nombre in nombres:
            it = con.execute(
                "SELECT item_id, nombre, tipo FROM objeto WHERE nombre=? AND tipo != 'Alchemy'"
                " LIMIT 1", (nombre,)).fetchone()
            if not it:
                salida.append({"grupo": grupo, "nombre": nombre, "falta": "no está en la base"})
                continue
            iid = it[0]
            p = precios.get(iid)
            hist = dias.get(iid) or {}
            hace7 = None
            if hist:
                tope = max(hist)
                previos = [v for d, v in hist.items() if d <= tope - 7 and v]
                hace7 = min(previos) if previos else None
            cambio = None
            if p and hace7:
                cambio = round((p["low"] - hace7) / hace7 * 100, 1)
            salida.append({
                "grupo": grupo, "nombre": it[1], "item_id": iid,
                "ahora": p["low"] if p else None,
                "mediana": p["median"] if p else None,
                "hace7": hace7, "cambio": cambio,
                "subastas": p["auctions"] if p else 0,
                "unidades": p["qty"] if p else 0,
                "sin_subasta": p is None,
            })
    return salida


def margenes(con: sqlite3.Connection, precios: dict, minimo: int = 8) -> list[dict]:
    salida = []
    for spell_id, nombre, prof, nivel, crea, cant, rids in con.execute(
            "SELECT spell_id, nombre, profesion, nivel, crea, cantidad, reactivos_ids"
            " FROM receta WHERE reactivos_ids != '' AND crea > 0"):
        if not rids:
            continue
        coste = 0
        completo = True
        partes = []
        for trozo in rids.split(","):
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
            partes.append((iid, q))
        if not completo:
            continue
        prod = precios.get(crea)
        if not prod:
            continue
        ingreso = prod["low"] * max(cant or 1, 1)
        if ingreso < minimo:
            continue
        salida.append({
            "spell_id": spell_id, "receta": nombre, "profesion": prof, "skill": nivel,
            "item_id": crea, "producto": con.execute("SELECT nombre FROM objeto WHERE item_id=?",
                                                     (crea,)).fetchone()[0]
            if con.execute("SELECT 1 FROM objeto WHERE item_id=?", (crea,)).fetchone() else str(crea),
            "coste": coste, "ingreso": ingreso, "beneficio": ingreso - coste,
            "margen": round((ingreso - coste) / ingreso * 100, 1) if ingreso else 0,
            "unidades": prod["qty"], "subastas": prod["auctions"],
        })
    salida.sort(key=lambda r: -r["beneficio"])
    return salida


def movers(con: sqlite3.Connection, precios: dict, dias: dict, minimo_subastas: int = 3,
           minimo_cobre: int = 20000) -> list[dict]:
    """Movimientos relativos, solo en objetos con precio y liquidez suficientes.

    Con un umbral bajo, el ruido de objetos de 2 plata (subidas de +1800 %)
    tapa lo que importa, asi que se exige un precio minimo y un valor previo.
    """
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
        })
    salida.sort(key=lambda r: -abs(r["cambio"]))
    return salida[:40]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casa", default="EU-B111-Alliance")
    ap.add_argument("--cesta", default="hyjal-summit")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    ts, precios = cargar_precios(con, args.casa)
    dias = cargar_dias(con, args.casa)
    cfg_cestas = json.loads(CESTAS.read_text(encoding="utf-8"))
    cfg = cfg_cestas.get(args.cesta) or list(cfg_cestas.values())[0]

    datos = {
        "generado": int(time.time()),
        "casa": args.casa,
        "escaneo": ts,
        "kpi": {
            "objetos": len(precios),
            "subastas": sum(p["auctions"] or 0 for p in precios.values()),
            "valor": sum((p["low"] or 0) * (p["qty"] or 0) for p in precios.values()),
            "mediana": sorted(p["low"] for p in precios.values() if p["low"])[
                len(precios) // 2] if precios else 0,
        },
        "cesta": {"titulo": cfg["titulo"], "items": cesta(con, cfg, precios, dias)},
        "margenes": margenes(con, precios)[:60],
        "movers": movers(con, precios, dias),
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")

    k = datos["kpi"]
    print(f"{args.casa} · escaneo {time.strftime('%d-%m %H:%M', time.localtime(ts))}")
    print(f"  objetos {k['objetos']} · subastas {k['subastas']} · valor {k['valor']/1e8:.1f}k oro")
    con_precio = [i for i in datos["cesta"]["items"] if not i.get("sin_subasta")]
    print(f"  cesta {cfg['titulo']}: {len(con_precio)}/{len(datos['cesta']['items'])} con subasta")
    print(f"  margenes con beneficio positivo: {sum(1 for m in datos['margenes'] if m['beneficio'] > 0)}")
    print(f"  movers ±15%: {len(datos['movers'])}")
    print(f"  escrito {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
