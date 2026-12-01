#!/usr/bin/env python3
"""Ficha de personaje con doble spec, por capturas.

La armeria solo muestra el equipo de la especializacion ACTIVA (y el equipo
cambia al cambiar de spec), asi que la ficha se construye con una captura por
spec. Dos modos:

    # estando en tanque
    python personaje.py --nombre "Vizcoché Ojosdeweber" --captura --spec feral-tank-druid
    # estando en dps
    python personaje.py --nombre "Vizcoché Ojosdeweber" --captura --spec feral-dps-druid

    # comparar ambas capturas contra sus listas BiS
    python personaje.py --nombre "Vizcoché Ojosdeweber"

Fuente del equipo: foreverspec.com, proxy de la API Profile de Blizzard
(namespace profile-forever-eu). Se guarda solo la foto actual de cada spec: los
terminos de Blizzard no permiten archivar estos datos mas de 30 dias.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
CACHE = RAIZ / "data" / "raw" / "personajes"
WIKI = RAIZ / "wiki" / "personajes"
CASA = "EU-B111-Alliance"
UA = "Mozilla/5.0 (WoWForeverMercado/0.1; uso personal)"

SLOTS = {"head": "HEAD", "neck": "NECK", "shoulder": "SHOULDER", "back": "BACK",
         "chest": "CHEST", "wrist": "WRIST", "hands": "HANDS", "waist": "WAIST",
         "legs": "LEGS", "feet": "FEET", "finger 1": "FINGER_1", "finger 2": "FINGER_2",
         "trinket 1": "TRINKET_1", "trinket 2": "TRINKET_2", "weapon": "MAIN_HAND",
         "off hand": "OFF_HAND", "ranged": "RANGED"}
SLOT_ES = {"head": "Cabeza", "neck": "Cuello", "shoulder": "Hombros", "back": "Espalda",
           "chest": "Pecho", "wrist": "Muñeca", "hands": "Manos", "waist": "Cintura",
           "legs": "Piernas", "feet": "Pies", "finger 1": "Anillo 1", "finger 2": "Anillo 2",
           "trinket 1": "Abalorio 1", "trinket 2": "Abalorio 2", "weapon": "Arma",
           "off hand": "Mano izquierda", "ranged": "A distancia"}
ETIQUETA = {"feral-tank-druid": "Feral tanque", "feral-dps-druid": "Feral dps",
            "balance-druid": "Equilibrio", "restoration-druid": "Restauración",
            "survival-melee-hunter": "Survival melee", "shockadin-paladin": "Shockadin"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS pj_meta (
    pj TEXT, spec TEXT, ts INTEGER, nivel INTEGER, clase TEXT, reglas TEXT,
    hermandad TEXT, talentos TEXT, PRIMARY KEY (pj, spec)
);
CREATE TABLE IF NOT EXISTS pj_equipo (
    pj TEXT, spec TEXT, slot TEXT, item_id INTEGER, nombre TEXT, calidad TEXT, lineas TEXT,
    PRIMARY KEY (pj, spec, slot)
);
"""


def etiqueta(slug: str) -> str:
    if slug in ETIQUETA:
        return ETIQUETA[slug]
    partes = slug.rsplit("-", 1)
    return partes[0].replace("-", " ").title() if len(partes) == 2 else slug


def oro(c):
    if c is None:
        return "—"
    if c >= 10000:
        return f"{c/10000:.0f} g"
    if c >= 100:
        return f"{c/100:.0f} p"
    return f"{c} c"


def cuando(ts: int) -> str:
    if not ts:
        return "—"
    minutos = int((time.time() - ts) / 60)
    if minutos < 1:
        return "ahora mismo"
    if minutos < 60:
        return f"hace {minutos} min"
    horas = minutos // 60
    return f"hace {horas} h" if horas < 48 else f"hace {horas//24} días"


def armeria(nombre: str, region: str, sin_cache: bool, refrescar: bool = False) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    slug = "-".join(p.lower() for p in nombre.split())
    ruta = CACHE / f"{region}-{slug}.json"
    if ruta.exists() and not sin_cache and time.time() - ruta.stat().st_mtime < 300:
        return json.loads(ruta.read_text(encoding="utf-8"))
    url = (f"https://foreverspec.com/api/armory/{region}/{urllib.parse.quote(slug)}"
           f"?locale=es" + ("&refresh=1" if refrescar else ""))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        datos = json.loads(r.read())
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return datos


