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


def cooldowns_por_objeto(con: sqlite3.Connection) -> dict[int, int]:
    """Cooldown de creación de cada objeto, en segundos.

    Si algo se puede crear por una vía sin espera, el objeto no tiene límite.
    """
    acumulado: dict[int, set] = {}
    for item_id, cd in con.execute("SELECT item_id, cd_ms FROM creador"):
        acumulado.setdefault(item_id, set()).add(cd or 0)
    salida = {}
    for item_id, cds in acumulado.items():
        salida[item_id] = 0 if 0 in cds else int(min(cds) / 1000)
    return salida


def coste_elaborado(con: sqlite3.Connection, precios: dict, profundidad: int = 3):
    """Coste mínimo de una unidad: comprarla o fabricarla, eslabón a eslabón.

    Si el jugador puede hacer el intermedio (la sal refinada la hace él mismo con
    el Salero), su margen también es suyo. Comparar con el precio de mercado del
    intermedio infravalora la cadena.
    """
    # Cualquier forma de crear el objeto cuenta, también los hechizos de objeto
    # (el Salero que refina la sal no es una receta de profesión).
    fabricable: dict[int, list] = {}
    for crea, cant, rids in con.execute(
            "SELECT item_id, cantidad, reactivos_ids FROM creador WHERE reactivos_ids != ''"):
        fabricable.setdefault(crea, []).append((cant or 1, rids))
    memo: dict[int, float | None] = {}

    def coste(iid: int, nivel: int = 0):
        if iid in memo:
            return memo[iid]
        p = precios.get(iid)
        mejor = float(p["low"]) if p else None
        if nivel < profundidad:
            for cant, rids in fabricable.get(iid, []):
                total, ok = 0.0, True
                for trozo in rids.split(","):
                    if ":" not in trozo:
                        continue
                    rid, q = trozo.split(":", 1)
                    try:
                        rid, q = int(rid), int(q)
                    except ValueError:
                        ok = False
                        break
                    c = coste(rid, nivel + 1)
                    if c is None:
                        ok = False
                        break
                    total += c * max(q, 1)
                if ok and total > 0:
                    unitario = total / cant
                    if mejor is None or unitario < mejor:
                        mejor = unitario
        memo[iid] = mejor
        return mejor

    return coste


