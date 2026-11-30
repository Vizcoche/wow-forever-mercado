#!/usr/bin/env python3
"""Genera las paginas de la wiki a partir de la SQLite.

Fase 3: una pagina por spec con su BiS pre-raid, alternativa asequible,
encantamientos y caps por nivel, mas el indice.

Uso:
    python wiki_gen.py
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
WIKI = RAIZ / "wiki"
CASA = "EU-B111-Alliance"

CLASE_ES = {"druid": "Druida", "hunter": "Cazador", "mage": "Mago", "paladin": "Paladín",
            "priest": "Sacerdote", "rogue": "Pícaro", "shaman": "Chamán", "warlock": "Brujo",
            "warrior": "Guerrero"}
ORDEN_SLOTS = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist",
               "legs", "feet", "finger 1", "finger 2", "trinket 1", "trinket 2",
               "weapon", "off hand", "ranged"]
SLOT_ES = {"head": "Cabeza", "neck": "Cuello", "shoulder": "Hombros", "back": "Espalda",
           "chest": "Pecho", "wrist": "Muñeca", "hands": "Manos", "waist": "Cintura",
           "legs": "Piernas", "feet": "Pies", "finger 1": "Anillo 1", "finger 2": "Anillo 2",
           "trinket 1": "Abalorio 1", "trinket 2": "Abalorio 2", "weapon": "Arma",
           "off hand": "Mano izquierda", "ranged": "A distancia"}
ETIQUETA = {"Crafted": "Crafteable", "Quest": "Quest", "Quest (Alliance)": "Quest (Alianza)",
            "Quest (Horde)": "Quest (Horda)", "Reputation": "Reputación", "Vendor": "Vendedor"}


def oro(c):
    if c is None:
        return "—"
    if c >= 10000:
        return f"{c/10000:.0f} g"
    if c >= 100:
        return f"{c/100:.0f} p"
    return f"{c} c"


def fuente(tipo: str | None, fuente: str | None) -> str:
    if not tipo:
        if fuente:
            return str(fuente)
        return "¿?"
    if tipo in ETIQUETA:
        return ETIQUETA[tipo]
    if "Tarnished Undermine Real" in tipo:
        return "Moneda (Undermine)"
    return tipo


def main() -> None:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    WIKI.mkdir(exist_ok=True)
    (WIKI / "specs").mkdir(exist_ok=True)

    ultimo = con.execute("SELECT MAX(ts) FROM precio WHERE house=?", (CASA,)).fetchone()[0]
    fecha_precio = time.strftime("%Y-%m-%d %H:%M", time.localtime(ultimo)) if ultimo else "sin datos"
    precios = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM precio WHERE house=? AND ts=? AND low IS NOT NULL"
        " GROUP BY item_id", (CASA, ultimo))}

    # minimo de los ultimos 7 dias para piezas que hoy no estan listadas
    hist = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM dia WHERE house=? AND low IS NOT NULL AND day >="
        " (SELECT MAX(day) FROM dia WHERE house=?) - 7 GROUP BY item_id", (CASA, CASA))}

    specs = con.execute("SELECT * FROM bis_spec ORDER BY clase, spec").fetchall()
    for s in specs:
        slug = s["slug"]
        nombre_spec = s["spec"].replace("-" + s["clase"], "").replace("-", " ").title()
        lineas = [
            f"# {CLASE_ES.get(s['clase'], s['clase'])} — {nombre_spec}",
            "",
            f"Lista BiS pre-raid de **{CLASE_ES.get(s['clase'], s['clase'])} / {nombre_spec}**.",
            "",
            "| Dato | Procedencia |",
            "|---|---|",
            f"| Lista de objetos y fuentes | `Cliente` + `Forever` — wowtbc.gg `page-data.json`, {s['actualizado']} |",
            f"| Precio mínimo | `Forever` — Everlook, casa {CASA}, escaneo {fecha_precio} |",
            "| Caps por nivel | `Cliente` — wowtbc.gg |",
            "",
            "> Los precios son el **mínimo listado**, no el precio al que se vende. `(7 d)` significa"
            " que hoy no hay ninguna unidad en la casa: es el mínimo visto en los últimos 7 días.",
            "",
            "## BiS pre-raid",
            "",
            "| Slot | 1ª opción | Fuente | Precio | Alternativas |",
            "|---|---|---|---|---|",
        ]
        for slot in ORDEN_SLOTS:
            filas = con.execute(
                "SELECT * FROM bis WHERE slug=? AND tipo='pre-raid' AND slot=? ORDER BY orden",
                (slug, slot)).fetchall()
            if not filas:
                continue
            top = filas[0]
            it = con.execute("SELECT * FROM bis_item WHERE slug=? AND item_id=?",
                             (slug, top["item_id"])).fetchone()
            p = precios.get(top["item_id"])
            h = hist.get(top["item_id"])
            precio_txt = oro(p) if p else (f"{oro(h)} (7 d)" if h else "—")
            nombre = top["item_nombre"] or (it["nombre"] if it else "¿?")
            etiqueta = ""
            if it and not it["descubierto"]:
                etiqueta = " ≈"
            lineas.append(
                f"| {SLOT_ES.get(slot, slot)} | {nombre}{etiqueta} (`{top['item_id']}`) | "
                f"{fuente(it['fuente_tipo'] if it else None, it['fuente'] if it else None)} | "
                f"{precio_txt} | {len(filas)-1} |")

        lineas += ["", "### Alternativas por slot", ""]
        for slot in ORDEN_SLOTS:
            filas = con.execute(
                "SELECT item_nombre, item_id FROM bis WHERE slug=? AND tipo='pre-raid'"
                " AND slot=? ORDER BY orden", (slug, slot)).fetchall()[1:]
            if filas:
                nombres = ", ".join(f"{f['item_nombre']} (`{f['item_id']}`)" for f in filas)
                lineas.append(f"- **{SLOT_ES.get(slot, slot)}**: {nombres}")

        enc = con.execute(
            "SELECT e.slot, e.enc_nombre, d.reactivos FROM bis_encant e"
            " LEFT JOIN encant_data d ON d.enc_id = e.enc_id"
            " WHERE e.slug=? AND e.tipo='pre-raid'", (slug,)).fetchall()
        if enc:
            lineas += ["", "## Encantamientos", "", "| Slot | Encantamiento | Reactivos |", "|---|---|---|"]
            mapa = {e["slot"]: e for e in enc}
            for slot in ORDEN_SLOTS:
                e = mapa.get(slot)
                if e:
                    lineas.append(f"| {SLOT_ES.get(slot, slot)} | {e['enc_nombre']} "
                                  f"(`{e['slot']}`) | {e['reactivos'] or '—'} |")

        lineas += ["", "## Caps por nivel", "",
                   "Primera opción por slot para cada tramo (BiS de leveling, no de 60).", ""]
        for nivel in ("20", "30", "40", "50", "60"):
            resumen = []
            for slot in ("head", "chest", "weapon"):
                f = con.execute(
                    "SELECT c.item_id, o.nombre FROM bis_cap c LEFT JOIN bis_item o"
                    " ON o.slug=c.slug AND o.item_id=c.item_id"
                    " WHERE c.slug=? AND c.nivel=? AND c.slot=? ORDER BY c.orden LIMIT 1",
                    (slug, int(nivel), slot)).fetchone()
                if f:
                    resumen.append(f"{SLOT_ES[slot]}: {f['nombre'] or f['item_id']}")
            if resumen:
                lineas.append(f"- **Nivel {nivel}**: " + " · ".join(resumen))

        lineas += ["", "---", "",
                   f"Generado por `scripts/wiki_gen.py` el {time.strftime('%Y-%m-%d')}. "
                   "Si cambia la fuente, se regenera la página."]
        (WIKI / "specs" / f"{slug}.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")

    # indice
    idx = ["# Wiki — mercado de WoW Forever", "",
           "Páginas generadas desde la base de datos. Cada afirmación lleva su procedencia.", "",
           "## Etiquetas de procedencia", "",
           "| Etiqueta | Significado |", "|---|---|",
           "| `Cliente` | Extraído del cliente del juego (build 1.60.1) |",
           "| `Forever` | Visto en el servidor: escaneos de AH, jugadores, API |",
           "| `≈Classic` | Estimación de Classic 1.12 (classic-db), no confirmado en Forever |",
           "| `Hipótesis` | Tesis del análisis, pendiente de verificar |",
           "", "## Specs", ""]
    clase_actual = None
    for s in specs:
        if s["clase"] != clase_actual:
            clase_actual = s["clase"]
            idx += ["", f"### {CLASE_ES.get(clase_actual, clase_actual)}", ""]
        idx.append(f"- [{s['spec'].replace('-', ' ').title()}](specs/{s['slug']}.md)")
    idx += ["", "## Regenerar", "",
            "```", "python scripts/colector.py --casa EU-B111-Alliance",
            "python scripts/ingesta.py --local", "python scripts/bis.py",
            "python scripts/wiki_gen.py", "```"]
    (WIKI / "indice.md").write_text("\n".join(idx) + "\n", encoding="utf-8")

    print(f"paginas: {len(specs)} specs + indice | precios de {fecha_precio}")


if __name__ == "__main__":
    main()