def solape(con: sqlite3.Connection, datos: dict) -> list[tuple[str, int]]:
    """Slots que ya cumplen cada lista BiS de la clase, de mas a menos."""
    clase = (datos["char"].get("cls", {}).get("name") or "").lower()
    clase_slug = {"druida": "druid", "cazador": "hunter", "mago": "mage", "paladín": "paladin",
                  "sacerdote": "priest", "pícaro": "rogue", "chamán": "shaman",
                  "brujo": "warlock", "guerrero": "warrior"}.get(clase, "druid")
    equipados = {e["slot"]: e["id"] for e in datos.get("equipment") or []}
    salida = []
    for (slug,) in con.execute("SELECT slug FROM bis_spec WHERE clase=?", (clase_slug,)):
        ids = {r[0] for r in con.execute(
            "SELECT item_id FROM bis WHERE slug=? AND tipo='pre-raid'", (slug,))}
        n = sum(1 for eq in SLOTS.values() if equipados.get(eq) in ids)
        salida.append((slug, n))
    return sorted(salida, key=lambda x: -x[1])


def exportar(con, pj: str, media: dict | None = None, spec_activa: str | None = None) -> None:
    """Deja las capturas en config/personajes.json para que la web y la ficha
    visual funcionen sin la base de datos (la de GitHub Actions es efímera)."""
    con.row_factory = sqlite3.Row
    metas = con.execute("SELECT * FROM pj_meta WHERE pj=? ORDER BY spec", (pj,)).fetchall()
    salida = {"pj": pj, "actualizado": int(time.time()), "specs": []}
    for m in metas:
        equipos = con.execute("SELECT * FROM pj_equipo WHERE pj=? AND spec=?",
                              (pj, m["spec"])).fetchall()
        salida["specs"].append({
            "spec": m["spec"], "ts": m["ts"], "nivel": m["nivel"], "clase": m["clase"],
            "reglas": m["reglas"], "hermandad": m["hermandad"],
            "media": media or {},
            "equipo": [{"slot": e["slot"], "item_id": e["item_id"], "nombre": e["nombre"],
                        "calidad": e["calidad"],
                        "lineas": json.loads(e["lineas"]) if e["lineas"] else []}
                       for e in equipos],
        })
    # Render del personaje tal como está ahora: se guarda por spec, porque
    # Blizzard regenera la imagen al desconectar y solo hay una "actual".
    main = (media or {}).get("main")
    if main:
        carpeta = RAIZ / "config" / "renderes"
        carpeta.mkdir(parents=True, exist_ok=True)
        for s in salida["specs"]:
            if s["spec"] == spec_activa:
                try:
                    req = urllib.request.Request(main, headers={"User-Agent": UA})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        (carpeta / f"{s['spec']}.png").write_bytes(r.read())
                except Exception as e:
                    print(f"aviso: no se pudo guardar el render ({e})")
    ruta = RAIZ / "config" / "personajes.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"exportado {ruta.relative_to(RAIZ)} ({len(salida['specs'])} specs)")


def capturar(args) -> None:
    datos = armeria(args.nombre, args.region, args.sin_cache, getattr(args, "refrescar", False))
    con = sqlite3.connect(DB)
    con.executescript(ESQUEMA)
    try:  # bases creadas antes de la columna de líneas del tooltip
        con.execute("ALTER TABLE pj_equipo ADD COLUMN lineas TEXT")
    except sqlite3.OperationalError:
        pass
    ch = datos["char"]
    candidatos = solape(con, datos)
    spec = args.spec or (candidatos[0][0] if candidatos else "sin-spec")
    equipados = {e["slot"]: e for e in datos.get("equipment") or []}
    pj = "-".join(p.lower() for p in args.nombre.split())
    ts = int(time.time())

    con.execute("INSERT OR REPLACE INTO pj_meta VALUES (?,?,?,?,?,?,?,?)",
                (pj, spec, ts, ch["level"], ch["cls"]["name"], ch["ruleset"],
                 ch.get("guild"), json.dumps(datos.get("talents"), ensure_ascii=False)))
    con.execute("DELETE FROM pj_equipo WHERE pj=? AND spec=?", (pj, spec))
    for slot, eqslot in SLOTS.items():
        e = equipados.get(eqslot)
        if e:
            con.execute("INSERT INTO pj_equipo VALUES (?,?,?,?,?,?,?)",
                        (pj, spec, slot, e["id"], e["name"], e.get("q"),
                         json.dumps(e.get("lines") or [], ensure_ascii=False)))
    con.commit()

    exportar(con, pj, datos.get("media"), spec)
    print(f"captura guardada: {ch['name']} nv{ch['level']} → {etiqueta(spec)} ({spec})")
    if candidatos:
        print("  solape con las listas: " + ", ".join(f"{etiqueta(s)} {n}" for s, n in candidatos))
    if not args.spec:
        print(f"  spec elegida automáticamente: {spec}. Si es la otra, repite con --spec <slug>.")