def margenes(con: sqlite3.Connection, precios: dict, ventas: dict, minimo: int = 8) -> list[dict]:
    salida = []
    cd_objeto = cooldowns_por_objeto(con)
    coste_de = coste_elaborado(con, precios)
    for spell_id, nombre, prof, nivel, crea, cant, rids, cd_receta in con.execute(
            "SELECT spell_id, nombre, profesion, nivel, crea, cantidad, reactivos_ids, cd_ms"
            " FROM receta WHERE reactivos_ids != '' AND crea > 0"):
        coste, coste_mercado, completo, ids_reactivos = 0.0, 0.0, True, []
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
            coste_mercado += p["low"] * max(q, 1)
            elaborado = coste_de(iid)
            coste += (elaborado if elaborado is not None else p["low"]) * max(q, 1)
            ids_reactivos.append(iid)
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
        # Espera efectiva: la de la receta y la de sus reactivos (el Salero que refina
        # sal son 71 h), quedándose con la más restrictiva.
        cd_espera = max([int((cd_receta or 0) / 1000)]
                        + [cd_objeto.get(r, 0) for r in ids_reactivos])
        max_dia = (86400 / cd_espera) if cd_espera > 0 else None
        unidades_dia = min(vend, max_dia) if (vend and max_dia) else vend
        salida.append({
            "spell_id": spell_id, "receta": nombre, "profesion": prof, "skill": nivel,
            "item_id": crea, "producto": prod_row[0] if prod_row else str(crea),
            "coste": round(coste), "coste_mercado": round(coste_mercado),
            "ahorro": round(coste_mercado - coste),
            "ingreso": ingreso, "beneficio": beneficio,
            "margen": round(beneficio / ingreso * 100, 1) if ingreso else 0,
            "unidades": prod["qty"], "subastas": prod["auctions"],
            "ventas_dia": vend,
            "cd_h": round(cd_espera / 3600, 1) if cd_espera else None,
            "max_dia": round(max_dia, 2) if max_dia else None,
            "unidades_dia": round(unidades_dia, 1) if unidades_dia else None,
            "oro_dia": round(beneficio * unidades_dia) if unidades_dia else None,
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


def serie_dias(dias: dict, iid: int, n: int = 30) -> list:
    """Ultimos n dias de minimo diario, con None donde no hay escaneo."""
    hist = dias.get(iid) or {}
    if not hist:
        return []
    tope = max(hist)
    return [hist.get(tope - n + 1 + i) for i in range(n)]


def cambio_ultimo_dia(dias: dict, iid: int):
    """Variación del último día con datos frente al anterior, si son consecutivos."""
    hist = dias.get(iid) or {}
    if len(hist) < 2:
        return None
    dias_orden = sorted(hist)
    ultimo, previo = dias_orden[-1], dias_orden[-2]
    if ultimo - previo != 1 or not hist[previo]:
        return None
    return round((hist[ultimo] - hist[previo]) / hist[previo] * 100, 1)


def construir_watchlist(con: sqlite3.Connection, cestas_: list, margenes_: list,
                        precios: dict, dias: dict, ventas: dict, tope: int = 140) -> list[dict]:
    """Objetos a seguir: consumibles de las cestas, productos de las mejores recetas
    y sus reactivos. Cada uno con su motivo, para que la lista sea explicable."""
    motivos: dict[int, set] = {}

    def añadir(iid, motivo):
        motivos.setdefault(iid, set()).add(motivo)

    for c in cestas_:
        for it in c["items"]:
            if it.get("item_id"):
                añadir(it["item_id"], c["slug"])
    for m in margenes_[:30]:
        añadir(m["item_id"], "receta rentable")
        fila = con.execute("SELECT reactivos_ids FROM receta WHERE spell_id=?",
                           (m["spell_id"],)).fetchone()
        for trozo in (fila[0] if fila and fila[0] else "").split(","):
            if ":" in trozo:
                try:
                    añadir(int(trozo.split(":")[0]), "reactivo")
                except ValueError:
                    pass

    salida = []
    for iid, razones in motivos.items():
        p = precios.get(iid)
        if not p:
            continue
        nombre = con.execute("SELECT nombre FROM objeto WHERE item_id=?", (iid,)).fetchone()
        hist = dias.get(iid) or {}
        hace7 = None
        if hist:
            tope_d = max(hist)
            previos = [v for d, v in hist.items() if d <= tope_d - 7 and v]
            hace7 = min(previos) if previos else None
        razones_txt = ", ".join(sorted(razones))
        # prioridad: 0 = consumible de raid, 1 = producto de receta, 2 = reactivo
        prioridad = 0 if razones - {"reactivo", "receta rentable"} else (
            1 if "receta rentable" in razones else 2)
        salida.append({
            "item_id": iid, "nombre": nombre[0] if nombre else str(iid),
            "motivo": razones_txt, "prioridad": prioridad,
            "ahora": p["low"], "hace7": hace7,
            "cambio": round((p["low"] - hace7) / hace7 * 100, 1) if hace7 else None,
            "cambio_dia": cambio_ultimo_dia(dias, iid),
            "ventas_dia": (ventas.get(iid) or {}).get("sold"),
            "subastas": p["auctions"],
            "serie": serie_dias(dias, iid),
        })
    # primero lo que más se mueve y tiene liquidez
    salida.sort(key=lambda r: (r["prioridad"], -(abs(r["cambio"] or 0)),
                               -(r["ventas_dia"] or 0)))
    return salida[:tope]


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
        "cestas": [],
        "margenes": [],
        "movers": [],
        "watchlist": [],
    }
    datos["cestas"] = cestas(con, cfg, precios, dias, ventas)
    datos["margenes"] = margenes(con, precios, ventas)[:60]
    datos["movers"] = movers(con, precios, dias, ventas)
    datos["watchlist"] = construir_watchlist(con, datos["cestas"], datos["margenes"],
                                             precios, dias, ventas)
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
    print(f"  watchlist: {len(datos['watchlist'])} objetos con 30 días de serie")
    print(f"  escrito {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