def render(args) -> None:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    pj = "-".join(p.lower() for p in args.nombre.split())
    metas = con.execute("SELECT * FROM pj_meta WHERE pj=? ORDER BY spec", (pj,)).fetchall()
    if not metas:
        print(f"sin capturas para {pj}: ejecuta primero con --captura")
        return

    specs = [m["spec"] for m in metas]
    equipos = {m["spec"]: {r["slot"]: r for r in
                           con.execute("SELECT * FROM pj_equipo WHERE pj=? AND spec=?", (pj, m["spec"]))}
               for m in metas}

    ultimo = con.execute("SELECT MAX(ts) FROM precio WHERE house=?", (CASA,)).fetchone()[0]
    precios = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM precio WHERE house=? AND ts=? AND low IS NOT NULL"
        " GROUP BY item_id", (CASA, ultimo))}
    hist = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM dia WHERE house=? AND low IS NOT NULL AND day >="
        " (SELECT MAX(day) FROM dia WHERE house=?) - 7 GROUP BY item_id", (CASA, CASA))}
    listas = {s: {slot: con.execute(
        "SELECT item_id, item_nombre FROM bis WHERE slug=? AND tipo='pre-raid'"
        " AND slot=? ORDER BY orden", (s, slot)).fetchall() for slot in SLOTS} for s in specs}

    def fuente_de(item_id: int, slug: str) -> str:
        it = con.execute("SELECT fuente_tipo, fuente FROM bis_item WHERE slug=? AND item_id=?",
                         (slug, item_id)).fetchone()
        if it and it["fuente_tipo"]:
            return it["fuente_tipo"]
        return (it["fuente"] if it else "¿?")

    def precio_de(item_id: int) -> str:
        p, h = precios.get(item_id), hist.get(item_id)
        return oro(p) if p else (f"{oro(h)} (7 d)" if h else "—")

    filas, faltan = [], {s: [] for s in specs}
    for slot in SLOTS:
        puestos, nombres = {}, {}
        for spec in specs:
            eq = equipos[spec].get(slot)
            nombres[spec] = eq["nombre"] if eq else "—"
            cands = listas[spec].get(slot) or []
            ids = [c["item_id"] for c in cands]
            p = (ids.index(eq["item_id"]) + 1) if eq and eq["item_id"] in ids else None
            puestos[spec] = p
            if cands and p is None:
                faltan[spec].append(slot)
        if any(puestos.values()) or any(v != "—" for v in nombres.values()):
            filas.append({"slot": slot, "puestos": puestos, "nombres": nombres})

    dual = []
    for slot in SLOTS:
        if not all(listas[s].get(slot) for s in specs):
            continue
        puestos = {s: {c["item_id"]: i + 1 for i, c in enumerate(listas[s][slot])} for s in specs}
        for iid in set.intersection(*[set(p) for p in puestos.values()]):
            nombre = next(c["item_nombre"] for c in listas[specs[0]][slot] if c["item_id"] == iid)
            dual.append((sum(puestos[s][iid] for s in specs), slot, iid, nombre,
                         [puestos[s][iid] for s in specs]))
    dual.sort()
    dual = dual[:10]

    m0 = metas[0]
    cabecera = " | ".join(etiqueta(s) for s in specs)
    WIKI.mkdir(parents=True, exist_ok=True)
    L = [
        f"# {args.nombre}",
        "",
        f"Nivel {m0['nivel']} · {m0['clase']} · {m0['reglas']} · hermandad *{m0['hermandad'] or '—'}*",
        "",
        "| Spec | Captura |",
        "|---|---|",
    ]
    for m in metas:
        L.append(f"| {etiqueta(m['spec'])} (`{m['spec']}`) | {cuando(m['ts'])} |")
    L += ["",
          "> La armería solo publica el equipo de la **spec activa**, y el equipo cambia al cambiar"
          " de especialización: cada columna viene de una captura hecha con esa spec puesta.",
          "",
          "## Prioridad para doble spec", ""]
    if dual:
        L += ["| Slot | Pieza | " + cabecera + " | Fuente | Precio |",
              "|---|---|" + "---|" * len(specs) + "---|---|"]
        for _, slot, iid, nombre, ps in dual:
            L.append(f"| {SLOT_ES.get(slot, slot)} | {nombre} (`{iid}`) | "
                     + " | ".join(f"#{p}" for p in ps)
                     + f" | {fuente_de(iid, specs[0])} | {precio_de(iid)} |")
        L += ["", "Piezas presentes en todas las listas: son las que puedes compartir entre specs.", ""]
    else:
        L += ["Ninguna pieza aparece en todas las listas.", ""]

    L += ["## Slot a slot", "",
          f"| Slot | {cabecera} | Puesto |", "|---|---|" + "---|" * len(specs)]
    for f in filas:
        L.append(f"| {SLOT_ES.get(f['slot'], f['slot'])} | "
                 + " | ".join(f["nombres"][s] for s in specs) + " | "
                 + " · ".join(f"{etiqueta(s)} #{f['puestos'][s]}" if f["puestos"][s] else
                              f"{etiqueta(s)} fuera" for s in specs) + " |")

    L += ["", "## Qué falta en cada lista", ""]
    for spec in specs:
        perdidos = faltan[spec]
        tops = [(slot, listas[spec][slot][0]) for slot in perdidos if listas[spec].get(slot)]
        comprables = [(s, t) for s, t in tops if precios.get(t["item_id"])]
        suma = sum(precios[t["item_id"]] for _, t in comprables)
        reparto = Counter(fuente_de(t["item_id"], spec) for _, t in tops)
        L += [f"### {etiqueta(spec)}", "",
              f"- Faltan **{len(perdidos)}** slots; comprables hoy: **{len(comprables)}**"
              + (f" ({oro(suma)})." if comprables else "."),
              "- Origen de lo que falta: "
              + (", ".join(f"{n} × {f}" for f, n in reparto.most_common()) or "—") + ".", ""]
        if comprables:
            L += ["| Slot | Pieza | Precio |", "|---|---|---|"]
            for slot, t in comprables:
                L.append(f"| {SLOT_ES.get(slot, slot)} | {t['item_nombre']} | {oro(precios[t['item_id']])} |")
            L.append("")

    L += ["---", "",
          "Capturar la otra spec: `python scripts/personaje.py --nombre "
          f"\"{args.nombre}\" --captura --spec <slug>` estando con esa spec puesta.", ""]
    (WIKI / f"{pj}.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"{args.nombre} · specs capturadas: " + ", ".join(f"{etiqueta(s)} ({cuando(m['ts'])})"
                                                            for s, m in zip(specs, metas)))
    for spec in specs:
        en_lista = len(filas) - len(faltan[spec])
        print(f"  {etiqueta(spec):<14} en lista {en_lista}/{len(filas)} · faltan {len(faltan[spec])}")
    print(f"página: wiki/personajes/{pj}.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", default="Vizcoché Ojosdeweber")
    ap.add_argument("--region", default="eu")
    ap.add_argument("--captura", action="store_true", help="guarda la foto de la spec activa")
    ap.add_argument("--spec", default=None, help="slug de la spec que llevas puesta")
    ap.add_argument("--sin-cache", action="store_true")
    ap.add_argument("--exportar", action="store_true", help="solo escribe config/personajes.json")
    ap.add_argument("--refrescar", action="store_true",
                    help="pide a la armería que ignore su caché de 10 minutos")
    args = ap.parse_args()
    if args.exportar:
        con = sqlite3.connect(DB)
        media = {}
        try:
            media = armeria(args.nombre, args.region, True).get("media") or {}
        except Exception as e:
            print(f"aviso: sin render del personaje ({e})")
        exportar(con, "-".join(p.lower() for p in args.nombre.split()), media)
    elif args.captura:
        capturar(args)
    else:
        render(args)


if __name__ == "__main__":
    main()
